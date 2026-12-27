"""Exercise image reconstruction and automatic rigging in the installed Blender."""
import json
from pathlib import Path
import shutil
import struct
import tempfile
import unittest

if __package__:
    from .test_forge3d import blender_path, cli
else:
    from test_forge3d import blender_path, cli
from glb_check import _read_glb, _samples


PIP = Path(__file__).resolve().parents[1] / "examples/pip/pip.png"
# A closed, elongated octahedron with the long axis along X.
OBJ = """v -2 0 0
v 0 1 0
v 0 0 1
v 0 -1 0
v 0 0 -1
v 2 0 0
f 1 3 2
f 1 4 3
f 1 5 4
f 1 2 5
f 6 2 3
f 6 3 4
f 6 4 5
f 6 5 2
"""


def wide_shape(blank=False):
    # Tiny uncompressed RGB TGA fixture. No third-party image library required.
    header = struct.pack("<BBB9xHHBB", 0, 0, 2, 48, 24, 24, 0)
    empty = b"\xff" * (48 * 3)
    row = empty if blank else b"\xff" * 12 + b"\x00\x80\x00" * 40 + b"\xff" * 12
    return header + empty * 6 + row * 12 + empty * 6


class ImageAndBinding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            if not shutil.which(blender_path()):
                raise unittest.SkipTest("Blender executable not found")
        except FileNotFoundError as exc:
            raise unittest.SkipTest(str(exc)) from exc

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def test_image_has_depth_texture_and_normalized_skin(self):
        report = cli(self.work, "image", PIP, "--output-dir", "character")
        self.assertEqual(report["source"]["rig"], "biped")
        folder = self.work / "character"
        doc, data = _read_glb(folder / "animation.glb")
        self.assertCountEqual([a["name"] for a in doc["animations"]], ["Idle", "Walk", "Wave"])
        self.assertEqual(len(doc["skins"][0]["joints"]), 16)
        primitive = next(p for p in doc["meshes"][0]["primitives"]
                         if "baseColorTexture" in doc["materials"][p["material"]]["pbrMetallicRoughness"])
        attr = primitive["attributes"]
        self.assertTrue({"TEXCOORD_0", "JOINTS_0", "WEIGHTS_0"} <= attr.keys())
        bounds = doc["accessors"][attr["POSITION"]]
        self.assertTrue(all(hi - lo > .01 for hi, lo in zip(bounds["max"], bounds["min"])))
        weights = _samples(doc, data, attr["WEIGHTS_0"], "VEC4")
        self.assertTrue(all(min(row) >= 0 and abs(sum(row) - 1) < 1e-5 for row in weights))
        self.assertTrue(any(max(row) < .99 for row in weights), "Expected blended joint weights")

        pbr = doc["materials"][primitive["material"]]["pbrMetallicRoughness"]
        texture = doc["textures"][pbr["baseColorTexture"]["index"]]
        image = doc["images"][texture["source"]]
        view = doc["bufferViews"][image["bufferView"]]
        offset = view.get("byteOffset", 0)
        self.assertEqual(bytes(data[offset:offset+8]), b"\x89PNG\r\n\x1a\n")
        scene = cli(self.work, "inspect", folder / "animation.blend")
        self.assertTrue(scene["rigs"][0]["meshes"])

    def test_non_biped_preserves_wide_shape(self):
        (self.work / "wide.tga").write_bytes(wide_shape())
        report = cli(self.work, "image", "wide.tga", "--output-dir", "wide")
        self.assertEqual(report["source"]["rig"], "spine")
        self.assertEqual(report["source"]["separation"], "border")
        doc, _ = _read_glb(self.work / "wide/animation.glb")
        self.assertCountEqual([a["name"] for a in doc["animations"]], ["Idle", "Sway"])
        attr = doc["meshes"][0]["primitives"][0]["attributes"]
        bounds = doc["accessors"][attr["POSITION"]]
        width, height, depth = [b-a for a, b in zip(bounds["min"], bounds["max"])]
        self.assertGreater(width, 2 * height)
        self.assertGreater(depth, 0)

    def test_bind_obj_with_custom_joint_names(self):
        (self.work / "fin.obj").write_text(OBJ, encoding="ascii")
        layout = {"bones": [
            {"name": "Stem", "head": [0, .5, .5], "tail": [.5, .5, .5]},
            {"name": "Fin", "parent": "Stem", "head": [.5, .5, .5], "tail": [1, .5, .5]},
        ]}
        (self.work / "layout.json").write_text(json.dumps(layout), encoding="utf-8")
        keys = [[0, 0, 0, 0], [5, 20, 0, 0], [10, 0, 0, 0]]
        clip = {"name": "Swim", "frames": 10, "loop": True, "bones": {"Fin": {"rotation": keys}}}
        motion = {"fps": 20, "clips": [clip]}
        (self.work / "motion.json").write_text(json.dumps(motion), encoding="utf-8")
        report = cli(self.work, "bind", "fin.obj", "--layout", "layout.json", "--spec", "motion.json",
                     "--output-dir", "bound")
        self.assertEqual(report["source"]["rig"], "custom")
        doc, _ = _read_glb(self.work / "bound/animation.glb")
        self.assertEqual([a["name"] for a in doc["animations"]], ["Swim"])
        self.assertEqual(report["clips"][0]["seconds"], .5)
        names = [doc["nodes"][i]["name"] for i in doc["skins"][0]["joints"]]
        self.assertCountEqual(names, ["Stem", "Fin"])

        # A second pass on the imported skeleton must not require biped names.
        report = cli(self.work, "build", "bound/animation.glb", "--auto", "--output-dir", "reuse")
        self.assertEqual(report["verified"]["joints"], 2)
        self.assertCountEqual([c["name"] for c in report["clips"]], ["Idle", "Sway"])

    def test_thin_diagonal_does_not_create_nonmanifold_wall(self):
        # A one-pixel diagonal is translated into corner contacts when the
        # connected, larger drawing is sampled at mesh resolution.
        source = PIP.parents[2] / "skills/generate3danimation/scripts"
        check = """
import sys, numpy as np
sys.path.insert(0, sys.argv[-1])
from image_mesh import _join_corners, _shell
mask = np.eye(18, dtype=bool)
mask[-6:, -6:] = True
mask |= mask[:, ::-1].copy()
points, _, faces, _, _ = _shell(_join_corners(mask), "silhouette", 1)
edges = np.stack([faces.ravel(), np.roll(faces, -1, axis=1).ravel()], axis=1)
_, counts = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)
assert (counts == 2).all()
assert np.isfinite(points).all()
"""
        import subprocess
        result = subprocess.run(
            [blender_path(), "--background", "--factory-startup", "--disable-autoexec",
             "--python-exit-code", "1", "--python-expr", check, "--", str(source)],
            cwd=self.work, capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_bad_layout_and_empty_image_leave_no_build(self):
        (self.work / "fin.obj").write_text(OBJ, encoding="ascii")
        (self.work / "bad.json").write_text('{"bones":[]}', encoding="ascii")
        (self.work / "blank.tga").write_bytes(wide_shape(blank=True))
        for args, reason in [(("bind", "fin.obj", "--layout", "bad.json"), "bones"),
                             (("image", "blank.tga"), "subject")]:
            with self.subTest(args=args):
                error = cli(self.work, *args, "--output-dir", "bad", failure=True)
                self.assertIn(reason, error)
                self.assertFalse((self.work / "bad").exists())
                self.assertFalse(list(self.work.glob(".forge3d-*")))
