"""Conteneurs Docker jetables pour les agents et pour le rendu final."""
import grp
import os
import subprocess
from pathlib import Path

IMAGE = "bench3d:latest"
PACKAGE = Path(__file__).parent
RENDER_TIMEOUT = 900


class Sandbox:
    def __init__(self, blender_dir, binaries, label, memory="3g"):
        self.blender_dir, self.binaries, self.label, self.memory = blender_dir, binaries, label, memory
        self.current = None  # nom du conteneur en cours

    def command(self, name, argv, mounts, env=None, network=True):
        cmd = ["docker", "run", "--rm", "-i", "--init", "--name", name, "--label", self.label,
               "--user", f"{os.getuid()}:{os.getgid()}", "--memory", self.memory, "--device", "/dev/dri"]
        for group in ("render", "video"):
            try:
                cmd += ["--group-add", str(grp.getgrnam(group).gr_gid)]
            except KeyError:
                pass
        if not network:
            cmd += ["--network", "none"]
        for key, value in {"HOME": "/home/agent", "PATH": "/bench/bin:/usr/bin:/bin"}.items():
            cmd += ["-e", f"{key}={value}"]
        for key in env or {}:  # valeur transmise par l'environnement, invisible dans `ps`
            cmd += ["-e", key]
        fixed = [(self.blender_dir, "/opt/blender", "ro"),
                 (PACKAGE / "blender" / "render.py", "/bench/render.py", "ro"),
                 (PACKAGE / "docker" / "preview", "/bench/bin/preview", "ro")]
        for mount in fixed + mounts:
            source, target, *mode = mount
            cmd += ["-v", f"{Path(source).resolve()}:{target}" + (f":{mode[0]}" if mode else "")]
        return cmd + ["-w", "/work", IMAGE, *argv]

    def run(self, cmd, stdin, stdout, stderr, timeout, env=None):
        """(code de sortie, temps écoulé). Le client docker reste hors de portée du Ctrl-C."""
        name = cmd[cmd.index("--name") + 1]
        self.current = name
        with open(stdout, "w") as out, open(stderr, "w") as err:
            process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=out, stderr=err, text=True,
                                       start_new_session=True, env={**os.environ, **(env or {})})
            try:
                process.communicate(stdin or "", timeout=timeout)
                return process.returncode, False
            except subprocess.TimeoutExpired:
                return self._kill_and_wait(process), True
            except BaseException:
                self._kill_and_wait(process)
                raise
            finally:
                self.current = None

    def _kill_and_wait(self, process):
        self.kill()
        try:
            return process.wait(timeout=60)
        except subprocess.TimeoutExpired:
            process.kill()
            return process.wait()

    def kill(self):
        if self.current:
            subprocess.run(["docker", "kill", self.current], capture_output=True)

    def kill_leftovers(self):
        found = subprocess.run(["docker", "ps", "-q", "--filter", f"label={self.label}"],
                               capture_output=True, text=True).stdout.split()
        if found:
            subprocess.run(["docker", "kill", *found], capture_output=True)

    # -- les deux usages --

    def agent_run(self, work, log, stdin, argv, home, mounts, binary, timeout, env):
        name = f"bench3d-{work.parent.name}"
        all_mounts = [(home, "/home/agent"), (work, "/work"), (log, "/log"),
                      (self.binaries[binary], "/opt/agent", "ro"), *mounts]
        return self.run(self.command(name, argv, all_mounts, env=env), stdin, log / "stdout", log / "stderr",
                        timeout, env)

    def render_run(self, scene, out):
        """Sans réseau et avec le seul scene.py : toute ressource importée manque."""
        (out / "small").mkdir(exist_ok=True)
        argv = ["/opt/blender/blender", "-b", "--factory-startup", "-P", "/bench/render.py", "--",
                "/work/scene.py", "/out", "final"]
        mounts = [(scene, "/work/scene.py", "ro"), (out, "/out")]
        cmd = self.command(f"bench3d-render-{out.parent.name}", argv, mounts, network=False)
        code, timed_out = self.run(cmd, None, out / "render.log", out / "render.err", RENDER_TIMEOUT)
        return 1 if timed_out else code
