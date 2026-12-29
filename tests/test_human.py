"""Exercise the detailed human mesh, skinning and motion through the public CLIs."""
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

if __package__:
    from .test_duel import EXAMPLES, pictures
    from .test_forge3d import SCRIPTS, blender_path, cli
    from .test_model import CLI as MODEL
else:
    from test_duel import EXAMPLES, pictures
    from test_forge3d import SCRIPTS, blender_path, cli
    from test_model import CLI as MODEL
from glb_check import _distance, _read_glb, _samples, check_glb


PAIR = [EXAMPLES / "twin-moons" / name for name in ("tuyet-lan.png", "hong-lien.png")]


def bilateral(*names):
    return {f"{name}.{side}" for name in names for side in ("L", "R")}


BODY = {"Root", "Pelvis", "Chest", "Head"} | bilateral("UpperArm", "Forearm", "Hand", "Thigh", "Shin", "Foot")
DIGITS = ("Thumb", "Index", "Middle", "Ring", "Pinky")
FINGERS = bilateral(*(f"{digit}.{n:02d}" for digit in DIGITS for n in range(1, 4)))
LIDS_AND_BROWS = bilateral("Brow", "UpperLid", "LowerLid")
HUMAN = BODY | FINGERS | LIDS_AND_BROWS | {"Jaw"}
FIGHTER = HUMAN | bilateral("Eye") | {"Sword", "Hair", "HairTip"} | bilateral("Robe", "RobeTip")

FLOWING = (bilateral("Robe", "RobeMid", "RobeLow", "RobeTip", "Flap", "FlapTip", "Hair", "HairTip", "Pauldron")
           | {"Hair", "HairTip", "Apron", "ApronTip"})


class HumanArgs(unittest.TestCase):
    def test_incompatible_rigs_rejected_before_build(self):
        tool = SCRIPTS / "forge3d.py"
        cases = [(tool, "image", PAIR[0], "--layout", "custom.json"),
                 (tool, "duel", *PAIR, "--shape", "auto", "free"),
                 (MODEL, "image", PAIR[0], "--shape", "free")]
        with tempfile.TemporaryDirectory() as work:
            for args in cases:
                with self.subTest(args=args):
                    result = subprocess.run([sys.executable, *args, "--human", "--output-dir", "out"],
                                            cwd=work, capture_output=True, timeout=15)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn(b"--human requires", result.stderr)
                    self.assertFalse((Path(work) / "out").exists())

    def test_sword_needs_a_human(self):
        with tempfile.TemporaryDirectory() as work:
            result = subprocess.run([sys.executable, SCRIPTS / "forge3d.py", "image", PAIR[0], "--sword",
                                     "--output-dir", "out"], cwd=work, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"--sword requires --human", result.stderr)
            self.assertFalse((Path(work) / "out").exists())


class HumanPipeline(unittest.TestCase):
    def setUp(self):
        try:
            if not shutil.which(blender_path()):
                raise unittest.SkipTest("Blender not found")
        except FileNotFoundError as error:
            raise unittest.SkipTest(str(error)) from error
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def human_primitives(self, doc, skin=None, palms="Hands"):
        meshes = [node["mesh"] for node in doc["nodes"] if "mesh" in node and node.get("skin") == skin]
        parts = {node["name"].split()[-1] for node in doc["nodes"]
                 if "mesh" in node and node.get("skin") == skin}
        self.assertTrue({"Body", "Portrait", "Hair", "Tunic", "Trousers", "Bracers", "Boots", "Belt"}
                        <= parts, parts)
        self.assertEqual(len(parts), len(meshes))
        primitives = [p for mesh in meshes for p in doc["meshes"][mesh]["primitives"]]
        # Blender adds numeric suffixes to materials on the second character.
        surfaces = {doc["materials"][p["material"]]["name"].split(".")[0] for p in primitives}
        self.assertEqual({palms, "Nails", "Auricle", "Boot soles"} - surfaces, set())
        return primitives

    def assert_skin(self, doc, data, index, expected, palms="Hands"):
        joints = doc["skins"][index]["joints"]
        names = [doc["nodes"][i]["name"] for i in joints]
        self.assertCountEqual(names, expected)
        self.assertTrue(all("skin" in node for node in doc["nodes"] if "mesh" in node))
        # JOINTS_0 indexes this skin's joint list, not the global node table.
        covered = set()
        for primitive in self.human_primitives(doc, index, palms):
            attrs = primitive["attributes"]
            accessor = doc["accessors"][attrs["JOINTS_0"]]
            view = doc["bufferViews"][accessor["bufferView"]]
            row = struct.Struct({5121: "<4B", 5123: "<4H"}[accessor["componentType"]])
            start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
            stride = view.get("byteStride", row.size)
            weights = _samples(doc, data, attrs["WEIGHTS_0"], "VEC4")
            self.assertEqual(len(weights), accessor["count"])
            self.assertEqual(len(weights), doc["accessors"][attrs["POSITION"]]["count"])
            self.assertTrue(all(min(w) >= 0 and abs(sum(w)-1) < 1e-5 for w in weights))
            for i, values in enumerate(weights):
                ids = row.unpack_from(data, start+i*stride)
                covered.update(names[j] for j, w in zip(ids, values) if w > 0)
        self.assertEqual(expected - {"Root"} - covered, set(), "Missing mesh influence")
        return dict(zip(names, joints))

    def test_image_rig_and_default_actions(self):
        report = cli(self.work, "image", PAIR[1], "--human", "--output-dir", "solo")
        self.assertTrue(report["source"]["human"])
        doc, data = _read_glb(self.work / "solo/animation.glb")
        self.assertCountEqual([clip["name"] for clip in doc["animations"]], ["Idle", "Walk", "Wave"])
        self.assertEqual(len(doc["skins"]), 1)
        self.assert_skin(doc, data, 0, HUMAN)

    def test_sword_moves_carry_hair_and_cloth(self):
        design = self.work / "design.json"
        design.write_text(json.dumps({
            "hair": "bun", "drape": "cascade", "groom": {"strands": 0}, "crown": "lotus", "armor": True,
            "gloves": True, "anatomy": {}, "attire": {"train": .9}}), encoding="utf-8")
        report = cli(self.work, "image", PAIR[0], "--human", "--sword", "--design", design,
                     "--output-dir", "armed")
        self.assertTrue(report["source"]["sword"])
        loops = {clip["name"]: clip["loop"] for clip in report["clips"]}
        self.assertEqual(loops, {"Idle": True, "Walk": True, "Guard": True, "Run": True, "Combo": False})
        doc, data = _read_glb(self.work / "armed/animation.glb")
        joints = self.assert_skin(doc, data, 0, HUMAN | FLOWING | {"Sword"}, palms="Skin")
        nodes = doc["nodes"]
        self.assertIn(joints["Sword"], nodes[joints["Hand.R"]]["children"])
        # Moving the character has to take every layer along.
        root = next(n for n in nodes if joints["Root"] in n.get("children", ()))
        self.assertTrue({i for i, n in enumerate(nodes) if "mesh" in n} <= set(root["children"]))

        clips = {clip["name"]: clip for clip in doc["animations"]}

        def track(clip, joint, path):
            channel = next(c for c in clips[clip]["channels"]
                           if c["target"] == {"node": joints[joint], "path": path})
            sampler = clips[clip]["samplers"][channel["sampler"]]
            values = _samples(doc, data, sampler["output"], "VEC4" if path == "rotation" else "VEC3")
            return values[1::3] if sampler.get("interpolation") == "CUBICSPLINE" else values

        for clip in ("Run", "Combo"):
            for joint in sorted(FLOWING):
                with self.subTest(clip=clip, joint=joint):
                    values = track(clip, joint, "rotation")
                    self.assertGreater(max(_distance(values[0], v, True) for v in values), .01)
        # The sword arm turns over gradually, with no single-frame flip of wrist or cloth.
        for joint in ("Forearm.R", "Hand.R", *sorted(FLOWING)):
            with self.subTest(joint=joint):
                values = track("Combo", joint, "rotation")
                self.assertLess(max(_distance(a, b, True) for a, b in zip(values, values[1:])), .75)
        steps = track("Combo", "Root", "translation")
        self.assertGreater(max(abs(a-b) for a, b in zip(steps[0], steps[-1])), 1.5)
        self.assertLess(_distance(track("Guard", "Hand.R", "rotation")[0],
                                  track("Combo", "Hand.R", "rotation")[-1], True), .01)

    def test_model_retains_geometry_without_the_fitting_rig(self):
        folder = self.work / "model"
        result = subprocess.run([sys.executable, MODEL, "image", PAIR[0], "--human", "--output-dir", folder],
                                cwd=self.work, capture_output=True, timeout=180)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["human"])
        doc, data = _read_glb(folder / "model.glb")
        self.assertFalse(doc.get("animations") or doc.get("skins"))
        self.assertTrue(pictures(doc, data) == [PAIR[0].read_bytes()])
        for primitive in self.human_primitives(doc):
            self.assertFalse({"JOINTS_0", "WEIGHTS_0"} & primitive["attributes"].keys())
        self.assertFalse(cli(self.work, "inspect", folder / "model.blend")["rigs"])

    def test_duel_both_skins_and_performance(self):
        folder = self.work / "scene"
        designs = EXAMPLES / "human" / "design.json"
        report = cli(self.work, "duel", *PAIR, "--human", "--silk", "--depth", "1.2",
                     "--design", designs, "--output-dir", folder)
        self.assertEqual(report["fighters"], {"Fighter.A": len(FIGHTER), "Fighter.B": len(FIGHTER)})
        self.assertEqual(len(report["sources"]), 2)
        for image, source in zip(PAIR, report["sources"]):
            self.assertTrue(source["human"] and source["silk"])
            self.assertEqual(source["depth"], 1.2)
            doc, data = _read_glb(folder / source["model"])
            parts = {n["name"] for n in doc["nodes"] if "mesh" in n}
            self.assertEqual(set(source["parts"]), parts)
            self.assertTrue({"Sword","Silk","Crown","Earrings","Armor","Globe.L","Globe.R"} <=
                            {p.split()[-1] for p in parts})
            self.assertFalse(doc.get("animations"))
            self.assertEqual(len(doc["skins"]), 1)
            portraits = designs.with_name("portraits.png")
            self.assertTrue(set(pictures(doc, data)) == {image.read_bytes(), portraits.read_bytes()})
            self.assert_skin(doc, data, 0, FIGHTER)

        path = folder / "duel.glb"
        doc, data = _read_glb(path)
        clip, = doc["animations"]
        check_glb(path, [{"name": clip["name"], "seconds": 179/24, "loop": False}])
        channels = {(c["target"]["node"], c["target"]["path"]): clip["samplers"][c["sampler"]]
                    for c in clip["channels"]}
        self.assertEqual(len(doc["skins"]), 2)
        for index in range(2):
            joints = self.assert_skin(doc, data, index, FIGHTER)
            for name in sorted(FINGERS | LIDS_AND_BROWS | {"Jaw"} | bilateral("Eye")):
                with self.subTest(skin=index, joint=name):
                    rotate = name not in LIDS_AND_BROWS
                    sampler = channels[joints[name], "rotation" if rotate else "translation"]
                    values = _samples(doc, data, sampler["output"], "VEC4" if rotate else "VEC3")
                    if sampler.get("interpolation") == "CUBICSPLINE":
                        values = values[1::3]
                    self.assertGreater(max(_distance(values[0], v, rotate) for v in values), .001)
                    if name == "Index.02.R":
                        # Check that release and re-grip line up with sword flight.
                        times = _samples(doc, data, sampler["input"], "SCALAR")
                        def nearest(frame):
                            seconds = (frame - 1) / report["fps"]
                            return values[min(range(len(times)), key=lambda i: abs(times[i][0] - seconds))]
                        self.assertGreater(_distance(nearest(17), nearest(60), True), .1)
                        self.assertLess(_distance(nearest(17), nearest(82), True), .01)

    def test_surface_settings_are_checked(self):
        design = self.work / "design.json"
        for surface in ({"gloss": 1}, {"weave": 2.5}, {"iris_color": "blue"}):
            with self.subTest(surface=surface):
                design.write_text(json.dumps({"surface": surface}))
                error = cli(self.work, "image", PAIR[0], "--human", "--design", design,
                            "--output-dir", "bad", failure=True)
                self.assertIn("surface", error)
                self.assertFalse((self.work / "bad").exists())

    def test_invalid_attire_fails_before_blender(self):
        design = self.work / "design.json"
        for attire in ({"yoke": "blue"}, {"train": 2}, {"motif": "rose"}, {"hat": True}):
            with self.subTest(attire=attire):
                design.write_text(json.dumps({"attire": attire}))
                error = cli(self.work, "image", PAIR[0], "--human", "--design", design,
                            "--output-dir", "bad", failure=True)
                self.assertIn("attire", error)
                self.assertFalse((self.work / "bad").exists())

    def test_woven_and_sewn_maps_reach_gltf(self):
        design = self.work / "design.json"
        design.write_text(json.dumps({"attire": {"motif": "cloud", "yoke": True}, "surface": {"weave": .8}}))
        cli(self.work, "image", PAIR[0], "--human", "--design", design, "--output-dir", "dressed")
        doc, _ = _read_glb(self.work / "dressed/animation.glb")
        surfaces = {m["name"]: m for m in doc["materials"]}
        for name in ("Silk jacquard", "Contrast satin", "Couched gold", "Sleeve floss"):
            with self.subTest(material=name):
                self.assertIn("normalTexture", surfaces[name])
                self.assertIn("baseColorTexture", surfaces[name]["pbrMetallicRoughness"])
                self.assertIn("metallicRoughnessTexture", surfaces[name]["pbrMetallicRoughness"])
        # Bare skin has no unwrap, so its grain must not leave a stray map.
        self.assertNotIn("normalTexture", surfaces["Skin"])

    def test_nonhuman_reference_does_not_silently_fall_back(self):
        error = cli(self.work, "image", EXAMPLES / "fin/fin.png", "--human", "--output-dir", "bad", failure=True)
        self.assertIn("separate limbs", error.lower())
        self.assertFalse((self.work / "bad").exists())
        self.assertFalse(list(self.work.glob(".forge3d-*")))
