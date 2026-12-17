"""Exécute une étape : prépare le dossier, lance l'agent, rend la scène, classe le résultat."""
import difflib
import json
import shutil
import time
from pathlib import Path

from . import brief
from .adapters import Unavailable
from .runner import Outcome

DOCKER_FAILURES = (125, 126, 127)


class Executor:
    def __init__(self, cfg, adapters, agent_run, render_run):
        self.cfg, self.adapters = cfg, adapters
        self.agent_run = agent_run  # (work, log, stdin, argv, ...) -> (code, temps écoulé)
        self.render_run = render_run  # (scene.py, dossier de sortie) -> code

    def __call__(self, stage, parent):
        if parent and stage.role == "check" and not parent["stats"]["score"]["failed"]:
            # le vérificateur est satisfait : rien à corriger, aucun modèle n'est appelé
            return Outcome("done", {"dir": parent["dir"], "duration": 0, "usage": [], "previews": 0,
                                    "stats": {**parent["stats"], "retained": 1}})
        model = self.cfg["models"][stage.model_key]
        adapter = self.adapters[model["provider"]]
        root = self.cfg["runs_dir"] / "stages" / stage.id / str(time.time_ns())
        work, log, home, render = (root / n for n in ("work", "log", "home", "render"))
        for directory in (work, log, render):
            directory.mkdir(parents=True)
        if parent:
            source = Path(parent["dir"])
            shutil.copy(source / "work" / "scene.py", work / "scene.py")
            shutil.copytree(source / "render" / "small", work / "previous")
        if parent and stage.role == "check":
            failed = parent["stats"]["score"]["failed"]
            (work / "check_report.txt").write_text("".join(f.replace(":", ": ") + "\n" for f in failed))

        prompt = f"{self.cfg['task']}\n\n{self.cfg['roles'][stage.role]}"
        argv, stdin = adapter.argv(model["model"], model.get("effort"), prompt)
        try:
            timeout = self.cfg["timeout_min"] * 60
            env, mounts = adapter.prepare_home(home, self.cfg.get("auth_dir", root), timeout)
            started = time.monotonic()
            code, timed_out = self.agent_run(
                work=work, log=log, stdin=stdin, argv=argv, home=home, mounts=mounts,
                binary=adapter.binary, timeout=timeout, env=env)
            duration = time.monotonic() - started
        except Unavailable as reason:
            return Outcome("quota", {"dir": str(root), "error": str(reason)})
        finally:
            shutil.rmtree(home, ignore_errors=True)  # contient des identifiants

        result = adapter.parse(_read(log / "stdout"), _read(log / "stderr"), code, model=model["model"])
        fields = {"dir": str(root), "duration": duration, "usage": result.usage, "timed_out": timed_out,
                  "partial": result.partial, "previews": len(_read(log / "previews").splitlines())}

        outcome = self._classify(result, fields, timed_out, parent, work, render)
        outcome.weekly = result.weekly
        return outcome

    def _classify(self, result, fields, timed_out, parent, work, render):
        if result.quota_reset is not None:
            return Outcome("quota", {**fields, "error": result.error}, quota_reset=result.quota_reset)
        if result.error and not timed_out:
            return Outcome("error", {**fields, "error": result.error})
        scene = work / "scene.py"
        if not scene.is_file() or scene.is_symlink():
            return Outcome("failed", {**fields, "error": "aucun scene.py"})
        code = self.render_run(scene, render)
        if code in DOCKER_FAILURES:
            return Outcome("error", {**fields, "error": f"rendu impossible (docker {code})"})
        if code != 0 or not (render / "stats.json").is_file():
            return Outcome("failed", {**fields, "error": f"le script ne se rend pas (code {code})"})
        stats = json.loads(_read(render / "stats.json"))
        stats["score"] = brief.score(stats)
        stats.pop("objects", None)  # reste dans stats.json
        if parent:
            stats["retained"] = retained(_read(Path(parent["dir"]) / "work" / "scene.py"), _read(scene))
        fields["stats"] = stats
        return Outcome("done", fields)


def retained(before, after):
    """Part des lignes non vides du script précédent que l'on retrouve, dans l'ordre."""
    old, new = ([line.strip() for line in t.splitlines() if line.strip()] for t in (before, after))
    matcher = difflib.SequenceMatcher(None, old, new, autojunk=False)
    return sum(b.size for b in matcher.get_matching_blocks()) / len(old) if old else 0


def _read(path):
    return path.read_text(errors="replace") if path.is_file() else ""
