"""Fit a gold headdress and pendant earrings in the portrait's eye coordinates."""
from math import cos, pi, sin, tau

import bpy
from mathutils import Vector


GOLD, EDGE, BRONZE, GEM = range(4)


def _paint(name, color, metallic, roughness):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1)
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = mat.diffuse_color
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return mat


class _Ornament:
    def __init__(self):
        self.points, self.faces, self.slots, self.smooth = [], [], [], []

    def sweep(self, slot, path, normal=(0, -1, 0), sides=8, loop=False, facets=False):
        """Sweep oval rings along a profile of (position, half-width, depth)."""
        first = len(self.points)
        rings = len(path)
        for i, (center, width, depth) in enumerate(path):
            a = i-1 if loop else max(0, i-1)
            b = (i+1) % rings if loop else min(i+1, rings-1)
            tangent = (path[b][0]-path[a][0]).normalized()
            across = tangent.cross(Vector(normal)).normalized()
            out = across.cross(tangent)
            for j in range(sides):
                v = tau*j/sides
                self.points.append(center + across*(width*sin(v)) + out*(depth*cos(v)))
        start = len(self.faces)
        for i in range(rings if loop else rings-1):
            a = first + sides*i
            b = first + sides*((i+1) % rings)
            for j in range(sides):
                k = (j+1) % sides
                self.faces.append((a+j, a+k, b+k, b+j))
        if not loop:
            self.faces.append(tuple(reversed(range(first, first+sides))))
            self.faces.append(tuple(range(len(self.points)-sides, len(self.points))))
        count = len(self.faces)-start
        self.slots.extend([slot]*count)
        self.smooth.extend([not facets]*count)

    def stone(self, slot, x, y, z, width, height, depth, pendant=False):
        # The lower pavilion of a suspended drop is broader than the top.
        shape = [(-1,.04), (-.76,.67), (-.38,1), (-.21,1), (.8,.21), (1,.06)] if pendant else [
            (-1,.04), (-.28,.89), (0,1), (.28,.89), (1,.04)]
        self.sweep(slot, [(Vector((x,y,z+height*t)), width*s, depth*s) for t,s in shape],
                   facets=slot == GEM)

    def leaf(self, slot, controls, width, normal=(0,-1,0), rim=False):
        """A folded petal or feather with a raised vein and optional gold edging."""
        a,b,c,d = map(Vector, controls)
        path, ridge = [], []
        edges = ([], [])
        for i in range(11):
            t, u = i/10, 1-i/10
            p = a*u**3 + b*(3*t*u*u) + c*(3*t*t*u) + d*t**3
            tangent = ((b-a)*u*u + (c-b)*(2*u*t) + (d-c)*t*t).normalized()
            across = tangent.cross(Vector(normal)).normalized()
            out = across.cross(tangent)
            w = width*(.04+.96*sin(pi*t)**.87)
            h = .41*w
            path.append((p,w,h))
            r = min(.038,width*.17)*(.17+.83*sin(pi*t)**.6)
            ridge.append((p+out*h, r, r*.75))
            for edge, sign in zip(edges, (-1,1)):
                edge.append((p+across*(sign*w*.927)+out*(h*.31), r, r))
        self.sweep(slot, path, normal)
        self.sweep(EDGE, ridge, normal, sides=6)
        if rim:
            for edge in edges:
                self.sweep(GOLD, edge, normal, sides=6)

    def finish(self, name, rig, fit, palette):
        cx, eye, r = fit[:3]
        origin = Vector((cx,0,eye))
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([origin+p*r for p in self.points], [], self.faces)
        for mat in palette:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set("material_index", self.slots)
        mesh.polygons.foreach_set("use_smooth", self.smooth)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.vertex_groups.new(name="Head").add(list(range(len(self.points))), 1, "REPLACE")
        obj.modifiers.new("Skin", "ARMATURE").object = rig
        return obj


def _circlet(m, phoenix):
    # Seat the lower rail against the bun and follow its elliptical cross section.
    for slot, z, width, depth in ((BRONZE,4.04,.16,.083), (EDGE,3.89,.038,.067),
                                  (GOLD,4.20,.05,.075)):
        path = []
        for i in range(56):
            t = tau*i/56
            p = Vector((2.045*sin(t), .17-1.88*cos(t), z-.05*cos(t)))
            path.append((p, width, depth))
        m.sweep(slot, path, normal=(0,0,1), loop=True)
    for s in (-1,1):
        side = (s*.83,-.55,0)
        m.leaf(GOLD, [(1.33*s,-1.34,3.96),(1.86*s,-1.16,4.16),
                      (2.29*s,-.62,4.17),(2.41*s,-.30,4.81)], .23, side)
        m.leaf(GOLD, [(1.45*s,-1.26,4.05),(1.98*s,-.72,3.91),
                      (2.23*s,-.2,4.02),(2.34*s,.29,4.39)], .14, side)
        m.stone(EDGE, 1.86*s,-.82,4.17, .18,.245,.15)
        m.stone(GEM, 1.91*s,-.91,4.17, .135,.18,.12)
        if phoenix:
            # Leave an opening inside the rising side flames.
            curve = [(1.72,-.65,3.94,.11),(2.05,-.56,3.82,.113),(2.29,-.51,3.93,.119),
                     (2.39,-.46,4.15,.098),(2.32,-.41,4.45,.083),(2.30,-.41,4.68,.066),
                     (2.38,-.42,4.86,.042),(2.54,-.46,4.95,.008)]
            m.sweep(GOLD, [(Vector((s*x,y,z)),w,w) for x,y,z,w in curve])


def _lotus(m, phoenix):
    # The red enamel flower is shorter to make room for the bird above.
    def flower(slot, points, w, rim=False):
        if phoenix:
            points = [(x*.78, y, 3.79+(z-3.79)*.78) for x,y,z in points]
        m.leaf(slot, points, w*(.81 if phoenix else 1), rim=rim)

    fill = GEM if phoenix else GOLD
    for s in (-1,1):
        m.leaf(GOLD, [(.55*s,-1.77,3.95), (1.16*s,-1.64,4.33),
                      (1.38*s,-1.33,4.11), (1.82*s,-1.04,4.67)], .28, (s*.55,-.83,0))
        flower(fill, [(.09*s,-1.91,3.85), (.60*s,-1.86,4.29),
                      (.88*s,-1.80,4.98), (1.48*s,-1.41,5.35)], .42, True)
        flower(fill, [(.05*s,-1.98,3.86), (.63*s,-1.96,3.98),
                      (1.22*s,-1.77,4.29), (1.74*s,-1.29,4.24)], .21, True)
        flower(fill, [(.04*s,-2.05,3.87), (.42*s,-2.12,4.23),
                      (.78*s,-1.91,3.86), (1.13*s,-1.73,3.83)], .132)
    flower(fill, [(0,-1.92,3.77),(0,-2.0,4.37),(0,-1.82,5.19),(0,-1.58,5.82)], .55, True)
    z, w = (4.39,.82) if phoenix else (4.60,1)
    m.stone(EDGE, 0,-2.10,z, .411*w,.72*w,.175)
    m.stone(BRONZE, 0,-2.12,z, .377*w,.665*w,.18)
    m.stone(GEM, 0,-2.18,z, .331*w,.59*w,.205)


def _phoenix(m):
    # Broad breast, reverse curve at the neck, rounded brow and hooked bill.
    outline = [(-.40,-1.53,4.86,.08),(-.22,-1.54,5.10,.30),(.05,-1.48,5.35,.44),
               (.26,-1.41,5.59,.39),(.39,-1.33,5.84,.28),(.34,-1.26,6.05,.19),
               (.16,-1.20,6.26,.142),(.03,-1.13,6.44,.124),(.02,-1.12,6.61,.132),
               (.17,-1.12,6.78,.174),(.33,-1.13,6.86,.19),(.49,-1.15,6.87,.151),
               (.61,-1.16,6.83,.085),(.8,-1.17,6.8,.058),(.90,-1.18,6.75,.012)]
    m.sweep(GOLD, [(Vector((x,y,z)),w,.79*w) for x,y,z,w in outline], sides=12)
    m.stone(BRONZE, .396,-1.261,6.91, .078,.076,.052)
    m.stone(GEM, .405,-1.289,6.92, .043,.04,.039)
    for i in range(3):
        m.leaf(GOLD, [(.31,-1.11,6.95),(.03,-1.15,7.08-i*.08),
                      (-.23,-1.04,6.82-i*.09),(-.39-i*.14,-.95,7.19-i*.21)], .071)
    # Overlap the flight feathers from the tip inward, exposing the chiseled edges.
    for i in range(6):
        tip = (-2.29-.19*sin(i*.94), -.88, 7.31-.45*i)
        m.leaf(GOLD, [(-.11,-1.49,5.51),(-.76,-1.53-i*.043,6.28-i*.18),
                      (-2.11,-1.27-i*.09,5.99-i*.22),tip], .198, rim=True)
    for i in range(4):
        m.leaf(GOLD, [(.23,-1.66,5.81),(-.20,-1.91,5.18+i*.078),
                      (-.62,-1.94,5.18+i*.21),(-1.04-i*.16,-1.79,5.06+i*.31)], .126)


def _earrings(m):
    for s in (-1,1):
        x = s*2.27
        m.stone(GOLD, x,-.78,-.99, .137,.16,.13)
        m.stone(GEM, x,-.86,-.99, .099,.107,.095)
        m.sweep(EDGE, [(Vector((x,-.79,-1.07)),.032,.032),
                       (Vector((x+s*.10,-.87,-1.37)),.022,.022)])
        x += s*.10
        m.stone(GOLD, x,-.87,-1.31, .079,.089,.077)
        hoop = []
        for i in range(24):
            t = tau*i/24
            center = Vector((x+.21*sin(t)*(1-.34*cos(t)), -.87, -1.77+.46*cos(t)))
            hoop.append((center,.025,.028))
        m.sweep(EDGE, hoop, loop=True, sides=6)
        m.stone(GEM, x,-.87,-1.75, .147,.39,.13, pendant=True)
        m.stone(GOLD, x,-.87,-2.24, .052,.075,.054)
        # Faceted drops on a pair of fine, unequal gold chains.
        for row in (0,1):
            u = x+s*(.082+.125*row)
            h = -2.78+.265*row
            m.sweep(GOLD,[(Vector((x,-.87,-2.2)),.013,.013),
                          (Vector((u,-.936,h)),.010,.010)], sides=6)
            m.stone(EDGE, u,-.936,h,.052,.061,.051)
            m.stone(GEM, u,-.936,h-.153,.062,.161,.055,pendant=True)


def build(rig, fit, gem, crown, earrings):
    """Return the requested editable ornaments, each skinned to Head."""
    if crown not in ("lotus", "phoenix", "none"):
        raise ValueError("Choose lotus, phoenix or none for the crown")
    if crown == "none" and not earrings:
        return []
    palette = [_paint("Chased gold", (.91,.494,.142), .76,.25),
               _paint("Gold edge", (1,.766,.356), .59,.22),
               _paint("Antique gold", (.45,.169,.034), .68,.34),
               _paint("Cut stone", gem, .24,.15)]
    objects = []
    if crown != "none":
        piece = _Ornament()
        _circlet(piece, crown == "phoenix")
        _lotus(piece, crown == "phoenix")
        if crown == "phoenix":
            _phoenix(piece)
        objects.append(piece.finish("Crown", rig, fit, palette))
    if earrings:
        piece = _Ornament()
        _earrings(piece)
        objects.append(piece.finish("Earrings", rig, fit, palette))
    return objects
