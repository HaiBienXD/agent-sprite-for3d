"""Anatomical hands fitted to the wrists of an upright image armature."""
from collections import defaultdict
from math import asin, atan2, cos, pi, sin

import bpy
from mathutils import Quaternion, Vector


# Name, spacing across the knuckles, position along the palm, radius,
# three segment lengths and lateral spread. Dimensions in mm before fitting.
DIGITS = (("Index", -29, 90, 9.7, (39, 24, 19), -.12),
          ("Middle", -9, 94, 10, (43, 27, 20), -.025),
          ("Ring", 11, 90, 9.2, (40, 25, 19), .058),
          ("Pinky", 29, 81, 8, (33, 19, 17), .18))


def _paint(name, color, metal=0, roughness=.5):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs['Base Color'].default_value = mat.diffuse_color
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Metallic'].default_value = metal
    return mat


class _Hands:
    def __init__(self):
        self.points, self.faces, self.materials = [], [], []
        self.weights = defaultdict(list)
        self.chains = []

    def loft(self, rows, material, sides=16):
        """Sweep an oval with two axes transverse to the path."""
        start = len(self.points)
        for c, u, v, weights in rows:
            for i in range(sides):
                a = 2*pi*i/sides
                for name, w in weights:
                    if w:
                        self.weights[name, w].append(len(self.points))
                self.points.append(c + u*cos(a) + v*sin(a))
        for k in range(start, len(self.points)-sides, sides):
            for i in range(sides):
                a, b = k+i, k+(i+1)%sides
                self.faces.append((a, b, b+sides, a+sides))
        self.faces.append(tuple(reversed(range(start, start+sides))))
        self.faces.append(tuple(range(len(self.points)-sides, len(self.points))))
        self.materials.extend([material] * (2+(len(rows)-1)*sides))

    def digit(self, side, digit, radius, rest, closed, toward, glove=None):
        """Build one continuous fleshy surface and its three-joint chain."""
        names = [f"{digit}.{n:02d}{side}" for n in range(1, 4)]
        self.chains.append((side, names, rest, closed, toward))
        parent = "Hand" + side
        rows = []
        for j, name in enumerate(names):
            vector = rest[j+1] - rest[j]
            u = vector.cross(toward).normalized()
            v = u.cross(vector).normalized()
            # The palm-facing pad is fuller than the smoothly tapered back.
            r = radius * (1, .91, .82)[j]
            root = [(-.19,.77, .25), (0,1.05,.6)] if not j else [(0,1.11,.5)]
            samples = root + [(.19,1, .90), (.44,.94,1)]
            if j < 2:
                samples += [(.69,.94,1), (.84,1,.88)]
            else:
                samples += [(.71,.96,1), (.86,.81,1), (.96,.5,1), (1,.16,1)]
            for t, width, weight in samples:
                other = (names[j+1] if t > .5 and j < 2 else parent)
                weights = [(name, weight), (other, 1-weight)]
                pad = (.15 if j == 2 else .06) * sin(pi*t)
                c = rest[j] + t*vector + v*r*pad
                rows.append((c, u*r*width, -v*r*width*.94, weights))
            if glove and not j:
                # A cut-off finger with a rolled leather edge.
                end = .80 if digit == "Thumb" else .60
                cover = [(t, c, weights) for (t, _, _), (c, _, _, weights) in zip(samples, rows)]
                sleeve = []
                for t, swell in ((-.19,.98),(0,1.17),(.19,1.17),(.44,1.13),(end-.05,1.13),(end,1.15),(end+.02,1.02)):
                    near = min(cover, key=lambda row: abs(row[0]-t))
                    c = rest[0]+t*vector+v*r*.06*sin(pi*max(0., t))
                    sleeve.append((c, u*r*swell, -v*r*swell*.96, near[2]))
                glove.loft(sleeve, 0, 14)
            parent = name
        self.loft(rows, 0, 12)
        # Flush, curved, softly rounded nail plate on the distal phalanx.
        nail = []
        for t, width, offset in ((.22,.26,.84), (.31,.58,.84), (.58,.67,.80),
                                 (.8,.6,.73), (.89,.36,.68), (.93,.15,.65)):
            c = rest[-2] + vector*t - v*r*(offset-.066)
            nail.append((c, u*r*width, -v*r*.148, [(names[-1], 1)]))
        self.loft(nail, 1, 12)

    def fit(self, rig, side, glove):
        hand = "Hand" + side
        bone = rig.data.bones[hand]
        origin = bone.head_local.copy()
        axis = (bone.tail_local-origin).normalized()
        scale = min(1.04, max(.87, bone.length/.155)) * .001
        across = Vector((0, 1, 0))
        inward = axis.cross(across) * (1 if side == ".R" else -1)
        center = origin + axis*scale*18
        def point(a, w=0, p=0):
            return center + scale*(axis*a + across*w + inward*p)

        # Palm, wrist wrap and two metal borders.
        def palm(material, rings):
            rows = []
            for a, w, p, rw, rp in rings:
                rows.append((point(a,w,p), across*rw*scale,
                             axis.cross(across)*rp*scale, [(hand, 1)]))
            self.loft(rows, material, 24)

        palm(0, [(-32,0,0,24,17), (-10,0,0,23,16), (7,0,0,26,18), (21,-1,0,31,19),
                 (37,-2,0,38,18), (53,-1,-1,40,16), (72,0,-3,40,14),
                 (81,0,-3,39,13), (88,-6,-4,31,11), (94,-9,-4,16,8)])
        # Thenar pad joining the thumb base to the palm.
        palm(0, [(6,-11,10,5,4), (16,-14,11,12,8), (31,-19,13,15,9),
                 (44,-21,12,15,7), (55,-18,10,10,5), (63,-15,9,4,3)])
        if glove:
            # Cover the metacarpals, leaving the distal fingers and grip visible.
            def wrap(rings, mat):
                rows=[]
                for a,w,p,rw,rp in rings:
                    rows.append((point(a,w,p), across*rw*scale, axis.cross(across)*rp*scale,
                                 [(hand,1.)]))
                glove.loft(rows,mat,24)
            wrap([(-8,0,0,28,21),(10,0,0,32,22),(17,-2,0,35,22),
                  (33,-4,0,41,21),(55,-3,-1,42.5,18.5),(72,0,-3,42.5,16.5),
                  (82,-1,-3,42,15.5),(90,-3,-4,37,13.5),(97,-5,-4,28,10.5)],0)
            # The leather also covers the pad at the base of the thumb.
            wrap([(4,-10,9,8,6),(16,-14,11,14.5,10.5),(31,-19,13,17.5,11.5),
                  (44,-21,12,17.5,9.5),(56,-18,10,12,7),(64,-15,9,5,4)],0)
            wrap([(3,0,0,32,23),(7,0,0,33,24),(10,0,0,33,24)],1)
            # Two rows of stitches follow the back of the hand.
            for sign in (-1,1):
                rows=[]
                for a,w,p in ((9,11,22),(22,13,21),(35,14,20),(55,11,19),(71,4,19)):
                    c=point(a,w*sign,-p)
                    rows.append((c,across*scale*.8,axis.cross(across)*scale*1.2,[(hand,1.)]))
                glove.loft(rows,1,6)
        # The thumb rests away from the index finger. Its base rotates into
        # opposition, placing the distal pad across the curled fingertips.
        rest = [point(14,-17,4), point(40,-41,18), point(59,-56,31), point(77,-64,43)]
        grip = [point(14,-17,4), point(34,-35,33), point(39,-28,59), point(49,-8,60)]
        self.digit(side, "Thumb", 11.7*scale, rest, grip, across, glove)
        center_a, center_p = 73, 30
        for digit, w, a, r, lengths, fan in DIGITS:
            rest = [point(a,w,-4)]
            closed = rest.copy()
            x, z = a, -4
            for j, length in enumerate(lengths):
                # Each segment lies tangent to the sword grip expanded by
                # the pad radius, so even short fingers close around the hilt.
                dx, dz = center_a-x, center_p-z
                radius = 17/(scale*1000) + r * (1,.91,.82)[j]
                turn = atan2(dz,dx)-asin(min(.999, radius/(dx*dx+dz*dz)**.5))
                x, z = x+length*cos(turn), z+length*sin(turn)
                closed.append(point(x,w,z))
                direction = (axis + across*fan + inward*(.035,.14,.26)[j]).normalized()
                rest.append(rest[-1] + direction*scale*length)
            self.digit(side, digit, r*scale, rest, closed, inward, glove)
        return point(center_a, 0, center_p)

    def rig(self, obj):
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        edits = obj.data.edit_bones
        try:
            for side, names, rest, closed, toward in self.chains:
                parent = edits["Hand" + side]
                previous = Quaternion()
                for j, name in enumerate(names):
                    b = edits.new(name)
                    b.head, b.tail = rest[j], rest[j+1]
                    b.parent, b.use_connect = parent, j > 0
                    b.align_roll(toward)
                    # Desired phalanx rotation relative to the preceding
                    # phalanx, expressed in this bone's local rest axes.
                    rot = (rest[j+1]-rest[j]).rotation_difference(closed[j+1]-closed[j])
                    basis = b.matrix.to_quaternion()
                    b["curl"] = list(basis.inverted() @ previous.inverted() @ rot @ basis)
                    previous, parent = rot, b
        finally:
            bpy.ops.object.mode_set(mode="OBJECT")

    def join(self, body, skin, leather=False, complexion=None):
        mesh = bpy.data.meshes.new("Articulated hands")
        mesh.from_pydata(self.points, [], self.faces)
        mesh.update()
        mesh.polygons.foreach_set("material_index", self.materials)
        mesh.polygons.foreach_set("use_smooth", [True]*len(mesh.polygons))
        nail = tuple(min(1, c*.93+t) for c,t in zip(skin,(.19,.055,.065)))
        if leather:
            mesh.materials.append(_paint("Kidskin",skin,.08,.53))
            mesh.materials.append(_paint("Hand piping",(.75,.42,.133),.61,.32))
        else:
            mesh.materials.append(complexion or _paint("Hands", skin,roughness=.62))
            mesh.materials.append(_paint("Nails", nail, roughness=.33))
        obj = bpy.data.objects.new(mesh.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        for (name, weight), indices in self.weights.items():
            group = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
            group.add(indices, weight, "REPLACE")
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        body.select_set(True)
        bpy.context.view_layer.objects.active = body
        bpy.ops.object.join()
        bpy.context.view_layer.update()


def build(body, rig, skin_rgb, glove_color=None, complexion=None):
    """Construct both hands, returning the right grip in armature space."""
    hands = _Hands()
    glove = _Hands() if glove_color is not None else None
    right = hands.fit(rig, ".R",glove)
    hands.fit(rig, ".L",glove)
    if glove:
        bracers = next(obj for obj in bpy.context.scene.objects
                       if obj.type=="MESH" and obj.name.startswith("Bracers") and obj.find_armature()==rig)
        color = (.028,.017,.025) if glove_color[0]>glove_color[2] else (.021,.034,.102)
        glove.join(bracers,color,leather=True)
    hands.rig(rig)
    hands.join(body, skin_rgb, complexion=complexion)
    return right


def pose(rig, f):
    """Release the sword in flight and form a two-finger casting sign."""
    def window(start, end):
        t = max(0, min(1, (f-start+5)/5, (end+5-f)/5))
        return t*t*(3-2*t)
    identity = Quaternion()
    for side in (".R", ".L"):
        for i, digit in enumerate(("Thumb", "Index", "Middle", "Ring", "Pinky")):
            if side == ".R":
                curl = 1 - window(55,69) * (.87 - .022*i)
            else:
                cast = window(116,152)
                curl = (.28 + .05*i + .19*sin(f*.26 + i*.32)) * (1-cast)
                curl += (.84,.01,.035,1,1)[i]*cast
            for n in range(1,4):
                b = rig.pose.bones[f"{digit}.{n:02d}{side}"]
                b.rotation_mode = "QUATERNION"
                b.rotation_quaternion = identity.slerp(Quaternion(b.bone["curl"]), curl)
                b.keyframe_insert("rotation_quaternion", frame=f)
