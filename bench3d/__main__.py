"""Ligne de commande : python3 -m bench3d <commande>."""
import argparse
import fcntl
import hashlib
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path

from . import config, gallery, judge, report, sandbox
from .adapters import ADAPTERS
from .executor import Executor
from .ledger import Ledger
from .plan import build_plan
from .pricing import cost
from .runner import Runner

AUTH_DIR = Path.home() / ".config" / "bench3d"


def make_sandbox(cfg):
    blender = shutil.which("blender")
    if not blender:
        sys.exit("blender introuvable")
    binaries = {a.binary: str(Path(shutil.which(a.binary)).resolve())
                for a in ADAPTERS.values() if shutil.which(a.binary)}
    label = "bench3d=" + hashlib.sha256(str(cfg["runs_dir"]).encode()).hexdigest()[:8]
    return sandbox.Sandbox(Path(blender).resolve().parent, binaries, label)


def selected(cfg, args):
    stages = build_plan(cfg, args.group)
    if args.only:
        by_id = {s.id: s for s in stages}
        keep = set()
        for stage in stages:
            if stage.label in args.only:
                while stage:
                    keep.add(stage.id)
                    stage = by_id.get(stage.parent_id)
        stages = [s for s in stages if s.id in keep]
    return stages


def notify(level, message):
    print(f"[{level}] {message}", flush=True)
    if level != "info" and shutil.which("tablette"):  # pas de message à chaque début d'étape
        subprocess.run(["tablette", "-p", "AgentTest3D", "-l", level, message], capture_output=True)


def run(cfg, args):
    cfg["runs_dir"].mkdir(parents=True, exist_ok=True)
    lock = open(cfg["runs_dir"] / "lock", "a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("une exécution est déjà en cours")
    lock.truncate(0)
    lock.write(str(os.getpid()))
    lock.flush()

    box = make_sandbox(cfg)
    box.kill_leftovers()
    cfg["auth_dir"] = AUTH_DIR
    ledger = Ledger(cfg["runs_dir"] / "ledger.db")
    if args.retry:
        ledger.retry()
    stages = selected(cfg, args)
    runner = Runner(stages, {k: m["provider"] for k, m in cfg["models"].items()}, ledger,
                    Executor(cfg, ADAPTERS, box.agent_run, box.render_run), notify=notify, on_stop=box.kill,
                    max_weekly=args.max_weekly)

    def on_signal(*_):
        print("arrêt demandé…", flush=True)
        runner.stop()

    signal.signal(signal.SIGINT, on_signal)
    signal.signal(signal.SIGTERM, on_signal)
    runner.run()
    done = sum(ledger.state(s.id) == "done" for s in stages)
    notify("warn" if done < len(stages) else "ok",
           f"{'arrêté' if runner.stopping else 'terminé'} : {done}/{len(stages)} étapes réussies")


def stop(cfg, args):
    path = cfg["runs_dir"] / "lock"
    if path.is_file():
        with open(path) as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.kill(int(lock.read()), signal.SIGTERM)
                return print("arrêt demandé")
    print("aucune exécution en cours")


def status(cfg, args):
    cfg["runs_dir"].mkdir(parents=True, exist_ok=True)
    ledger = Ledger(cfg["runs_dir"] / "ledger.db")
    for stage in selected(cfg, args):
        attempts = ledger.attempts(stage.id)
        spent = sum(cost(a["usage"], cfg["prices"]) or 0 for a in attempts)
        state = ledger.state(stage.id)
        if attempts and attempts[-1]["status"] == "running":
            state = "running"
        error = attempts[-1]["error"] if attempts and state != "done" else None
        print(f"{state:8} essai {stage.rep}  {stage.label:24} {spent:8.3f} $" + (f"  {error[:90]}" if error else ""))


def build(cfg, args):
    subprocess.run(["docker", "build", "-t", sandbox.IMAGE, str(sandbox.PACKAGE / "docker")], check=True)


def login(cfg, args):
    """Connexion interactive d'agy dans un conteneur : son jeton reste dans ~/.config/bench3d/agy."""
    home = AUTH_DIR / "agy"
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    binary = Path(shutil.which("agy")).resolve()
    subprocess.run(["docker", "run", "--rm", "-it", "--user", f"{os.getuid()}:{os.getgid()}",
                    "-e", "HOME=/home/agent", "-v", f"{home}:/home/agent", "-v", f"{binary}:/opt/agent:ro",
                    "-w", "/tmp", sandbox.IMAGE, "/opt/agent", "login", "--no-browser"])


def serve(cfg, args):
    cfg["runs_dir"].mkdir(parents=True, exist_ok=True)
    try:
        gallery.serve(cfg["runs_dir"] / "ledger.db", cfg["prices"], args.port, build_plan(cfg, [1, 2]))
    except KeyboardInterrupt:
        pass


def make_report(cfg, args):
    cfg["runs_dir"].mkdir(parents=True, exist_ok=True)
    ledger = Ledger(cfg["runs_dir"] / "ledger.db")
    path = report.build(cfg, ledger, build_plan(cfg, [1, 2, 3, 4]), judge.load(cfg["runs_dir"])["verdicts"])
    print(path)


def run_judge(cfg, args):
    ledger = Ledger(cfg["runs_dir"] / "ledger.db")
    judge.run(cfg, ledger, make_sandbox(cfg), AUTH_DIR)


def plan(cfg, args):
    stages = selected(cfg, args)
    for stage in stages:
        print(f"essai {stage.rep}  {stage.role:8} {stage.label}")
    print(f"{len(stages)} étapes")


def main():
    parser = argparse.ArgumentParser(prog="bench3d", description=__doc__)
    parser.add_argument("--config", default="bench.toml")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, function in (("build", build), ("login", login), ("plan", plan), ("run", run),
                           ("stop", stop), ("status", status), ("gallery", serve),
                           ("report", make_report), ("judge", run_judge)):
        sub = commands.add_parser(name)
        sub.set_defaults(function=function)
        if name in ("plan", "run", "status"):
            sub.add_argument("--group", type=int, action="append", help="campagne (répétable, défaut : 1)")
            sub.add_argument("--only", action="append", help="configuration, ex. haiku>sonnet (répétable)")
        if name == "run":
            sub.add_argument("--max-weekly", type=float, help="ex. 0.92 : arrêt à 92 %% du quota hebdomadaire")
            sub.add_argument("--retry", action="store_true", help="relance les échecs et les étapes bloquées")
        if name == "gallery":
            sub.add_argument("--port", type=int, default=8750)
        if name == "login":
            sub.add_argument("provider", choices=["agy"])
    args = parser.parse_args()
    if hasattr(args, "group"):
        args.group = args.group or [1]
    args.function(config.load(args.config), args)


if __name__ == "__main__":
    main()
