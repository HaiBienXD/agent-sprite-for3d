"""Longer cloth chains for a solo performer, and their secondary motion."""
from math import atan2, ceil, exp, sin, tanh, tau

import bpy
import numpy as np
from mathutils import Quaternion, Vector


# Four links per train leaf let a wave travel down it. The duel keeps its
# original pair, whose angles are keyed by the choreography.
TRAIN = ("Robe", "RobeMid", "RobeLow", "RobeTip")
APRON = ("Apron", "ApronTip")
FLAP = ("Flap", "FlapTip")
PLATE = "Pauldron"
_JOINTS = (1.03, .82, .61, .40)     # Leaf pivots as fractions of the hip height.
_FRONT = (.17, .02)                 # Skirt panel pivots, from hip toward neck.


def train_weights():
    """Pivots and blend radii along a leaf, measured down from the hip."""
    return [1-z for z in _JOINTS], [.12, .10, .10, .10]


def flap_weights(seat, side, angle, drop):
    """Hang the front of a side gore on its own joints, easing into the seat."""
    from human_body import _chain
    t = min(1., max(0., (angle-1.55)/.95))
    back = t*t*(3-2*t)
    total = {}
    for share, weights in ((1-back, _chain(("Pelvis", *(n+side for n in FLAP)), (.036, .186), (.036, .080), drop)),
                           (back, seat)):
        for name, amount in weights:
            total[name] = total.get(name, 0.)+share*amount
    # The layers store bulk weights in steps of 1/256.
    steps = {name: round(256*amount) for name, amount in total.items()}
    steps[max(steps, key=steps.get)] += 256-sum(steps.values())
    return [(name, amount/256) for name, amount in steps.items() if amount]


def _center(points, z):
    span = np.ptp(points[:, 2])*.025
    near = np.abs(points[:, 2]-z)
    return points[near <= max(span, near.min())].mean(axis=0)


def _points(name, rig):
    obj = next((o for o in bpy.context.scene.objects if o.type == "MESH"
                and o.name.split(".")[0] == name and o.find_armature() == rig), None)
    if obj is None:
        return None, None
    xyz = np.empty(len(obj.data.vertices)*3)
    obj.data.vertices.foreach_get("co", xyz)
    return obj, xyz.reshape(-1, 3)


def _slim(rig):
    """Draw covered limbs in, so that bent joints stay inside their clothes."""
    obj, xyz = _points("Body", rig)
    if obj is None:
        return
    cover = [("Trousers", ("Thigh", "Shin"), .84), ("Sleeves", ("UpperArm", "Forearm"), .82)]
    for cloth, names, scale in cover:
        if _points(cloth, rig)[0] is None:
            continue
        for side in (".L", ".R"):
            groups = {obj.vertex_groups[n+side].index for n in names if n+side in obj.vertex_groups}
            first, second = (rig.data.bones[n+side] for n in names)
            line = second.tail_local-first.head_local
            for i, vertex in enumerate(obj.data.vertices):
                held = sum(g.weight for g in vertex.groups if g.group in groups)
                if held < .02:
                    continue
                offset = Vector(xyz[i])-first.head_local
                along = offset.dot(line)/line.length_squared
                # Ease off at the open cuff, where the wrist shows.
                share = held*min(1., max(0., (.93-along)/.12))
                spine = first.head_local+line*along
                vertex.co = spine+(Vector(xyz[i])-spine)*(1-(1-scale)*share)
    # The seat turns with the hips while the trousers follow the thighs.
    hip, neck = rig.data.bones["Pelvis"].head_local, rig.data.bones["Head"].head_local
    for vertex in obj.data.vertices:
        share = min(1., max(0., (hip.z+.10*(neck.z-hip.z)-vertex.co.z)/.06))
        if share and any(obj.vertex_groups[g.group].name == "Pelvis" and g.weight > .5 for g in vertex.groups):
            vertex.co.y *= 1-.34*share
            vertex.co.x = hip.x+(vertex.co.x-hip.x)*(1-.14*share)
    obj.data.update()


def fit(rig):
    """Run each chain along the middle of the panel that it carries."""
    _slim(rig)
    hip = rig.data.bones["Pelvis"].head_local.copy()
    torso = rig.data.bones["Head"].head_local.z-hip.z
    chains = {}
    _, train = _points("Train", rig)
    if train is not None and len(train):
        for side, sign in ((".L", 1), (".R", -1)):
            leaf = train[(train[:, 0]-hip.x)*sign > 0]
            low = leaf[:, 2].min()
            path = [_center(leaf, z*hip.z) for z in _JOINTS]
            path.append(_center(leaf, low+.06*(path[-1][2]-low)))
            chains[side] = [name+side for name in TRAIN], path
    skirt, cloth = _points("Skirt", rig)
    if skirt is not None and APRON[0] in skirt.vertex_groups:
        for names in (list(APRON), *([n+side for n in FLAP] for side in (".L", ".R"))):
            groups = {skirt.vertex_groups[name].index for name in names}
            held = [sum(g.weight for g in v.groups if g.group in groups) > .4 for v in skirt.data.vertices]
            panel = cloth[held]
            path = [_center(panel, hip.z+z*torso) for z in _FRONT]
            path.append(_center(panel, panel[:, 2].min()+.012))
            chains[names[0]] = names, path
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        edits = rig.data.edit_bones
        for names, path in chains.values():
            parent = "Pelvis"
            for name, head, tail in zip(names, path, path[1:]):
                # The paired train pivots exist once the silk is fitted.
                bone = edits.get(name) or edits.new(name)
                bone.parent = edits[parent]
                bone.head, bone.tail = head, tail
                bone.align_roll(Vector((0, 1, 0)))
                parent = name
        for side in (".L", ".R"):
            if _points("Armor", rig)[0] is not None:
                plate = edits.new(PLATE+side)
                arm = edits["UpperArm"+side]
                plate.parent = arm.parent
                plate.head, plate.tail = arm.head, arm.head+(arm.tail-arm.head)*.5
                plate.roll = arm.roll
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")


# Per chain: pull toward the hanging shape from root to tip (1/s²), air drag
# (1/s), flutter speed (m/s), the sharpest bend between two links (radians)
# and the way it moves to clear the body, for the left one of a pair. The
# front panels also stop at their neighbors: how far a link may lean inward,
# outward and how much of it has to keep hanging.
_KINDS = {
    "train": dict(pull=(66., 56., 48., 42.), drag=2.7, loss=2.4, flutter=.26, bend=.50, out=(0, 1)),
    "hair": dict(pull=(74., 46.), drag=2.9, loss=2.5, flutter=.24, bend=.70, out=(0, 1)),
    "apron": dict(pull=(170., 150.), drag=2.0, loss=5.5, flutter=.12, bend=.80, out=(0, -1), fence=(.16, .16, .76)),
    "flap": dict(pull=(170., 150.), drag=2.0, loss=5.5, flutter=.12, bend=.80, out=(.6, -.8), fence=(.06, .60, .62)),
}
_LEGS = (("Thigh", "Shin", .098, .078), ("Shin", "Foot", .078, .070))
_STEPS = 6
_FLOOR = .035


class _Chain:
    def __init__(self, rig, names, kind):
        bones = rig.data.bones
        self.names, self.kind = names, kind
        self.parent = bones[names[0]].parent.name
        self.points = [bones[n].head_local.copy() for n in names]+[bones[names[-1]].tail_local.copy()]
        self.links = [b-a for a, b in zip(self.points, self.points[1:])]
        self.rest = [bones[n].matrix_local.to_quaternion() for n in names]
        self.phase = {"L": 0., "R": 1.9}.get(names[0][-1], .8)
        for key, value in _KINDS[kind].items():
            setattr(self, key, value)
        self.out = Vector((self.out[0]*(-1 if names[0].endswith(".R") else 1), self.out[1], 0))
        self.mirror = -1 if names[0].endswith(".R") else 1
        self.where = self.speed = None


def _chains(rig):
    bones = rig.data.bones
    found = []
    for side in (".L", ".R"):
        # Panels from a plain drape keep their pair of links.
        leaf = [n+side for n in TRAIN if n+side in bones]
        if leaf:
            found.append(_Chain(rig, leaf, "train"))
    for side in ("", ".L", ".R"):
        if "HairTip"+side in bones:
            found.append(_Chain(rig, ["Hair"+side, "HairTip"+side], "hair"))
    if APRON[0] in bones:
        found.append(_Chain(rig, list(APRON), "apron"))
        found += [_Chain(rig, [n+side for n in FLAP], "flap") for side in (".L", ".R")]
    return found


def _heading(turn):
    """The upright part of a rotation. Cloth hangs from it under gravity."""
    ahead = turn @ Vector((0, -1, 0))
    return Quaternion((0, 0, 1), atan2(ahead.x, -ahead.y))


class _Pose:
    """Joint transforms of one instant, blended between two sampled frames."""

    def __init__(self, a, b, t):
        self.turn = {n: a[n][0].slerp(b[n][0], t) for n in a}
        self.at = {n: a[n][1].lerp(b[n][1], t) for n in a}


def _sample(rig, action, frames, extra):
    names = ["Pelvis", "Chest", "Head", *(b+s for b in ("Thigh", "Shin", "Foot") for s in (".L", ".R")), *extra]
    rest = {n: rig.data.bones[n].matrix_local.to_quaternion().inverted() for n in names}
    rig.animation_data.action = action
    out = []
    for f in frames:
        bpy.context.scene.frame_set(f)
        out.append({n: (rig.pose.bones[n].matrix.to_quaternion() @ rest[n], rig.pose.bones[n].head.copy())
                    for n in names})
    return out


def _clear(point, chain, pose, home, reach):
    """Keep one point of a panel outside both legs."""
    front = home @ chain.out
    across = front.cross(Vector((0, 0, 1)))
    for side in (".L", ".R"):
        for a, b, r0, r1 in _LEGS:
            start, end = pose.at[a+side], pose.at[b+side]
            line = end-start
            t = min(1., max(0., (point-start).dot(line)/line.length_squared))
            gap = point-start-t*line
            # A panel is wider than the line that stands for it.
            gap -= across*(gap.dot(across)*.55)
            limit = r0+(r1-r0)*t+reach
            if gap.length < limit:
                way = gap+front*limit*.9
                if way.dot(front) < .25*way.length:
                    way = way-front*way.dot(front)+front*.6*limit
                way.normalize()
                depth = gap.dot(way)
                point = point+way*(-depth+max(0., depth*depth-gap.length_squared+limit*limit)**.5)
    return point


def _settle(chain, now, i, home):
    """Lay a link that reaches the floor out behind, at its full length."""
    if now[i].z >= _FLOOR:
        return False
    length = chain.links[i-1].length
    drop = max(-length, min(length, now[i-1].z-_FLOOR))
    flat = now[i]-now[i-1]
    flat.z = 0
    flat += home @ Vector((0, .35*length, 0))
    if flat.length < 1e-6:
        return False
    now[i] = now[i-1]+flat.normalized()*(length*length-drop*drop)**.5-Vector((0, 0, drop))
    return True


def _behind(point, chain, i, pose, bones):
    """Keep hair off the back. Its own rest line already clears the coat."""
    turn = pose.turn["Chest"]
    local = turn.inverted() @ (point-pose.at["Chest"])
    rest = chain.points
    height = local.z+bones["Chest"].head_local.z
    line = float(np.interp(-height, [-p.z for p in rest], [p.y for p in rest]))-.012
    if local.y < line:
        local.y = line
        return pose.at["Chest"]+turn @ local
    return point


def _unfold(chain, now, home):
    """Limit the bend between neighbors. Lined silk curls, it does not crease."""
    for i in range(2, len(now)):
        before, link = chain.links[i-2], chain.links[i-1]
        carried = (home @ before).rotation_difference(now[i-1]-now[i-2]) @ home @ link
        bend = carried.rotation_difference(now[i]-now[i-1])
        if bend.angle > chain.bend:
            now[i] = now[i-1]+Quaternion(bend.axis, chain.bend) @ carried


def _fence(chain, now, home):
    """Hold a skirt panel beside its neighbors, so that none slips through another."""
    inner, outer, hang = chain.fence
    for i, link in enumerate(chain.links, 1):
        way = home.inverted() @ (now[i]-now[i-1])/link.length
        rest = link/link.length
        lean = chain.mirror*(way.x-rest.x)
        way.x = rest.x+chain.mirror*min(outer, max(-inner, lean))
        flat = Vector((way.x, way.y, 0))
        most = (1-hang**2)**.5
        if way.z > -hang or flat.length > most:
            flat *= min(1., most/max(flat.length, 1e-6))
        way = Vector((flat.x, flat.y, -max(0., 1-flat.length_squared)**.5))
        now[i] = now[i-1]+home @ way*link.length


def _advance(chain, pose, wind, clock, h, bones):
    turn = pose.turn[chain.parent]
    home = _heading(turn)
    root = pose.at[chain.parent]+turn @ (chain.points[0]-bones[chain.parent].head_local)
    if chain.where is None:
        chain.where = [root.copy()]
        for link in chain.links:
            chain.where.append(chain.where[-1]+home @ link)
        chain.speed = [Vector() for _ in chain.where]
        chain.gust = Vector()
    past = chain.where
    now = [root]
    moving = (root-past[0])/h
    side, up = home @ Vector((1, 0, 0)), Vector((0, 0, 1))
    for i, link in enumerate(chain.links, 1):
        # Follow the mount near the root, then hang straight down below it.
        lean = home.slerp(turn, .45 if i == 1 else .12)
        goal = now[i-1]+lean @ link
        air = wind-chain.speed[i]
        gale = min(1., (wind-moving).length/4.)
        wave = clock-1.15*i+chain.phase
        breeze = chain.flutter*(.55+2.*gale)
        air = air+side*breeze*sin(wave)+up*breeze*.8*sin(wave*1.0+1.3)
        push = chain.pull[i-1]*(goal-past[i])+chain.drag*air*(1+.16*air.length)
        rate = (chain.speed[i]+h*push)*exp(-chain.loss*h)
        spot = past[i]+h*rate
        now.append(now[i-1]+(spot-now[i-1]).normalized()*link.length)
    _unfold(chain, now, home)
    if chain.kind in ("apron", "flap"):
        _fence(chain, now, home)
    for _ in range(2):
        for i in range(1, len(now)):
            if chain.kind == "hair":
                spot = _behind(now[i], chain, i, pose, bones)
            else:
                spot = _clear(now[i], chain, pose, home, .030)
                # The middle of a long link can still cross a knee.
                middle = now[i-1].lerp(now[i], .5)
                spot = spot+(_clear(middle, chain, pose, home, .024)-middle)*1.2
            now[i] = now[i-1]+(spot-now[i-1]).normalized()*chain.links[i-1].length
    drag = [.93 if i and _settle(chain, now, i, home) else 1. for i in range(len(now))]
    chain.speed = [(b-a)*k/h for a, b, k in zip(past, now, drag)]
    chain.where = now
    return home


def _turns(chain, home):
    """Bone rotations that lay the links along the simulated line.

    Each link turns on from the one above. Measured from the hanging shape, a
    leaf that whips past the horizontal would flip over.
    """
    out, turn = [], home
    for i, link in enumerate(chain.links):
        turn = (turn @ link).rotation_difference(chain.where[i+1]-chain.where[i]) @ turn
        out.append(turn)
    return out


def _simulate(rig, chains, poses, loop, travel, fps):
    bones = rig.data.bones
    n = len(poses)-1
    h = 1/(fps*_STEPS)
    seconds = n/fps
    # A whole number of waves closes the loop.
    beat = tau*max(1, round(seconds*1.5))/seconds if loop else tau*1.5
    for chain in chains:
        chain.where = None
    turns = [[] for _ in chains]

    def advance(a, b, f):
        for k in range(1, _STEPS+1):
            pose = _Pose(a, b, k/_STEPS)
            clock = beat*(f+k/_STEPS)/fps
            homes = [_advance(c, pose, travel, clock, h, bones) for c in chains]
        return homes

    if loop:
        for lap in range(max(2, ceil(4/seconds))):
            for f in range(n):
                homes = advance(poses[f], poses[f+1], f)
    else:
        # Let the panels settle on the first pose before it starts to move.
        for f in range(-3*fps, 0):
            homes = advance(poses[0], poses[0], f)
    for f in range(n+1):
        if f:
            homes = advance(poses[f-1], poses[f], f-1)
        for rows, chain, home in zip(turns, chains, homes):
            rows.append(_turns(chain, home))
    return turns


def bake(rig, actions):
    """Key hair, train and front panel so that they follow each clip.

    Chains that a clip already animates keep their own keys. The scene is
    sampled once per frame with the meshes hidden, then solved on its own.
    """
    chains = _chains(rig)
    if not chains:
        return
    scene = bpy.context.scene
    fps = scene.render.fps
    bones = rig.data.bones
    plates = [side for side in (".L", ".R") if PLATE+side in bones]
    arms = [name+side for name in ("UpperArm", "Forearm") for side in plates]
    hidden = [o for o in scene.objects if o.type != "ARMATURE" and not o.hide_viewport]
    # Hiding an object also drops it from the selection that gets exported.
    chosen = [o for o in hidden if o.select_get()]
    for obj in hidden:
        obj.hide_viewport = True
    try:
        for action, loop, speed in actions:
            keyed = {name for name in rig.pose.bones.keys()
                     if any(f'"{name}"' in path for path in _paths(action))}
            active = [c for c in chains if not keyed & set(c.names)]
            frames = range(int(action.frame_range[0]), int(action.frame_range[1])+1)
            poses = _sample(rig, action, frames, arms if plates else [])
            # An in-place clip travels toward -Y, so the air comes to meet it.
            wind = Vector((0, speed or 0., 0))
            for chain, rows in zip(active, _simulate(rig, active, poses, loop, wind, fps)):
                _key(rig, chain, rows, poses, frames, loop)
            for side in plates:
                if PLATE+side not in keyed:
                    _seat(rig, side, poses, frames)
    finally:
        for obj in hidden:
            obj.hide_viewport = False
        bpy.context.view_layer.update()
        for obj in chosen:
            obj.select_set(True)


def _paths(action):
    if hasattr(action, "fcurves"):
        return [c.data_path for c in action.fcurves]
    return [c.data_path for layer in action.layers for strip in layer.strips
            for bag in strip.channelbags for c in bag.fcurves]


def _soften(rows, loop):
    """Average each frame with its neighbors to calm a tip that snaps past a leg."""
    n = len(rows)-1
    out = []
    for i, row in enumerate(rows):
        if loop:
            near = rows[(i-1) % n], rows[(i+1) % n]
        else:
            near = rows[max(0, i-1)], rows[min(n, i+1)]
        calm = []
        for value, *others in zip(row, *near):
            total = value*2.
            for other in others:
                total = total+(other if value.dot(other) >= 0 else -other)
            calm.append(total.normalized())
        out.append(calm)
    return out


def _key(rig, chain, rows, poses, frames, loop):
    basis = []
    for turns, pose in zip(rows, poses):
        above = pose[chain.parent][0]
        row = []
        for rest, turn in zip(chain.rest, turns):
            row.append(rest.inverted() @ above.inverted() @ turn @ rest)
            above = turn
        basis.append(row)
    basis = _soften(basis, loop)
    last = len(basis)-1
    for j, name in enumerate(chain.names):
        bone = rig.pose.bones[name]
        bone.rotation_mode = "QUATERNION"
        gap = basis[last][j].rotation_difference(basis[0][j]) if loop else None
        previous = None
        for i, frame in enumerate(frames):
            value = basis[i][j]
            if loop:
                # Spread the last trace of drift so both ends match exactly.
                value = value @ Quaternion().slerp(gap, i/last)
            if previous is not None and value.dot(previous) < 0:
                value.negate()
            bone.rotation_quaternion = previous = value.copy()
            bone.keyframe_insert("rotation_quaternion", frame=frame, group=name)


def _seat(rig, side, poses, frames):
    """Tip a shoulder plate after the arm without rolling it over the chest."""
    bones = rig.data.bones
    rest = bones["Forearm"+side].head_local-bones["UpperArm"+side].head_local
    own = bones[PLATE+side].matrix_local.to_quaternion()
    bone = rig.pose.bones[PLATE+side]
    bone.rotation_mode = "QUATERNION"
    for frame, pose in zip(frames, poses):
        way = pose["Chest"][0].inverted() @ (pose["Forearm"+side][1]-pose["UpperArm"+side][1])
        swing = rest.rotation_difference(way)
        lift = Quaternion(swing.axis, .72*tanh(swing.angle*.60/.72))
        bone.rotation_quaternion = own.inverted() @ lift @ own
        bone.keyframe_insert("rotation_quaternion", frame=frame, group=bone.name)
