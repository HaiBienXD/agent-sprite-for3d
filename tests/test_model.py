"""Exercise static and rigged model exports independently of animation clips."""
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/generate3dmodel"
CLI = SKILL / "scripts/forge_model.py"
sys.path.insert(0, str(CLI.parent))
from forge_model import blender_path
sys.path.pop(0)


class Models(unittest.TestCase):
    def setUp(self):
        try:
            if not shutil.which(blender_path()):
                raise unittest.SkipTest("Blender not found")
        except FileNotFoundError as error:
            raise unittest.SkipTest(str(error)) from error
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def build(self, tool, name, *args):
        out = self.work / name
        proc = subprocess.run([sys.executable, tool, *args, "--output-dir", out],
                              cwd=self.work, capture_output=True, timeout=180)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        report = json.loads(proc.stdout)
        self.assertTrue((out / "model.blend").stat().st_size)
        self.assertEqual(json.loads((out / "model.json").read_bytes())["verified"], report["verified"])
        raw = (out / "model.glb").read_bytes()
        doc = json.loads(raw[20:20 + struct.unpack_from("<I", raw, 12)[0]])
        self.assertFalse(doc.get("animations"))
        self.assertTrue(doc["meshes"])
        return doc

    def test_image_is_textured_and_unbound(self):
        doc = self.build(CLI, "static model", "image", ROOT / "examples/fin/fin.png")
        self.assertFalse(doc.get("skins"))
        self.assertTrue(any("bufferView" in im for im in doc["images"]))
        self.assertTrue(any("TEXCOORD_0" in p["attributes"] for p in doc["meshes"][0]["primitives"]))

    def test_cultivators_work_without_sibling_skills(self):
        isolated = self.work / "skills" / SKILL.name
        shutil.copytree(SKILL, isolated, ignore=shutil.ignore_patterns("__pycache__"))
        for variant in ("jade", "ember"):
            with self.subTest(variant=variant):
                doc = self.build(isolated / "scripts/forge_model.py", variant,
                                 "cultivator", "--variant", variant)
                joints = {doc["nodes"][index]["name"] for index in doc["skins"][0]["joints"]}
                self.assertTrue({"Head", "Hand.R", "Sword"} <= joints)
                self.assertTrue(any("WEIGHTS_0" in p["attributes"] for m in doc["meshes"]
                                    for p in m["primitives"]))
