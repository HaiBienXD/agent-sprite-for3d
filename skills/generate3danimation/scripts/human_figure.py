"""Fit a CC0 MakeHuman unitard to the measured armature in its rest pose."""
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

from human_face import _smooth
from human_hands import _paint
from human_surface import cloth


def controls(config):
    """Adult frame interpolation and independent changes to the fitted outline."""
    defaults = {"frame": .5, "muscle": .25, "lean": .25, "waist": 1., "hips": 1.}
    if not isinstance(config, dict) or config.keys() - defaults.keys():
        raise ValueError("Use anatomy with optional frame, muscle, lean, waist and hips")
    values = {**defaults, **config}
    for name, value in values.items():
        low, high = (.92, 1.08) if name in ("waist", "hips") else (0., 1.)
        if type(value) not in (int, float) or not low <= value <= high:
            raise ValueError(f"Use anatomy.{name} between {low} and {high}")
    return values


def _cage(options):
    # Interpolate body proportions and embedded joint landmarks together.
    factors = np.array([1.])
    for name in ("frame", "muscle", "lean"):
        amount = options[name]
        factors = np.kron(factors, [1-amount, amount])
    path = Path(__file__).resolve().parents[1] / "assets" / "figure" / "unitard.npz"
    with np.load(path, allow_pickle=False) as data:
        model = np.einsum("k,kij->ij", factors, data["shapes"])
        n = len(data["weights"])
        joints = dict(zip(data["names"], model[n:]))
        weights = dict(zip(data["names"], data["weights"].T.astype(float)))
        return model[:n], data["faces"], joints, weights


def _aim(points, a, b, start, end, radius):
    """Turn a bone segment toward a new joint without elongating its girth."""
    direction = b-a
    t = (points-a) @ direction / np.dot(direction, direction)
    radial = points - a - t[:, None]*direction
    turn = Vector(direction).rotation_difference(Vector(end-start))
    return start + t[:, None]*(end-start) + (radial @ np.array(turn.to_matrix()).T)*radius


def _rest(tailor, options):
    points, faces, joint, w = _cage(options)
    bones = tailor.rig.data.bones
    def at(name):
        return np.asarray(bones[name].head_local)
    hip, neck = at("Pelvis"), at("Head")
    shoulder = at("UpperArm.L")
    root = joint["thigh_l"][2]
    top = joint["upperarm_l"][2]
    width = tailor.scale
    stature = (shoulder[2]-hip[2])/(top-root)
    transverse = np.clip(stature, .96, 1.11)*tailor.build
    z = points[:, 2]
    h = (z-root)/(top-root)
    # Keep a slight lumbar curve while centering the ribs inside the coat.
    axis = np.interp(h, [-.15, 0, .28, .49, .72, 1., 1.25],
                     [-.013, -.019, -.042, -.053, -.051, -.024, -.018])
    waist = np.exp(-((h-.50)/.225)**2)
    seat = np.exp(-((h-.02)/.28)**2)
    size = 1 + waist*(options["waist"]-1) + seat*(options["hips"]-1)
    span = 2*joint["upperarm_l"][0]
    rib = width*.38/span
    radial = transverse*(.94-.08*waist)*size
    out = np.zeros_like(points)
    out[:, 0] = hip[0]+points[:, 0]*(radial+(rib-radial)*_smooth((h-.75)/.25))
    out[:, 1] = (points[:, 1]-axis)*(.935-.07*waist)*size*tailor.depth
    out[:, 2] = hip[2]+stature*(z-root)
    throat = _smooth((h-.96)/.18)
    out[:, 2] += throat*(neck[2]-.044-hip[2]-stature*(joint["neck_01"][2]-root))
    upper = _smooth((out[:, 2]-neck[2]+.094)/.067)
    out[:, :2] = hip[:2] + (out[:, :2]-hip[:2])*(1-.40*upper[:, None])
    # Sloped clavicles and soft transition from the trapezius into the nape.
    out[:, 2] -= .009*upper
    out[:, 2] -= .008*np.exp(-((np.abs(out[:, 0])-.097)/.065)**2)*_smooth((h-.85)/.22)
    # Align both shoulders independently, even for an asymmetric A-pose.
    groups = {"Head": _smooth((out[:, 2]-neck[2]+.057)/.1)}
    groups["Chest"] = _smooth(((out[:, 2]-hip[2])/tailor.height-.09)/.43) * (1-groups["Head"])
    groups["Pelvis"] = 1-groups["Head"]-groups["Chest"]
    torso = out.copy()
    for side, suffix in ((".L", "_l"), (".R", "_r")):
        arm, fore, hand = ("UpperArm"+side, "Forearm"+side, "Hand"+side)
        a, b, c = (joint[label+suffix] for label in ("upperarm", "lowerarm", "hand"))
        start, hinge, wrist = map(at, (arm, fore, hand))
        radius = (.963-.055*options["frame"])*tailor.build
        high = _aim(points, a, b, start, hinge, radius)
        low = _aim(points, b, c, hinge, wrist, radius)
        arm_w, fore_w = w["upperarm"+suffix], w["lowerarm"+suffix]
        hand_w = w["hand"+suffix] + w.get("thumb_01"+suffix, 0.)
        influence = np.clip(arm_w+fore_w+hand_w, 0, 1)
        out += (high-torso)*arm_w[:, None]+(low-torso)*(fore_w+hand_w)[:, None]
        groups[arm], groups[fore], groups[hand] = arm_w, fore_w, hand_w
        # Ease the rotated forearm into the hand's elliptical wrist section.
        axis = (wrist-hinge)/np.linalg.norm(wrist-hinge)
        along = (out-wrist) @ axis
        ids = np.flatnonzero((fore_w+hand_w > .7) & (along > -.065))
        normal = np.cross(axis, (0., 1., 0.))
        sideward = (out[ids]-wrist) @ normal
        up = out[ids, 1] - wrist[1]
        a = np.arctan2(up, sideward)
        reach = np.minimum(along[ids], .011)
        cuff = (wrist + np.outer(reach, axis)
                + np.outer(.0165*np.cos(a), normal)
                + np.outer(.0238*np.sin(a), [0., 1., 0.]))
        out[ids] += (cuff-out[ids])*_smooth((along[ids]+.065)/.056)[:, None]
        for name in ("Head", "Chest", "Pelvis"):
            groups[name] *= 1-influence

        thigh, shin, foot = ("Thigh"+side, "Shin"+side, "Foot"+side)
        a, b, c = (joint[label+suffix] for label in ("thigh", "calf", "foot"))
        start, hinge, ankle = map(at, (thigh, shin, foot))
        leg = np.zeros_like(points)
        # Interpolate lateral drift along the two long bones. Preserve the
        # kneecap, ankle, calf bulge and the arch of the fitted foot.
        for k in range(2):
            mid = np.interp(z, [c[2], b[2], a[2]], [c[k], b[k], a[k]])
            offset = points[:, k]-mid
            width_scale = transverse*(.94-.06*options["frame"])*size
            around = width_scale if k == 0 else .962*tailor.depth
            foot_scale = .88 if k == 0 else .96
            around = around+(foot_scale-around)*_smooth((c[2]+.055-z)/.072)
            leg[:, k] = start[k] + offset*around
        leg[:, 2] = np.interp(z, [z.min(), c[2], b[2], a[2]],
                              [.017, ankle[2], hinge[2], start[2]])
        leg[:, 2] += np.maximum(0., z-a[2])*stature
        top_w, low_w = w["thigh"+suffix], w["calf"+suffix]
        foot_w = w["foot"+suffix]+w["ball"+suffix]
        influence = np.clip(top_w+low_w+foot_w, 0, 1)
        out += (leg-torso)*influence[:, None]
        groups[thigh], groups[shin], groups[foot] = top_w, low_w, foot_w
        for name in ("Head", "Chest", "Pelvis"):
            groups[name] *= 1-influence
    return out, faces, groups


def _skin(obj, groups):
    # Normalize after mapping the spine, clavicles and toe chains onto the
    # shorter game rig. Keep no more than four influences per vertex.
    columns = np.array(list(groups.values())).T
    columns[columns < .001] = 0.
    rank = np.argsort(-columns, axis=1)
    np.put_along_axis(columns, rank[:, 4:], 0., axis=1)
    columns /= columns.sum(axis=1, keepdims=True)
    amounts = np.rint(columns*256).astype(int)
    amounts[np.arange(len(amounts)), rank[:, 0]] += 256-amounts.sum(axis=1)
    for name, col in zip(groups, amounts.T):
        group = obj.vertex_groups.new(name=name)
        for level in np.unique(col[col > 0]):
            group.add(np.flatnonzero(col == level).tolist(), float(level)/256, "REPLACE")


def _surface(name, points, faces, groups, rig, palette, slots):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points.tolist(), [], faces.tolist())
    mesh.update()
    for mat in palette:
        mesh.materials.append(mat)
    mesh.polygons.foreach_set("material_index", np.asarray(slots, dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", [True]*len(faces))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    _skin(obj, groups)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    sub = obj.modifiers.new("Tailored surface", "SUBSURF")
    sub.levels = 1
    bpy.ops.object.modifier_apply(modifier=sub.name)
    obj.modifiers.new("Skin", "ARMATURE").object = rig
    return obj


def _trousers(tailor, body):
    """Cut a second surface from the fitted legs, retaining the same bend weights."""
    from human_brocade import _color
    pants = body.copy()
    pants.data = mesh = body.data.copy()
    pants.name = mesh.name = "Trousers"
    bpy.context.scene.collection.objects.link(pants)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    hip = tailor.hip.z
    ankle = tailor.rig.data.bones["Foot.L"].head_local.z
    # A small overlap at both ends tucks the trousers under belt and boot.
    hem, top = ankle+.24*(hip-ankle), hip+.20*tailor.height
    cut = [v for v in bm.verts if not hem < v.co.z < top or abs(v.co.x) > .26]
    bmesh.ops.delete(bm, geom=cut, context="VERTS")
    tone = _color(tailor, "leg.L", .703*hip, [.035, .04, .083])
    mesh.materials.clear()
    mesh.materials.append(cloth(_paint("Riding silk", tuple(tone*.94), roughness=.58), tailor.surface))
    if tailor.design.get("attire"):
        from human_legwear import trousers
        trousers(tailor, bm, mesh, tone, hip, ankle)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        return
    bm.normal_update()
    for v in bm.verts:
        t = (v.co.z-ankle)/(hip-ankle)
        wrinkle = np.exp(-((t-.51)/.067)**2)*np.sin(145*t + 33*v.co.x + 12*v.co.y)
        v.co += v.normal * float(.0065+.0024*wrinkle)
        if t < .39:
            center = Vector((tailor.rig.data.bones["Thigh.L" if v.co.x>0 else "Thigh.R"].head_local.x,
                             .013, v.co.z))
            v.co = v.co.lerp(center, min(.27, (.39-t)*2.5))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def _sleeves(tailor, body):
    """Cut smooth short-sleeve bindings without separating the shoulder mesh."""
    mesh = body.data
    mesh.materials.append(tailor.skin)
    mesh.materials.append(_paint("Binding", (.41, .26, .113), .53, .39))
    bm = bmesh.new()
    bm.from_mesh(mesh)
    groups = bm.verts.layers.deform.active
    # A shallow boat neckline follows the upper trapezius. Reuse the
    # neck material on both forearms and the separately articulated hands.
    z = tailor.neck.z - .068
    for height in (z-.004, z):
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                               plane_co=(0, 0, height), plane_no=(0, 0, 1), dist=.00001)
    for face in bm.faces:
        height = face.calc_center_median().z
        if height > z-.004:
            face.material_index = 1 if height > z else 2
    for side in (".L", ".R"):
        joint = tailor.rig.data.bones["UpperArm"+side]
        axis = (joint.tail_local-joint.head_local).normalized()
        idx = body.vertex_groups["UpperArm"+side].index
        # Only intersect the upper arm, so the opposite limb, torso and
        # legs stay continuous even when they cross the same cutting plane.
        for depth in (.47, .492):
            faces = [f for f in bm.faces if all(v[groups].get(idx, 0.) > .65 for v in f.verts)]
            edges = set(e for f in faces for e in f.edges)
            verts = set(v for f in faces for v in f.verts)
            bmesh.ops.bisect_plane(bm, geom=list(verts)+list(edges)+faces,
                                   plane_co=joint.head_local+axis*joint.length*depth,
                                   plane_no=axis, dist=.00001)
        parts = [body.vertex_groups[key+side].index for key in ("UpperArm", "Forearm", "Hand")]
        for face in bm.faces:
            if sum(face.verts[0][groups].get(j, 0.) for j in parts) < .6:
                continue
            t = (face.calc_center_median()-joint.head_local).dot(axis)/joint.length
            if t > .47:
                face.material_index = 1 if t > .492 else 2
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def fit(tailor):
    options = tailor.design["anatomy"]
    points, faces, groups = _rest(tailor, options)
    # Keep the neckline continuous around the open top of the unitard.
    outfit = cloth(_paint("Training silk", (.024, .037, .068), roughness=.55), tailor.surface)
    body = _surface("Body", points, faces, groups, tailor.rig,
                    [outfit], np.zeros(len(faces), dtype=np.int32))
    _trousers(tailor, body)
    _sleeves(tailor, body)
    return body
