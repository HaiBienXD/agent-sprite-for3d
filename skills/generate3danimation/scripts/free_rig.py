"""Bind arbitrary meshes in world space, using a fitted spine or a custom layout."""
from math import pi, sin

import bpy
import numpy as np
from mathutils import Vector


def _points(obj):
    points = np.empty((len(obj.data.vertices), 3), dtype=np.float32)
    obj.data.vertices.foreach_get("co", points.ravel())
    world = np.asarray(obj.matrix_world)
    return points @ world[:3, :3].T + world[:3, 3]


def _spine(points, low, size):
    """Follow the middle of successive cross sections along the longest axis."""
    axis = int(size.argmax())
    position = (points[:, axis] - low[axis]) / size[axis]
    joints = []
    for t in np.linspace(.04, .96, 5):
        band = points[np.abs(position - t) < .15]
        center = low + size / 2
        if len(band):
            center = np.percentile(band, [5, 95], axis=0).mean(axis=0)
        center[axis] = low[axis] + t * size[axis]
        joints.append(center)
    names = ["Base", "Body", "Bend", "Tip"]
    return [(name, names[i-1] if i else None, joints[i], joints[i+1])
            for i, name in enumerate(names)]


def _layout(layout, low, size):
    rows = layout.get("bones") if isinstance(layout, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError("Rig layout requires a non-empty bones list")
    bones, seen = [], set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Each bone needs a name, head and tail")
        name, parent = row.get("name"), row.get("parent")
        if (not isinstance(name, str) or not name.strip() or "\0" in name
                or len(name.encode()) > 63 or name in seen):
            raise ValueError(f"Invalid or duplicate rig bone name {name!r}")
        if parent is not None and (not isinstance(parent, str) or parent not in seen):
            raise ValueError(f"Define parent {parent!r} before bone {name!r}")
        coords = np.asarray([row.get("head"), row.get("tail")], dtype=float)
        if coords.shape != (2, 3) or not np.all((0 <= coords) & (coords <= 1)):
            raise ValueError(f"{name}: head and tail must each be three numbers in [0, 1]")
        head, tail = low + coords * size
        if np.linalg.norm(tail - head) < 1e-6:
            raise ValueError(f"{name}: head and tail must be distinct in world space")
        bones.append((name, parent, head, tail))
        seen.add(name)
    return bones


def _skin(obj, points, bones, rig):
    # Linked instances at different transforms need independent vertex weights.
    if obj.data.users > 1:
        obj.data = obj.data.copy()
    groups = []
    for name, *_ in bones:
        group = obj.vertex_groups.get(name)
        if group:
            group.remove(list(range(len(points))))
        else:
            group = obj.vertex_groups.new(name=name)
        groups.append(group)
    starts = np.array([b[2] for b in bones])
    delta = np.array([b[3] for b in bones]) - starts
    lengths = np.linalg.norm(delta, axis=1)
    direction = delta / lengths[:, None]
    # Batch distances to bound memory for high-poly meshes. Subtract the nearest
    # distance before the exponential so even remote accessories get weights.
    batch = max(1, 65536 // len(bones))
    falloff = 2 * (.26 * np.median(lengths))**2
    for start in range(0, len(points), batch):
        v = points[start:start+batch, None, :] - starts
        along = np.einsum("ijk,jk->ij", v, direction).clip(0, lengths)
        v -= along[:, :, None] * direction
        d2 = np.einsum("ijk,ijk->ij", v, v)
        ids = np.argsort(d2, kind="stable")[:, :4]
        nearest = np.take_along_axis(d2, ids, axis=1)
        weights = np.exp((nearest[:, :1] - nearest) / falloff)
        weights[weights < 1e-5] = 0
        weights /= weights.sum(axis=1, keepdims=True)
        for index, (indices, values) in enumerate(zip(ids, weights), start):
            for group, weight in zip(indices, values):
                if weight:
                    groups[group].add([index], float(weight), "REPLACE")
    obj.modifiers.new("Skin", "ARMATURE").object = rig


def starter_motions(rig):
    # Bend in the front view where possible. Delayed peaks let tips follow
    # their parents instead of moving the whole mesh as one rigid piece.
    clips = []
    for name, frames, amplitude in (("Idle", 48, 1.8), ("Sway", 36, 7.0)):
        tracks = {}
        for bone in rig.data.bones:
            depth = len(bone.parent_recursive)
            basis = bone.matrix_local.to_3x3()
            normal = (0, 0, 1) if abs(basis.col[1].y) > .85 else (0, 1, 0)
            axis = basis.transposed() @ Vector(normal)
            scale = amplitude * (.25 if depth == 0 and bone.children else 1 / max(1, depth)**.5)
            keys = []
            for k in range(7):
                angle = scale * sin(k * pi / 3 - .55 * depth)
                keys.append([k * frames // 6, *(round(v * angle, 6) for v in axis)])
            tracks[bone.name] = {"rotation": keys}
        clips.append({"name": name, "frames": frames, "loop": True, "bones": tracks})
    return {"fps": 24, "clips": clips}


def bind(objects, layout=None):
    """Return an armature and a motion spec. Layout coordinates span the combined bounds."""
    objects = list(dict.fromkeys(objects))
    if not objects or any(o.type != "MESH" or not o.data.vertices for o in objects):
        raise ValueError("Binding needs non-empty mesh objects")
    if any(obj.find_armature() for obj in objects):
        raise ValueError("Found an existing armature. Animate that rig or supply unbound meshes.")
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    clouds = [_points(obj) for obj in objects]
    points = np.concatenate(clouds)
    low, size = points.min(axis=0), np.ptp(points, axis=0)
    if not np.isfinite(size).all() or size.max() < 1e-5:
        raise ValueError("Mesh bounds must be finite and non-degenerate")
    bones = _spine(points, low, size) if layout is None else _layout(layout, low, size)
    data = bpy.data.armatures.new("Skeleton")
    rig = bpy.data.objects.new("Skeleton", data)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    data.display_type = "STICK"
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        for name, parent, head, tail in bones:
            bone = data.edit_bones.new(name)
            bone.head, bone.tail = head, tail
            if parent:
                bone.parent = data.edit_bones[parent]
                bone.use_connect = bone.head == bone.parent.tail
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    for obj, cloud in zip(objects, clouds):
        _skin(obj, cloud, bones, rig)
    bpy.context.view_layer.update()
    return rig, starter_motions(rig)
