"""Fit a biped armature to the six reconstructed volumes and skin their vertices."""
from collections import defaultdict
from math import asin, atan2, degrees

import bpy
from mathutils import Vector

from motions import biped_spec


def _center(section, z, radius):
    """Center a joint between the silhouette edges at its own height."""
    xs = [p.x for p in section if abs(p.z - z) < radius]
    if not xs:
        return min(section, key=lambda p: abs(p.z - z)).x
    return (min(xs) + max(xs)) / 2


def _fit_arm(points, bounds):
    _, _, bottom, top = bounds
    height = top - bottom

    def section(fraction):
        z = top - fraction * height
        return Vector((_center(points, z, height * .045), 0, z))

    # Ignore the rounded cap at the shoulder and fingers at the other end.
    pivot = section(.14)
    axis = (section(.79) - pivot).normalized()
    length = max(axis.dot(p - pivot) for p in points)
    return pivot, axis, length


def _adapt_arms(spec, arms, bounds):
    for side, sign in ((".L", 1), (".R", -1)):
        pivot, axis, length = arms[side]
        spread = degrees(atan2(sign * axis.x, -axis.z))
        # Let relaxed hands drop toward the hips, allowing for bulky sleeves.
        body_edge = bounds["body"][1 if sign > 0 else 0]
        gap = sign * (body_edge - pivot.x) / length + .20
        neutral = min(max(0, spread), degrees(asin(max(.08, min(.65, gap)))))
        for clip in spec["clips"]:
            for key in clip["bones"]["UpperArm" + side]["rotation"]:
                rest = neutral * max(0, 1 - abs(key[3]) / 75)
                key[3] = round(key[3] + sign * (spread - rest), 5)

    # On wide heads, tip the raised forearm farther out to clear the cheek.
    pivot, _, length = arms[".L"]
    clearance = (bounds["head"][1] - pivot.x) / length - .30
    limit = 90 - degrees(asin(min(.72, max(-.36, clearance))))
    wave = next(c for c in spec["clips"] if c["name"] == "Wave")
    for key in wave["bones"]["Forearm.L"]["rotation"]:
        key[3] = round(key[3] * limit / 110, 5)


def _skeleton(center, hip, neck, crown, ankle, legs, arms):
    data = bpy.data.armatures.new("Character")
    rig = bpy.data.objects.new(data.name, data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    data.display_type = "STICK"
    bpy.ops.object.mode_set(mode="EDIT")

    def bone(name, head, tail, parent=None):
        b = data.edit_bones.new(name)
        b.head, b.tail, b.parent = head, tail, parent
        if parent and b.head == parent.tail:
            b.use_connect = True
        # Match local axes on both sides, including sloped A-pose arms.
        b.align_roll(Vector((0, 1 if tail[2] < head[2] else -1, 0)))
        return b

    waist = hip + .28 * (neck - hip)
    root = bone("Root", (center, 0, 0), (center, 0, hip * .25))
    pelvis = bone("Pelvis", (center, 0, hip), (center, 0, waist), root)
    chest = bone("Chest", pelvis.tail, (center, 0, neck), pelvis)
    bone("Head", chest.tail, (center, 0, crown), chest)
    for side, x in legs.items():
        # Vertical, equal links keep lateral spacing constant in the walk solve.
        thigh = bone("Thigh" + side, (x, 0, hip), (x, 0, (hip + ankle) / 2), pelvis)
        shin = bone("Shin" + side, thigh.tail, (x, 0, ankle), thigh)
        bone("Foot" + side, shin.tail, (x, 0, ankle * .2), shin)
        start, axis, length = arms[side]
        upper = bone("UpperArm" + side, start, start + axis * length * .39, chest)
        lower = bone("Forearm" + side, upper.tail, start + axis * length * .74, upper)
        bone("Hand" + side, lower.tail, start + axis * length, lower)
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def _skin(obj, regions, rig, arms, hip, neck, ankle):
    # Bucket smoothstep weights for bulk vertex assignment through Blender's API.
    # Each vertex has one or two influences and the weights add to exactly one.
    batches = defaultdict(list)

    def chain(index, distance, names, joints):
        for i, (pivot, radius) in enumerate(joints):
            if distance < pivot + radius:
                t = max(0, (distance - pivot + radius) / (2 * radius))
                w = round(256 * t * t * (3 - 2 * t))
                if w < 256:
                    batches[names[i], 256 - w].append(index)
                if w:
                    batches[names[i + 1], w].append(index)
                return
        batches[names[-1], 256].append(index)

    batches["Head", 256] = regions["head"]
    verts = obj.data.vertices
    for i in regions["body"]:
        chain(i, (verts[i].co.z - hip) / (neck - hip), ("Pelvis", "Chest"), ((.28, .21),))
    for side, (pivot, axis, length) in arms.items():
        arm = ("Chest", "UpperArm" + side, "Forearm" + side, "Hand" + side)
        for i in regions["arm" + side]:
            distance = (verts[i].co - pivot).dot(axis) / length
            chain(i, distance, arm, ((-.035, .12), (.39, .13), (.74, .10)))
        leg = ("Pelvis", "Thigh" + side, "Shin" + side, "Foot" + side)
        for i in regions["leg" + side]:
            distance = (hip - verts[i].co.z) / (hip - ankle)
            chain(i, distance, leg, ((0, .12), (.5, .15), (1, .09)))

    obj.vertex_groups.clear()
    groups = {b.name: obj.vertex_groups.new(name=b.name) for b in rig.data.bones if b.parent}
    for (name, weight), indices in batches.items():
        groups[name].add(indices, weight / 256, "REPLACE")
    obj.modifiers.new("Skin", "ARMATURE").object = rig


def bind(mesh_obj, bounds, *, combat=False):
    """Return the fitted rig and Idle, Walk and Wave keys for a front-facing mesh."""
    regions = defaultdict(list)
    verts = mesh_obj.data.vertices
    for v in verts:
        if len(v.groups) != 1:
            raise ValueError("Every reconstructed vertex must belong to one body region")
        regions[mesh_obj.vertex_groups[v.groups[0].group].name].append(v.index)
    sides = (".L", ".R")
    parts = {"head", "body", "leg.L", "leg.R", "arm.L", "arm.R"}
    if regions.keys() != parts or not parts <= bounds.keys():
        raise ValueError("The biped needs a separate head, torso, two arms and two legs")
    if any(bounds[name][3] <= bounds[name][2] for name in parts):
        raise ValueError("Cannot fit a biped to a collapsed body region")
    # Match both soles to the floor, fading the correction out below the knee.
    leg_parts = ["leg" + side for side in sides]
    hip = .96 * min(bounds[part][3] for part in leg_parts)
    neck = (bounds["head"][2] + bounds["body"][3]) / 2
    if not 0 < hip < neck < bounds["head"][3]:
        raise ValueError("Cannot locate the hips and neck. Use an upright front view.")
    ankle = hip * (.135 if combat else .24)
    for part in leg_parts:
        floor = bounds[part][2]
        knee = (hip + ankle) / 2
        if floor >= knee:
            raise ValueError("Cannot fit both legs to the floor. Use a standing front view.")
        for i in regions[part]:
            v = verts[i]
            if v.co.z < knee:
                v.co.z = (v.co.z - floor) * knee / (knee - floor)
    mesh_obj.data.update()

    points = {name: [verts[i].co.copy() for i in ids] for name, ids in regions.items()}
    center = _center(points["body"], hip, .08 * hip)
    legs = {side: _center(points["leg" + side], hip * .75, hip * .08) for side in sides}
    if combat:
        # Standing references often have splayed boots. Align the centers of
        # the soles with the knees before solving for lunges and sword flight.
        for side, x in legs.items():
            part = "leg" + side
            delta = x - _center(points[part], ankle * .60, ankle * .42)
            for i in regions[part]:
                v = verts[i]
                v.co.x += delta * max(0, min(1, (hip-v.co.z)/(hip-ankle)))
                # Extend the forefoot along -Y. Gently flatten the sole so
                # a full-body boot can plant at either end of a deep lunge.
                toe = max(0, min(1, 1.22-v.co.z/ankle))
                v.co.y -= min(.085, .6*ankle) * toe**2 * max(0, min(1, .5-v.co.y/ankle))
                if v.co.z < .2*ankle:
                    v.co.z *= max(0, v.co.z / (.2*ankle))**1.25
        mesh_obj.data.update()
    arms = {side: _fit_arm(points["arm" + side], bounds["arm" + side]) for side in sides}
    rig = _skeleton(center, hip, neck, bounds["head"][3], ankle, legs, arms)
    _skin(mesh_obj, regions, rig, arms, hip, neck, ankle)
    bpy.context.view_layer.update()
    # Limit toe rotation for large boots on short legs.
    depth = max(abs(p.y) for name in leg_parts for p in points[name] if p.z <= ankle)
    spec = biped_spec(hip - ankle, min(14, degrees(atan2(.16 * (hip - ankle), depth))))
    _adapt_arms(spec, arms, bounds)
    return rig, spec
