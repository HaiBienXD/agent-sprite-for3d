"""Reconstruct two independent references and fit the stage weapons in rest space."""
from pathlib import Path

import bpy
from mathutils import Vector

import cultivator
import free_rig
import image_mesh
import image_rig
from .export_pair import bound_meshes, verify_bindings


def _streamers(m, hips, neck, crown, width, head_radius, *, tailored=False):
    # The tunic panels are defined in their original tailoring coordinates.
    # Resize them and their pivots together to fit this character's actual hips.
    sx = width / .19
    sz = hips / .96
    if not tailored:
        for sign, side in ((1, ".L"), (-1, ".R")):
            cultivator._tails(m, sign, side, False)
    m.vertices[:] = [(x*sx, y*sx, z*sz) for x, y, z in m.vertices]
    base = (crown - .24*(crown-neck)) * 1000
    span = (crown-hips)*870
    root_y = head_radius * 610
    hinge = base - span*.47
    weight = cultivator._joint("Hair", "HairTip", hinge, span*.13)
    for sign in (1, -1):
        path = [(sign*dx, root_y + dy, base - span*t, r)
                for dx, dy, t, r in ((0,0,0,19), (27,43,.04,22), (50,71,.19,17),
                                     (62,80,.42,22), (90,106,.65,27), (125,140,.83,19),
                                     (147,181,1,1))]
        m.stroke(weight, "trim", path, flat=.23)
        m.stroke(weight, "gold", [(x + sign*r*.82, y, z, max(.35, r*.12))
                                  for x,y,z,r in path], flat=.3)
    return sx, sz, base*.001, root_y*.001, hinge*.001, span*.001


def _equipment(rig, body, bounds, red, silk, grip=None):
    humanoid = "head" in bounds
    parts = cultivator._Builder()
    separate = rig.get("human")
    silk_parts = cultivator._Builder() if separate and silk else parts
    bones = rig.data.bones
    if humanoid and grip is None:
        hand = bones["Hand.R"]
        grip = hand.head_local.lerp(hand.tail_local, .63)
    elif not humanoid:
        grip = Vector((0, 0, .93))
    if silk and humanoid:
        waist = bones["Pelvis"].head_local.z
        neck = bones["Head"].head_local.z
        top = bones["Head"].tail_local.z
        width = min(.32, max(.10, (bounds["body"][1] - bounds["body"][0])*.44))
        radius = (bounds["head"][1]-bounds["head"][0])*.5
        sx, sz, z, y, hinge, span = _streamers(
            silk_parts, waist, neck, top, width, radius, tailored=rig.get("woven_coat", False))
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        edits = rig.data.edit_bones
        def bone(name, parent, head, tail):
            joint = edits.new(name)
            joint.head, joint.tail = head, tail
            if parent:
                joint.parent = edits[parent]

        bone("Sword", "Hand.R" if humanoid else None, grip, grip-Vector((0,0,.112)))
        if silk and humanoid:
            for side, sign in ((".R", -1), (".L", 1)):
                x = .105 * sx * sign
                bone("Robe"+side, "Pelvis", (x,.09*sx,1.08*sz), (x,.09*sx,.63*sz))
                bone("RobeTip"+side, "Robe"+side, (x,.17*sx,.63*sz), (x,.17*sx,.18*sz))
            bone("Hair", "Head", (0,y,z), (0,y,hinge))
            bone("HairTip", "Hair", (0,y+.08,hinge), (0,y+.08,z-span))
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    cultivator._jian(parts, (grip.x*1000, grip.z*1000))
    palette = {
        "ink": cultivator._paint("Sword grip", "171828", .17),
        "steel": cultivator._paint("Blade", "FFEAC9" if red else "C5E7FF", .75, .18),
        "aura": cultivator._paint("Edge", "FF3D5E" if red else "58BFFF", .23, .2, 2.5),
        "gold": cultivator._paint("Inlay", "FBC578", .69, .3),
        "light": cultivator._paint("Guard", "FFE6BC", .58, .23),
    }
    if silk and humanoid:
        for key, cool, warm in (("cloth", "E8F1FF", "981735"), ("deep", "244590", "490F2B"),
                                ("trim", "529CFF", "FF2849")):
            palette[key] = cultivator._paint("Silk " + key, warm if red else cool, .18)
    if separate:
        # Keep the weapon and the optional moving cloth independently editable.
        items = [(parts, "Sword")]
        if silk:
            items.append((silk_parts, "Silk"))
        for builder, name in items:
            used = set(builder.material)
            item = builder.finish(rig, {k: v for k, v in palette.items() if k in used})
            item.name = name
        return
    gear = parts.finish(rig, palette)
    # Preserve the original single-mesh workflow for ordinary image rigs.
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    gear.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    bpy.context.view_layer.update()


def _static(rig, parts, dest):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in [rig, *parts]:
        obj.select_set(True)
    result = bpy.ops.export_scene.gltf(filepath=str(dest), export_format="GLB", use_selection=True,
                                        export_skins=True, export_animations=False)
    if "FINISHED" not in result or not dest.is_file():
        raise RuntimeError("Could not export " + dest.name)
    if verify_bindings(dest, {obj.name: rig.name for obj in parts}).get("animations"):
        raise ValueError("Unexpected animation in " + dest.name)


def fit(path, style, depth, silk, index, dest, *, human=False, design=None):
    tag = ("A", "B")[index]
    name = "Fighter." + tag
    reference = "reference-" + tag
    try:
        grip = None
        if human:
            import human_detail
            body, rig, _, bounds, info, grip = human_detail.make(
                Path(path), depth, reference=reference, design=design, animate_hair=silk)
            rig["human"] = True
            info["human"] = True
        else:
            body, bounds, info = image_mesh.make(Path(path), style, depth, resolution=280,
                                                 reference=reference, wrap_cloth=silk)
            body.name = name + " mesh"
            if "head" in bounds:
                rig, _ = image_rig.bind(body, bounds, combat=True)
            else:
                # Give a wide creature enough space to pass its opponent in midair.
                size = max(body.dimensions)
                if size > 1.65:
                    for vertex in body.data.vertices:
                        vertex.co *= 1.65 / size
                    body.data.update()
                rig, _ = free_rig.bind([body])
                rig["body_height"] = body.dimensions.z
        mode = "biped" if "head" in bounds else "spine"
        rig.name = rig.data.name = name
        rig["reference_rig"] = mode
        _equipment(rig, body, bounds, bool(index), silk, grip)
        parts = bound_meshes([rig])
        if human:
            for obj in parts:
                obj.name = obj.data.name = name + " " + obj.name
                for child in obj.children:
                    if child.type == "CURVES":
                        child.name = child.data.name = name + " Strands"
            info.update(parts=[obj.name for obj in parts],
                        vertices=sum(len(obj.data.vertices) for obj in parts))
        filename = "fighter-" + tag.lower() + ".glb"
        _static(rig, parts, dest / filename)
    except (ValueError, RuntimeError, OSError) as exc:
        option = "--shape free auto" if index == 0 else "--shape auto free"
        if human:
            option = "a regular duel without --human"
        message = str(exc).replace("--shape free", option)
        raise ValueError(f"{name} ({Path(path).name}): {message}") from exc
    return rig, {**info, "fighter": name, "rig": mode, "model": filename,
                 "weapon": "hand" if mode == "biped" else "floating",
                 "silk": bool(silk and mode == "biped")}
