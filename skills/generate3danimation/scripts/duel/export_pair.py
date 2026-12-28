"""Export the two fighters as one timed GLB clip in a disposable Blender session.

blender -b --factory-startup --disable-autoexec duel.blend --python-exit-code 1 -P export_pair.py -- pair.glb
"""
import json
from pathlib import Path
import struct
import sys

import bpy


def bound_meshes(rigs):
    parts = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.find_armature() in rigs]
    if {o.find_armature() for o in parts} != set(rigs):
        raise ValueError("Each fighter needs at least one bound mesh")
    return parts


def verify_bindings(path, owners):
    """Check every exported layer against its original armature."""
    with path.open("rb") as stream:
        magic, version, length, size, chunk = struct.unpack("<4sIII4s", stream.read(20))
        if (magic, version, length, chunk) != (b"glTF", 2, path.stat().st_size, b"JSON"):
            raise ValueError("Expected a complete GLB 2.0 export")
        data = json.loads(stream.read(size))

    skins = data.get("skins", [])
    nodes = data.get("nodes", [])
    meshes = data.get("meshes", [])
    if sorted(s.get("name", "") for s in skins) != sorted(set(owners.values())):
        raise ValueError(f"{path.name}: expected a separate skin per fighter")
    joints = set()
    for skin in skins:
        ids = set(skin.get("joints", []))
        if not ids or min(ids) < 0 or max(ids) >= len(nodes) or joints & ids:
            raise ValueError(f"{path.name}: missing or shared fighter joints")
        joints.update(ids)
    parts = [node for node in nodes if "mesh" in node]
    if sorted(n.get("name", "") for n in parts) != sorted(owners):
        raise ValueError(f"{path.name}: exported mesh objects differ from the fitted layers")
    if {n["mesh"] for n in parts} != set(range(len(meshes))):
        raise ValueError(f"{path.name}: missing or unused mesh data")
    for part in parts:
        name, index = part["name"], part.get("skin", -1)
        if not 0 <= index < len(skins) or skins[index]["name"] != owners[name]:
            raise ValueError(f"{name}: expected a skin bound to {owners[name]}")
        primitives = meshes[part["mesh"]]["primitives"]
        if not primitives or not all({"POSITION", "JOINTS_0", "WEIGHTS_0"} <= p["attributes"].keys()
                                     for p in primitives):
            raise ValueError(f"{name}: missing skinned geometry")
    return data


def verify(path, scene, rigs, owners):
    data = verify_bindings(path, owners)
    if len(data.get("animations", [])) != 1 or data.get("cameras") or data.get("lights"):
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
    if len(rigs) != 2:
        raise ValueError("Open a duel scene with two armatures")
    bodies = bound_meshes(rigs)
    owners = {obj.name: obj.find_armature().name for obj in bodies}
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
    verify(path, scene, rigs, owners)


if __name__ == "__main__":
    export(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
