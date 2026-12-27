"""Exporter option probing with and without a local Blender install."""
import importlib.util
from pathlib import Path
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "skills/generate3danimation/scripts/blender_compat.py"
spec = importlib.util.spec_from_file_location("blender_compat", SOURCE)
compat = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compat)


class ExportOptions(unittest.TestCase):
    def setUp(self):
        self.properties = dict.fromkeys(("filepath", "export_format", "use_selection",
                                         "export_animations", "export_skins", "export_nla_strips"))

    def test_nla_fallback_does_not_send_unsupported_options(self):
        self.assertEqual(compat._gltf_options(self.properties), {
            "export_format": "GLB", "use_selection": True, "export_animations": True,
            "export_skins": True, "export_nla_strips": True,
        })

    def test_selects_staged_actions_when_possible(self):
        self.properties.update(export_animation_mode=None, export_anim_single_armature=None)
        options = compat._gltf_options(self.properties)
        self.assertEqual(options["export_animation_mode"], "ACTIONS")
        self.assertFalse(options["export_anim_single_armature"])
        self.assertNotIn("export_nla_strips", options)

    def test_refuses_export_without_selection_or_clips(self):
        for key in ("use_selection", "export_nla_strips"):
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                compat._gltf_options({k: v for k, v in self.properties.items() if k != key})
