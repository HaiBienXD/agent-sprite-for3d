"""Bind a fitted neutral head to a generated Blender character."""
import re

import bpy
import numpy as np
from mathutils import Vector

from face_bundle import load_bundle
import human_eyes
import human_face


def _texture(path, reference, tile):
    """Pack only the chosen tile under a project-relative display name."""
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError(f"Invalid PNG for face tile {tile}")
    image = bpy.data.images.load(str(path), check_existing=False)
    if not all(image.size):
        raise ValueError(f"Unreadable face texture {tile}")
    label = re.sub(r"[^a-zA-Z0-9_-]", "-", reference)[:28]
    image.name = f"{label}-face-{tile}.png"
    image.filepath_raw = " " * len(image.filepath_raw.encode())
    image.filepath_raw = "//" + image.name
    image.pack(data=data, data_len=len(data))
    return image


def _material(tile, path, skin, reference):
    if tile == 1001:
        name, rgba, rough = "Complexion", (*skin, 1), .56
    elif tile in (1002, 1004):
        name, rgba, rough = "Eye interior", (.73, .68, .62, 1), .28
    elif tile in (1003, 1005):
        name, rgba, rough = "Cornea", (.96, .98, 1., .035), .08
    elif tile == 1006:
        name, rgba, rough = "Teeth", (.65, .58, .48, 1), .33
    else:
        name, rgba, rough = "Tongue", (.33, .075, .06, 1), .42
    mat = bpy.data.materials.new(f"{name} {tile}")
    mat.use_nodes = True
    mat.diffuse_color = rgba
    nodes = mat.node_tree.nodes
    inputs = nodes.get("Principled BSDF").inputs
    inputs["Base Color"].default_value = rgba
    inputs["Roughness"].default_value = rough
    if rgba[3] < 1:
        inputs["Alpha"].default_value = rgba[3]
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
        elif hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
    if path:
        node = nodes.new("ShaderNodeTexImage")
        node.image = _texture(path, reference, tile)
        node.extension = "EXTEND"
        node.location = (-480, 270)
        mat.node_tree.links.new(node.outputs["Color"], inputs["Base Color"])
        nodes.active = node
    return mat


def _align(eyes, fit, config):
    # Rotate to +Z up / -Y forward first. A small rigid correction levels
    # the eye axis so asymmetry is retained without stretching the face.
    cx, eye, r = fit[:3]
    scale = config.get("scale", 1.)
    offset = np.asarray(config.get("offset", (0., 0., 0.)), dtype=float)
    if (type(scale) not in (int, float) or not .75 <= scale <= 1.25
            or offset.shape != (3,) or not np.isfinite(offset).all()):
        raise ValueError("Face fitting needs a scale from .75 to 1.25 and a finite XYZ offset")
    center = (eyes[".L"] + eyes[".R"]) * .5
    axis = eyes[".L"] - eyes[".R"]
    distance = np.linalg.norm(axis)
    if distance < 1e-6:
        raise ValueError("Face eye spacing is too small to fit")
    basis = np.array(((1., 0., 0.), (0., 0., -1.), (0., 1., 0.)))
    align = Vector(basis @ axis).rotation_difference(Vector((1., 0., 0.)))
    unit = float(r * scale)
    transform = (np.asarray(align.to_matrix()) @ basis).T * (2*unit / distance)
    target = np.array((cx, -2.22*r, eye)) + offset
    return center, target, transform, unit


def _surface(bundle, xyz, fit, reference):
    mesh = bpy.data.meshes.new("Portrait")
    mesh.from_pydata(xyz.tolist(), [], bundle["triangles"].tolist())
    mesh.update()
    mesh.polygons.foreach_set("use_smooth", [True]*len(mesh.polygons))
    # Author a material slot for each used tile. This preserves seams in
    # Blender and gives glTF ordinary UVs without an external UDIM reader.
    tiles, slots = np.unique(bundle["tiles"], return_inverse=True)
    for tile in tiles:
        path = bundle["textures"].get(int(tile))
        mesh.materials.append(_material(int(tile), path, fit[4], reference))
    mesh.polygons.foreach_set("material_index", slots.astype(np.int32).ravel())
    layer = mesh.uv_layers.new(name="Face")
    layer.data.foreach_set("uv", bundle["uv"].astype(np.float32).ravel())
    obj = bpy.data.objects.new("Portrait", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _bind(obj, rig, bundle, xyz, target, unit, fit):
    ocular = np.isin(bundle["tiles"], (1002, 1003, 1004, 1005))
    globe = np.zeros(len(xyz), dtype=bool)
    globe[bundle["triangles"][ocular]] = True
    if np.any(globe[bundle["triangles"][~ocular]]):
        raise ValueError("Eye surfaces must be separate from the skin")
    ids = np.flatnonzero(~globe)
    obj.vertex_groups.new(name="Head").add(ids.tolist(), 1., "REPLACE")
    obj.modifiers.new("Skin", "ARMATURE").object = rig
    x, y, z = ((xyz[ids] - target) / unit).T
    adjusted_fit = (target[0], target[2], unit, *fit[3:])
    human_face._controls(obj, rig, adjusted_fit, (ids, x, -z, 2.22-y))

    # The built-in controls assume the eye line lies at -2.22 units in Y.
    # Keep their pivots aligned when the artist offsets or scales the head.
    shift = float(target[1] + 2.22*unit)
    if abs(shift) > 1e-7:
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        try:
            for bone in rig.data.edit_bones:
                if bone.name == "Jaw" or bone.name.startswith(("Brow.", "UpperLid.", "LowerLid.")):
                    bone.head.y += shift
                    bone.tail.y += shift
        finally:
            bpy.ops.object.mode_set(mode="OBJECT")

    pivots = {}
    for side, sign in ((".L", 1), (".R", -1)):
        pivots[side] = Vector(target + (sign*unit, 0., 0.))
        indices = np.flatnonzero(globe & ((xyz[:, 0] >= target[0]) == (sign > 0)))
        if not len(indices):
            raise ValueError(f"Missing eye vertices on side {side}")
        obj.vertex_groups.new(name="Eye" + side).add(indices.tolist(), 1., "REPLACE")
    human_eyes.bind(rig, pivots)


def build(rig, fit, config, reference):
    """Create a single skinned Portrait and return path-free source counts."""
    bundle = load_bundle(config["work"], controls=config.get("controls", False),
                         iris=config.get("iris", False))
    center, target, transform, unit = _align(bundle["eyes"], fit, config)
    xyz = (bundle["vertices"] - center) @ transform + target
    obj = _surface(bundle, xyz, fit, reference)
    _bind(obj, rig, bundle, xyz, target, unit, fit)
    if bundle["expressions"]:
        obj.shape_key_add(name="Basis", from_mix=False)
        for label, delta in bundle["expressions"].items():
            key = obj.shape_key_add(name=label, from_mix=False)
            key.data.foreach_set("co", (xyz + delta @ transform).astype(np.float32).ravel())
    bpy.context.view_layer.update()
    return {"vertices": len(xyz), "triangles": len(bundle["triangles"]),
            "texture_tiles": sorted(bundle["textures"]),
            "shape_keys": len(bundle["expressions"]), "iris": config.get("iris", False),
            "scale": config.get("scale", 1.), "offset": config.get("offset", [0., 0., 0.])}
