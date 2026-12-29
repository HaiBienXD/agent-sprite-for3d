"""Background Blender side of forge3d.py. The source file is never saved in place."""
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from glb_check import check_glb
from pose_keys import create_actions
from blender_compat import export_selected


def load(path):
    if not path.is_file():
        raise FileNotFoundError(path)
    ext = path.suffix.lower()
    if ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    elif ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path), use_prepost_rot=True)
    elif ext == ".obj":
        if hasattr(bpy.ops.wm, "obj_import"):
            bpy.ops.wm.obj_import(filepath=str(path))
        else:
            bpy.ops.import_scene.obj(filepath=str(path))
    else:
        raise ValueError("Expected a .blend, .glb, .gltf, .fbx or .obj file")


def meshes(rig):
    return [obj for obj in bpy.context.view_layer.objects
            if obj.type == "MESH" and obj.find_armature() == rig]


def describe(rigs):
    def bone_info(b):
        return {"name": b.name, "parent": b.parent.name if b.parent else None,
                "head": list(b.head_local), "tail": list(b.tail_local),
                "axes": [list(axis) for axis in b.matrix_local.to_3x3().col],
                "connected": b.use_connect, "deform": b.use_deform}

    scene = bpy.context.scene
    return {
        "blender": bpy.app.version_string, "fps": scene.render.fps / scene.render.fps_base,
        "rigs": [{"name": rig.name, "meshes": [obj.name for obj in meshes(rig)],
                  "bones": [bone_info(b) for b in rig.data.bones]} for rig in rigs],
        "actions": [{"name": a.name, "range": list(a.frame_range)} for a in bpy.data.actions],
    }


def activate(rig, action, loop):
    scene = bpy.context.scene
    rig.animation_data.action = None
    for bone in rig.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
    rig.animation_data.action = action
    start, end = (int(f) for f in action.frame_range)
    # The end pose belongs in GLB, but playing it again at the seam adds a pause.
    scene.use_preview_range = False
    scene.frame_start, scene.frame_end = start, end - int(loop)
    scene.frame_set(start)


def clip_info(action, loop, speed):
    start, end = action.frame_range
    if start < 0 or start >= end or not start.is_integer() or not end.is_integer():
        raise ValueError(f"{action.name}: expected a positive duration and whole frames starting at 0 or later")
    render = bpy.context.scene.render
    return {"name": action.name, "start": int(start), "frames": int(end - start),
            "seconds": (end-start) * render.fps_base / render.fps, "loop": loop,
            **({"speed_mps": speed} if speed is not None else {})}


def export_glb(path, rig, objects, actions):
    # The editable file has already been saved. Isolate only the requested actions
    # for export, with one strip per action and no inherited mesh or NLA clips.
    data = rig.animation_data
    data.action = None
    for track in list(data.nla_tracks):
        data.nla_tracks.remove(track)
    for action, _, _ in actions:
        track = data.nla_tracks.new()
        track.strips.new(action.name, int(action.frame_range[0]), action)
        track.mute = True
    for mesh in objects:
        mesh.animation_data_clear()
        if mesh.data.shape_keys:
            mesh.data.shape_keys.animation_data_clear()
    export_selected(path)


def build(job, rig, defaults=None):
    objects = meshes(rig)
    if not objects:
        raise ValueError(f"No mesh bound to {rig.name}. Bind the mesh to the rig before animating.")
    out = Path(job["output_dir"])
    scene = bpy.context.scene
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    for obj in [rig, *objects]:
        obj.hide_set(False)
        obj.hide_viewport = False
        obj.hide_select = False
        obj.select_set(True)
    bpy.context.view_layer.objects.active = rig
    rig.data.pose_position = "POSE"
    data = rig.animation_data_create()
    if data.action:
        data.action.use_fake_user = True
    data.action = None
    data.use_nla = False
    data.action_influence = 1
    data.action_blend_type = "REPLACE"
    for bone in rig.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)

    if job.get("action"):
        actions = []
        for name in job["action"]:
            action = bpy.data.actions.get(name)
            if not action or name in [item[0].name for item in actions]:
                raise ValueError(f"Unknown or repeated action {name!r}. Run inspect to list actions.")
            action.use_fake_user = True
            actions.append((action, name in job["loop"], None))
    else:
        if defaults and not job.get("spec"):
            spec = defaults
        elif job.get("auto"):
            from free_rig import starter_motions
            spec = starter_motions(rig)
        elif job["command"] == "demo":
            from motions import demo_spec
            spec = demo_spec()
        else:
            spec = json.loads(Path(job["spec"]).read_text(encoding="utf-8-sig"))
        actions = create_actions(spec, rig)
        if rig.get("flow"):
            import human_flow
            human_flow.bake(rig, actions)
        (out / "motion.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")

    clips = [clip_info(*item) for item in actions]
    previews = list(dict.fromkeys(job["preview"]))
    by_name = {item[0].name: item for item in actions}
    for name in previews:
        if name not in by_name:
            raise ValueError(f"Preview clip {name!r} is not in the export")
    activate(rig, *actions[0][:2])
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "animation.blend"), relative_remap=True)
    export_glb(out / "animation.glb", rig, objects, actions)
    verified = check_glb(out / "animation.glb", clips)
    report = {"blender": bpy.app.version_string, "rig": rig.name,
              "fps": scene.render.fps / scene.render.fps_base,
              "clips": clips, "verified": verified}
    if previews:
        from preview import render_frames
        for obj in scene.objects:
            if obj.type == "MESH":
                obj.hide_render = obj not in objects
        report["previews"] = []
        for index, name in enumerate(previews, 1):
            activate(rig, *by_name[name][:2])
            frames = list(range(scene.frame_start, scene.frame_end + 1))
            # Imported action names can include path separators.
            folder = "preview" if len(previews) == 1 else f"preview/{index:02d}"
            paths = render_frames(out / folder, frames, job["size"], job["azimuth"])
            report["previews"].append({"clip": name, "directory": folder, "count": len(paths)})
    return report


def generate(job):
    from free_rig import bind
    path = Path(job["input"])
    layout = json.loads(Path(job["layout"]).read_text(encoding="utf-8-sig")) if job["layout"] else None
    if job["layout"] and not isinstance(layout, dict):
        raise ValueError("Expected a skeleton layout object containing bones.")
    source = {"type": job["command"]}
    if job.get("human"):
        import human_detail
        armed = bool(job.get("sword"))
        body, rig, spec, bounds, info, grip = human_detail.make(
            path, job["depth"], design=job.get("design"), animate_hair=armed, flow=armed)
        if armed:
            import swordplay
            swordplay.equip(rig, body, bounds, grip, info["design"])
            info["sword"] = True
            spec = swordplay.moves(rig)
        else:
            human_detail.gestures(rig, spec)
        for obj in meshes(rig):
            # The layers have to travel along when someone moves the character.
            if obj.parent is None:
                obj.parent = rig
        source.update(info)
        source.update(human=True, rig="biped")
        return {**build(job, rig, spec), "source": source}
    bounds = {}
    if job["command"] == "image":
        from image_mesh import make
        obj, bounds, info = make(path, "free" if layout is not None else job["shape"], job["depth"])
        source.update(info)
        objects = [obj]
    else:
        load(path)
        objects = [o for o in bpy.context.view_layer.objects if o.type == "MESH" and o.visible_get()]
    if "head" in bounds:
        import image_rig
        source["rig"] = "biped"
        rig, spec = image_rig.bind(obj, bounds)
    else:
        source["rig"] = "custom" if layout is not None else "spine"
        rig, spec = bind(objects, layout)
    if layout is not None:
        (Path(job["output_dir"]) / "layout.json").write_text(json.dumps(layout, indent=2) + "\n", encoding="utf-8")
    return {**build(job, rig, spec), "source": source}


def main(job):
    if job["command"] == "duel":
        from duel.scene import build as build_duel
        return build_duel(Path(job["output_dir"]), job)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if job["command"] in ("image", "bind"):
        return generate(job)
    if job["command"] == "demo":
        from courier import build as make_courier
        rig = make_courier()
    else:
        load(Path(job["input"]))
        rigs = [o for o in bpy.context.view_layer.objects if o.type == "ARMATURE"]
        if job["command"] == "inspect":
            return describe(rigs)
        matches = [obj for obj in rigs if not job["rig"] or obj.name == job["rig"]]
        if len(matches) != 1:
            raise ValueError(f"Select one armature with --rig. Found {[o.name for o in rigs]}")
        rig = matches[0]
    return build(job, rig)


if __name__ == "__main__":
    request = Path(sys.argv[sys.argv.index("--") + 1])
    result = main(json.loads(request.read_text(encoding="utf-8")))
    request.with_name("result.json").write_text(json.dumps(result), encoding="utf-8")
