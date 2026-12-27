"""Verify two real drawings travel through the image duel without swapping assets."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

if __package__:
    from .test_forge3d import SCRIPTS, blender_path, cli
else:
    from test_forge3d import SCRIPTS, blender_path, cli
from glb_check import _read_glb, check_glb

EXAMPLES = SCRIPTS.parents[2] / "examples"


def pictures(doc, data):
    images = []
    for image in doc.get("images", []):
        view = doc["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        images.append(bytes(data[start:start+view["byteLength"]]))
    return images


class DuelArgs(unittest.TestCase):
    def test_requires_a_pair(self):
        with tempfile.TemporaryDirectory() as work:
            p = subprocess.run([sys.executable, SCRIPTS / "forge3d.py", "duel", "single.png",
                                "--output-dir", "result"], cwd=work, capture_output=True)
            self.assertEqual(p.returncode, 2)
            self.assertIn(b"two character images", p.stderr)
            self.assertFalse((Path(work) / "result").exists())


class ReferencePair(unittest.TestCase):
    def setUp(self):
        try:
            if not shutil.which(blender_path()):
                raise unittest.SkipTest("Blender not found")
        except FileNotFoundError as err:
            raise unittest.SkipTest(str(err)) from err
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def verify_fight(self, a, b, flags, modes, counts):
        folder = self.work / "scene"
        report = cli(self.work, "duel", a, b, *flags, "--output-dir", folder)
        self.assertEqual([item["rig"] for item in report["sources"]], modes)
        self.assertEqual(report["fighters"], dict(zip(("Fighter.A", "Fighter.B"), counts)))
        self.assertEqual(report["frames"], 180)
        self.assertEqual(report["clashes"], [17, 32, 82])
        for source, info, count in zip((a, b), report["sources"], counts):
            doc, data = _read_glb(folder / info["model"])
            self.assertFalse(doc.get("animations"))
            self.assertEqual(len(doc["skins"][0]["joints"]), count)
            self.assertTrue(pictures(doc, data) == [source.read_bytes()], "Wrong model texture")
        combined = folder / "duel.glb"
        doc, data = _read_glb(combined)
        self.assertEqual(len(doc["skins"]), 2)
        self.assertTrue(set(pictures(doc, data)) == {a.read_bytes(), b.read_bytes()},
                        "One of the textures was dropped or replaced")
        check_glb(combined, [{"name": doc["animations"][0]["name"], "seconds": 179/24, "loop": False}])
        for skin in doc["skins"]:
            joints = {doc["nodes"][index]["name"] for index in skin["joints"]}
            self.assertIn("Sword", joints)
        opened = cli(self.work, "inspect", folder / "duel.blend")
        self.assertEqual({r["name"]: len(r["bones"]) for r in opened["rigs"]}, report["fighters"])

    def test_mixed_shapes_with_same_filename(self):
        a, b = [self.work / sub / "reference.png" for sub in ("art A", "art B")]
        for path, name in ((a, "pip"), (b, "fin")):
            path.parent.mkdir()
            shutil.copyfile(EXAMPLES / name / (name + ".png"), path)
        self.verify_fight(a, b, [], ["biped", "spine"], [17, 5])

    def test_two_swordswomen(self):
        pair = EXAMPLES / "twin-moons"
        self.verify_fight(pair / "tuyet-lan.png", pair / "hong-lien.png",
                          ["--silk", "--depth", "1.2"], ["biped", "biped"], [23, 23])

    def test_bad_second_fighter_leaves_no_partial_output(self):
        error = cli(self.work, "duel", EXAMPLES / "pip/pip.png", EXAMPLES / "fin/fin.png",
                    "--shape", "auto", "biped", "--output-dir", "scene", failure=True)
        self.assertIn("Fighter.B", error)
        self.assertIn("--shape auto free", error)
        self.assertFalse((self.work / "scene").exists())
        self.assertFalse(list(self.work.glob(".forge3d-*")))
