"""End-to-end CLI checks from outside the skill directory."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "generate3danimation" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from forge3d import blender_path
from glb_check import check_glb
sys.path.pop(0)


def cli(cwd, *args, failure=False):
    result = subprocess.run(
        [sys.executable, SCRIPTS / "forge3d.py", *args], cwd=cwd,
        capture_output=True, text=True, timeout=120,
    )
    if result.returncode != int(failure):
        raise AssertionError(f"{args} exited {result.returncode}\n{result.stdout}\n{result.stderr}")
    return json.loads(result.stderr)["error"] if failure else json.loads(result.stdout)


def nod_spec(bone="Head", middle=12, end=0):
    keys = [[0, 0, 0, 0], [12, middle, 0, 0], [24, end, 0, 0]]
    return {"fps": 24, "clips": [{"name": "Nod", "frames": 24, "loop": True,
                                  "bones": {bone: {"rotation": keys}}}]}


class OutputProtection(unittest.TestCase):
    def test_refuses_existing_directory(self):
        with tempfile.TemporaryDirectory() as work:
            target = Path(work) / "existing"
            target.mkdir()
            file = target / "animation.blend"
            file.write_bytes(b"original")
            error = cli(work, "demo", "--output-dir", target.name, failure=True)
            self.assertIn("already exists", error.lower())
            self.assertEqual(file.read_bytes(), b"original")


class BlenderPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not shutil.which(blender_path()):
                raise unittest.SkipTest("Blender executable not found")
        except FileNotFoundError as exc:
            raise unittest.SkipTest(str(exc)) from exc
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.work = Path(temp.name)
        cls.demo = Path("demo output")
        cls.report = cli(cls.work, "demo", "--output-dir", cls.demo)

    def check_package(self, folder, report, names):
        directory = self.work / folder
        self.assertGreater((directory / "animation.blend").stat().st_size, 0)
        clips = json.loads((directory / "animation.json").read_text(encoding="utf-8"))["clips"]
        self.assertEqual(clips, report["clips"])
        self.assertCountEqual([c["name"] for c in clips], names)
        check_glb(directory / "animation.glb", clips)
        return clips

    def test_duel_reopens_with_both_fighters(self):
        report = cli(self.work, "duel", "--output-dir", "duel")
        self.assertEqual(report["frames"], 180)
        self.assertEqual(list(report["shots"].values()), [1, 48, 108])
        self.assertEqual(report["clashes"], [17, 32, 82])
        self.assertGreater((self.work / "duel/duel.glb").stat().st_size, 0)
        scene = cli(self.work, "inspect", "duel/duel.blend")
        self.assertEqual({r["name"]: len(r["bones"]) for r in scene["rigs"]}, {"Jade": 23, "Ember": 23})
        self.assertTrue(all(r["meshes"] for r in scene["rigs"]))

    def test_demo_round_trip(self):
        expected = {"Idle": (2, True), "Walk": (1, True), "Wave": (2, False)}
        clips = self.check_package(self.demo, self.report, expected.keys())
        self.assertEqual({c["name"]: (c["seconds"], c["loop"]) for c in clips}, expected)
        for suffix in ("blend", "glb"):
            with self.subTest(suffix=suffix):
                scene = cli(self.work, "inspect", self.demo / f"animation.{suffix}")
                rig, = scene["rigs"]
                self.assertTrue(rig["name"])
                self.assertIn("Head", [b["name"] for b in rig["bones"]])
                # Blender may append the rig name when importing a GLB action.
                actions = [a["name"] for a in scene["actions"]]
                for name in expected:
                    self.assertTrue(any(name in action for action in actions), actions)

    def test_animate_supplied_glb(self):
        (self.work / "nod.json").write_text(json.dumps(nod_spec()), encoding="utf-8")
        result = cli(self.work, "build", self.demo / "animation.glb",
                     "--spec", "nod.json", "--output-dir", "custom")
        clip, = self.check_package("custom", result, ["Nod"])
        self.assertEqual(clip["seconds"], 1)
        self.assertIs(clip["loop"], True)

    def test_export_selected_action(self):
        result = cli(self.work, "build", self.demo / "animation.blend", "--rig", "Courier",
                     "--action", "Walk", "--loop", "Walk", "--output-dir", "repacked")
        clip, = self.check_package("repacked", result, ["Walk"])
        original = next(c for c in self.report["clips"] if c["name"] == "Walk")
        self.assertAlmostEqual(clip["seconds"], original["seconds"])
        self.assertIs(clip["loop"], True)

    def test_courier_contacts_and_wave(self):
        # A moving joint alone cannot tell us that a wave is visible, or that
        # the walk speed matches the stance foot's travel.
        code = """
import bpy, sys
from mathutils import Vector
rig = bpy.data.objects['Courier']
scene = bpy.context.scene
bones = rig.pose.bones
speed = float(sys.argv[-1])
rig.animation_data.action = bpy.data.actions['Walk']
for side, start in (('L', 0), ('R', 12)):
    foot = bones['Foot.' + side]
    scene.frame_set(start)
    initial = foot.head.copy()
    for i in range(13):
        scene.frame_set(start + i)
        point = foot.head + Vector((0, -speed * i / scene.render.fps, 0))
        assert (point - initial).length < 0.0001, (side, i, point, initial)
rig.animation_data.action = bpy.data.actions['Wave']
scene.frame_set(17)
hand = bones['Hand.L'].head
shoulder = bones['UpperArm.L'].head
assert hand.z > shoulder.z + 0.1 and hand.x > shoulder.x, (hand, shoulder)
"""
        speed = next(c["speed_mps"] for c in self.report["clips"] if c["name"] == "Walk")
        result = subprocess.run(
            [blender_path(), "--background", "--factory-startup", "--disable-autoexec",
             self.demo / "animation.blend", "--python-exit-code", "1", "--python-expr", code, "--", str(speed)],
            cwd=self.work, capture_output=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_multiple_previews(self):
        spec = nod_spec()
        spec["clips"][0]["frames"] = 2
        spec["clips"][0]["bones"]["Head"]["rotation"] = [[0, 0, 0, 0], [1, 12, 0, 0], [2, 0, 0, 0]]
        spec["clips"].append({"name": "Tip", "frames": 2, "loop": False,
                              "bones": {"Head": {"rotation": [[0, 0, 0, 0], [2, 0, 0, 15]]}}})
        (self.work / "two.json").write_text(json.dumps(spec), encoding="utf-8")
        result = cli(self.work, "build", self.demo / "animation.blend", "--spec", "two.json",
                     "--preview", "Tip", "--preview", "Nod", "--size", "64", "--output-dir", "render")
        self.assertEqual([(p["clip"], p["count"]) for p in result["previews"]], [("Tip", 3), ("Nod", 2)])
        for preview in result["previews"]:
            directory = self.work / "render" / preview["directory"]
            files = sorted(directory.glob("*.png"))
            self.assertEqual(len(files), preview["count"])
            self.assertTrue(files[0].read_bytes().startswith(b"\x89PNG"))
            self.assertNotEqual(files[0].read_bytes(), files[1].read_bytes())

    def test_bad_motion_never_publishes(self):
        for spec, reason in [(nod_spec(bone="MissingBone"), "MissingBone"),
                             (nod_spec(end=8), "loop|endpoint"),
                             (nod_spec(middle=0), "motion|static|movement")]:
            with self.subTest(reason=reason):
                (self.work / "bad.json").write_text(json.dumps(spec), encoding="utf-8")
                error = cli(self.work, "build", self.demo / "animation.blend",
                            "--spec", "bad.json", "--output-dir", "bad", failure=True)
                self.assertRegex(error, "(?i)" + reason)
                self.assertFalse((self.work / "bad").exists())
                self.assertFalse(list(self.work.glob(".forge3d-*")))


if __name__ == "__main__":
    unittest.main()
