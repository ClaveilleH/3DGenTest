import json
import tempfile
import unittest
from pathlib import Path

from bench3d import executor
from bench3d.adapters import Result, Unavailable
from bench3d.plan import Stage

STAGE = Stage("child", "dad", 1, "haiku", "detail", "haiku>haiku")


class FakeAdapter:
    binary = "claude"

    def __init__(self, result):
        self.result = result

    def argv(self, model, effort, prompt):
        return ["/opt/agent"], prompt

    def prepare_home(self, home, auth_dir, timeout):
        if self.result is None:
            raise Unavailable("jeton")
        home.mkdir()
        return {}, []

    def parse(self, *args, **kwargs):
        return self.result


class ExecutorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.cfg = {"runs_dir": self.root / "runs", "task": "TASK", "roles": {"detail": "ROLE"},
                    "timeout_min": 1, "models": {"haiku": {"provider": "claude", "model": "h"}}}
        parent = self.root / "parent"
        (parent / "work").mkdir(parents=True)
        (parent / "work" / "scene.py").write_text("parent scene")
        (parent / "render" / "small").mkdir(parents=True)
        (parent / "render" / "small" / "v1.png").write_bytes(b"png")
        self.parent = {"dir": str(parent)}
        self.seen = {}

    def tearDown(self):
        self.tmp.cleanup()

    def run_stage(self, result=None, agent=lambda work: None, timed_out=False, render_code=0, parent=True, stage=STAGE):
        def agent_run(work, log, stdin, **kw):
            self.seen.update(stdin=stdin, files=sorted(p.relative_to(work).as_posix() for p in work.rglob("*")))
            report = work / "check_report.txt"
            self.seen["report"] = report.read_text() if report.is_file() else None
            agent(work)
            (log / "previews").write_text("x\nx\n")
            return 0, timed_out

        def render_run(scene, out):
            if render_code == 0:
                (out / "stats.json").write_text(json.dumps({"triangles": 12}))
            return render_code

        adapter = FakeAdapter(None if result == "unavailable" else result or Result())
        ex = executor.Executor(self.cfg, {"claude": adapter}, agent_run, render_run)
        return ex(stage, self.parent if parent else None)

    def write_scene(self, work):
        (work / "scene.py").write_text("new")

    def test_next_step_receives_parent_script_and_renders(self):
        out = self.run_stage(agent=self.write_scene)
        self.assertEqual(self.seen["files"], ["previous", "previous/v1.png", "scene.py"])
        self.assertEqual(self.seen["stdin"], "TASK\n\nROLE")
        self.assertEqual((out.status, out.fields["previews"], out.fields["stats"]["triangles"]), ("done", 2, 12))

    def test_score_and_share_of_the_previous_script_kept(self):
        (self.root / "parent" / "work" / "scene.py").write_text("a = 1\nb = 2\n\nc = 3\nd = 4\n")
        out = self.run_stage(agent=lambda w: (w / "scene.py").write_text("a = 1\nb = 20\nc = 3\nd = 4\ne = 5\n"))
        self.assertEqual(out.fields["stats"]["retained"], 0.75)
        self.assertEqual(out.fields["stats"]["score"]["total"], 0)

    def test_check_step_receives_the_failed_checks_as_text(self):
        self.cfg["roles"]["check"] = "CHECK"
        self.parent["stats"] = {"score": {"failed": ["bench_01:size", "game:export"]}}
        stage = Stage("v", "dad", 1, "haiku", "check", "haiku>haiku (V)")
        self.run_stage(agent=self.write_scene, stage=stage)
        self.assertIn("check_report.txt", self.seen["files"])
        self.assertEqual(self.seen["report"], "bench_01: size\ngame: export\n")

    def test_check_step_costs_nothing_when_nothing_fails(self):
        self.cfg["roles"]["check"] = "CHECK"
        self.parent["stats"] = {"score": {"failed": [], "total": 1}}
        stage = Stage("v", "dad", 1, "haiku", "check", "haiku>haiku (V)")
        out = self.run_stage(stage=stage)
        self.assertEqual(self.seen, {})
        self.assertEqual((out.status, out.fields["usage"], out.fields["dir"], out.fields["stats"]["score"]["total"]),
                         ("done", [], self.parent["dir"], 1))

    def test_first_step_has_nothing_to_retain(self):
        out = self.run_stage(agent=self.write_scene, parent=False)
        self.assertNotIn("retained", out.fields["stats"])

    def test_no_scene_is_a_failed_result(self):
        self.assertEqual(self.run_stage(parent=False).status, "failed")

    def test_broken_scene_is_a_failed_result(self):
        self.assertEqual(self.run_stage(agent=self.write_scene, render_code=1).status, "failed")

    def test_docker_failure_during_render_is_retried(self):
        self.assertEqual(self.run_stage(agent=self.write_scene, render_code=125).status, "error")

    def test_quota_keeps_the_tokens(self):
        out = self.run_stage(Result(usage=[{"model": "h", "input": 1}], quota_reset=50, error="429"))
        self.assertEqual((out.status, out.quota_reset, out.fields["usage"]), ("quota", 50, [{"model": "h", "input": 1}]))

    def test_unusable_credentials_pause_the_provider(self):
        self.assertEqual(self.run_stage("unavailable").status, "quota")

    def test_cli_error_is_retried(self):
        self.assertEqual(self.run_stage(Result(error="auth"), agent=self.write_scene).status, "error")

    def test_timeout_keeps_a_valid_scene_and_flags_it(self):
        out = self.run_stage(Result(error="killed", partial=True), agent=self.write_scene, timed_out=True)
        self.assertEqual((out.status, out.fields["timed_out"], out.fields["partial"]), ("done", True, True))

    def test_credentials_home_is_removed_afterwards(self):
        out = self.run_stage(agent=self.write_scene)
        self.assertFalse((Path(out.fields["dir"]) / "home").exists())


if __name__ == "__main__":
    unittest.main()
