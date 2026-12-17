"""Intégration : vrai Blender dans le vrai conteneur (ignoré sans l'image)."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from bench3d import brief, sandbox
from tests import reference_scene

HAS_IMAGE = bool(shutil.which("docker")) and subprocess.run(
    ["docker", "image", "inspect", sandbox.IMAGE], capture_output=True).returncode == 0
CUBE = "import bpy\nbpy.ops.mesh.primitive_cube_add(size=4, location=(0, 0, 2))\nbpy.ops.object.camera_add()\n"


@unittest.skipUnless(HAS_IMAGE, "image docker absente")
class RenderTest(unittest.TestCase):
    def render(self, script):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scene.py").write_text(script)
            (root / "render").mkdir()
            box = sandbox.Sandbox(Path(shutil.which("blender")).resolve().parent, {}, "bench3d=test")
            code = box.render_run(root / "scene.py", root / "render")
            files = sorted(p.relative_to(root / "render").as_posix() for p in (root / "render").rglob("*.png"))
            stats = root / "render" / "stats.json"
            return code, files, json.loads(stats.read_text()) if stats.is_file() else None

    def test_five_views_in_two_sizes_and_stats(self):
        code, files, stats = self.render(CUBE)
        self.assertEqual(code, 0)
        self.assertEqual(len(files), 10)
        self.assertEqual(stats["triangles"], 12)

    def test_the_brief_is_achievable_and_the_reference_scores_everything(self):
        code, files, stats = self.render(reference_scene.script())
        self.assertEqual(code, 0)
        score = brief.score(stats)
        self.assertEqual(score["failed"], [])
        self.assertEqual(score["total"], 1)
        self.assertGreater(stats["glb_bytes"], 0)

    def test_broken_script_fails(self):
        self.assertEqual(self.render("raise RuntimeError('x')")[0], 1)

    def test_empty_scene_fails(self):
        self.assertEqual(self.render("import bpy")[0], 1)


if __name__ == "__main__":
    unittest.main()
