"""Export the two fighters as one timed GLB clip in a disposable Blender session.

blender -b --factory-startup --disable-autoexec duel.blend --python-exit-code 1 -P export_pair.py -- pair.glb
"""
import json
from pathlib import Path
import struct
import sys

import bpy


def verify(path, scene, rigs):
    with path.open("rb") as stream:
        magic, version, length, size, chunk = struct.unpack("<4sIII4s", stream.read(20))
        if (magic, version, length, chunk) != (b"glTF", 2, path.stat().st_size, b"JSON"):
            raise ValueError("Expected a complete GLB 2.0 export")
        data = json.loads(stream.read(size))

    if (len(data.get("animations", [])) != 1 or len(data.get("skins", [])) != 2
            or len(data.get("meshes", [])) != 2 or data.get("cameras") or data.get("lights")):
        raise ValueError("Expected one clip and two skinned fighters only")
    clip = data["animations"][0]
    channels = {(c["target"]["node"], c["target"]["path"]): c["sampler"] for c in clip["channels"]}
    duration = (scene.frame_end - scene.frame_start) * scene.render.fps_base / scene.render.fps
    for rig in rigs:
        node = next(i for i, item in enumerate(data["nodes"]) if item.get("name") == rig.name)
        sampler = clip["samplers"][channels[node, "translation"]]
        times = data["accessors"][sampler["input"]]
        if abs(times["min"][0]) > 1e-5 or abs(times["max"][0] - duration) > 1e-5:
            raise ValueError(f"{rig.name} travel is out of sync")
    for skin in data["skins"]:
        if not any((i, "rotation") in channels for i in skin["joints"]):
            raise ValueError("A fighter is missing skeletal animation")
    print(f"Exported {clip['name']} with both fighters, {duration:.3f} s")


def export(path):
    if not bpy.app.background:
        raise RuntimeError("Run in background mode to leave the editable scene intact")
    if path.suffix.lower() != ".glb" or path.exists():
        raise ValueError("Choose a new .glb file")
    scene = bpy.context.scene
    scene.name = "Duel"
    scene.frame_set(scene.frame_start)
    rigs = [o for o in scene.objects if o.type == "ARMATURE"]
    bodies = [o for o in scene.objects if o.type == "MESH" and o.find_armature() in rigs]
    if len(rigs) != 2 or len(bodies) != 2 or {o.find_armature() for o in bodies} != set(rigs):
        raise ValueError("Open the duel scene with two armatures and one bound mesh each")
    bpy.ops.object.select_all(action="DESELECT")
    for rig in rigs:
        rig.select_set(True)
    for body in bodies:
        # glTF drives a skinned mesh through its joints alone. Keep the
        # first-frame world transform so its vertices and inverse binds agree.
        bind_matrix = body.matrix_world.copy()
        body.parent = None
        body.matrix_world = bind_matrix
        body.select_set(True)

    path.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.gltf(
        filepath=str(path), export_format="GLB", use_selection=True,
        export_skins=True, export_animations=True, export_animation_mode="SCENE",
        export_anim_scene_split_object=False, export_force_sampling=True,
        export_frame_range=True, export_anim_slide_to_zero=True,
        export_cameras=False, export_lights=False,
    )
    if "FINISHED" not in result:
        raise RuntimeError("Blender could not export the duel")
    verify(path, scene, rigs)


if __name__ == "__main__":
    export(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
