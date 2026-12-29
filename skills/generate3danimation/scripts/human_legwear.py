"""Sculpted riding breeches and articulated greaves from the fitted leg lengths."""
from math import cos, exp, pi, sin, tau

import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

from human_body import _chain, _rounded
from human_brocade import _color, _Patch
from human_hands import _paint


def _palette(tailor):
    if not hasattr(tailor, "leg_palette"):
        hot = tailor.design["attire"]["motif"] == "flame"
        gem = np.asarray(tailor.design["gem"])
        seat = _color(tailor, "leg.L", .703*tailor.hip.z, [.035, .04, .083])
        cloth = _color(tailor, "body", tailor.hip.z+.64*tailor.height, gem)
        base = seat*.57 if hot else cloth*.91 + .034
        lacquer = .41*(cloth if hot else seat) + .22*gem
        tailor.leg_palette = (
            _paint("Boot kid", tuple(base), .12, .43),
            _paint("Lacquered greave", tuple(lacquer), .36, .32),
            _paint("Antique piping", (.398,.169,.048), .67, .32),
            _paint("Cut cabochon", tuple(.58*gem+.34), .29, .17))
    return tailor.leg_palette


class _Greave(_Patch):
    """Place chased metal and stones in the same radial frame as the leather."""
    def __init__(self, tailor, side):
        bones = tailor.rig.data.bones
        self.layer = tailor.boots
        hip = bones["Thigh"+side].head_local
        self.cx = hip.x
        self.ankle = bones["Foot"+side].head_local.z
        self.span = hip.z-self.ankle
        self.height = self.ankle + .41*self.span
        self.scale = tailor.build, tailor.depth
        self.chain = ["Pelvis", "Thigh"+side, "Shin"+side, "Foot"+side]
        self.leather, self.plate, self.edge, self.glint = _palette(tailor)
        self.gold = tailor.gold
        self.gem = tailor.trim
        self.fire = tailor.design["attire"]["motif"] == "flame"
        # Heights from the floor, radii and heel setback in millimeters.
        # Dense knots through the instep preserve the arch as the foot bends.
        self.profile = np.asarray(list(_rounded([
            (.019,53,127,-67), (.043,54,129,-68), (.062,51,124,-65),
            (.072,49,117,-58), (.081,46,95,-40), (.096,44,70,-15),
            (.119,42,55,0), (.149,42,53,4),
            (self.ankle+.144*self.span,52,62,8),
            (self.ankle+.258*self.span,68,80,16),
            (self.ankle+.329*self.span,68,78,15),
            (self.ankle+.397*self.span,62,71,8),
            (self.ankle+.440*self.span,62,71,8)], 4))).T

    def sample(self, a, h, lift=0., size=None):
        z = self.height*h
        if size is None:
            series = self.profile
            w, d, cy = (np.interp(z, series[0], row) for row in series[1:])
        else:
            w, d, cy = size
        u, f = sin(a), cos(a)
        toe = max(0., 1-z/.112)
        v = np.sign(u)*abs(u)**(1-.38*toe)
        q = np.sign(f)*abs(f)**(1-.44*toe)
        x = self.cx + .001*self.scale[0]*w*v
        y = .001*self.scale[1]*(cy-d*q)
        radial = Vector((u/w, -f/d, 0.)).normalized()
        point = Vector((x,y,z)) + lift*.001*radial
        weights = _chain(self.chain, (0.,.50,1.), (.095,.121,.075), 1-(z-self.ankle)/self.span)
        return point, radial, weights

    def skin(self, sections, mat, cap=False):
        rings = []
        for height, lift, *profile in sections:
            ring = []
            for i in range(40):
                a = tau*i/40
                h = height(a) if callable(height) else height
                p, _, w = self.sample(a, h, lift, profile or None)
                ring.append((p, w, (i/40,h)))
            rings.append(ring)
        self.layer.shell(rings, mat, cap=cap)

    def binding(self, path, width, offset):
        # Turn the gilded edge back into the surface, leaving a curved bevel.
        rows = [(lambda a, t=t: path(a)+width*t, offset+v)
                for t,v in ((-.52,-1),(-.5,1),(-.36,2),(.36,2),(.5,1),(.52,-1))]
        self.skin(rows, self.gold)

    def stone(self, center, width, height, offset):
        # Successive diamond bezels step up from the cuff into a faceted gem.
        center, normal, w = self.sample(0., center, offset)
        rim = (Vector((width,0,0)), Vector((0,0,height)),
               Vector((-width,0,0)), Vector((0,0,-height)))
        for shape, mat in (([(1.,-.005), (1.,.001), (.87,.005), (.70,.005)], self.gold),
                           ([(.72,.004), (.56,.009), (.17,.014)], self.gem),
                           ([(.17,.014), (.015,.015)], self.glint)):
            rings = [[(center+p*r+normal*z, w, (0.,0.)) for p in rim] for r,z in shape]
            self.layer.shell(rings, mat, cap=mat == self.glint)

    def make(self, sole):
        # Outsole, a contrasting welt and a narrow burnished top edge.
        m = .001/self.height
        self.skin([(m,0,52,125,-68), (5*m,0,56,131,-68), (12*m,0,56,131,-68),
                   (20*m,0,55,130,-68), (25*m,0,54,129,-68)], sole, cap=True)
        self.skin([(14*m,0,56,131,-68), (17*m,0,57,132,-68),
                   (23*m,0,57,132,-68), (26*m,0,54,130,-68)], self.gold)
        def crown(a):
            return .985 - .095*max(cos(a),0.)**4 + .01*abs(sin(a))
        def upper(a):
            return crown(a)-(.118 if not self.fire else .097)
        def lower(a):
            return .305 + .26*abs(sin(a*.5))**1.3
        body = [(z/self.height,0) for z in self.profile[0] if z < .856*self.height]
        self.skin(body+[(crown,0), (crown,-4)], self.leather, cap=True)
        # A swept cut across the calf, bounded by two inlaid gold seams.
        arcs = [(lambda a, t=i/10: lower(a)*(1-t)+upper(a)*t, 2.) for i in range(11)]
        self.skin(arcs, self.plate)
        self.binding(crown, .033, 1.5)
        self.binding(upper, .022, 2.)
        self.binding(lower, .016, 2.)
        self.stroke([(0.,.305),(0.,.43),(0.,.62),(0.,.79),(0.,.941)],
                    self.gold, 9., .32, rise=.0039)
        self.stone(.897,.021,.046,5.)
        self.stone(.34,.015,.030,5.)
        for sign in (-1,1):
            def scroll(path, width, metal=None, rise=.0038):
                self.stroke([(sign*a,t) for a,t in path],
                            metal or self.gold, width, .79, rise)
            scroll([(0.,.775),(.12,.79),(.33,.84),(.48,.855),(.75,.866)], 6.6)
            scroll([(0.,.39),(.21,.418),(.52,.48),(.86,.51),(1.37,.526),(1.89,.54)], 6.9)
            scroll([(0.,.40),(.34,.41),(.65,.456),(1.06,.47)], 3.2)
            scroll([(0.,.297),(.37,.344),(.64,.36),(.91,.32),(.98,.215)], 5.8)
            if self.fire:
                scroll([(.02,.58),(.21,.654),(.58,.679),(.79,.743),(.74,.789)], 9.)
                scroll([(.20,.65),(.41,.673),(.49,.708),(.45,.733),(.59,.76)], 5.)
                scroll([(.08,.60),(.43,.646),(.69,.646),(.98,.71)], 5.6)
            else:
                scroll([(.03,.712),(.18,.765),(.52,.781),(.99,.816)], 5.6)
                scroll([(.1,.356),(.32,.45),(.43,.524),(.34,.584),(.15,.617)], 5.)
                scroll([(.18,.553),(.53,.591),(.67,.636),(.60,.666),(.47,.663),(.51,.641)], 4.5)
            # A fine outline traces the point of the toe.
            scroll([(0.,.129),(.21,.111),(.45,.083),(.73,.064)], 4.8, rise=.0017)
        # A spine along the back and a heel counter visible on the turntable.
        self.stroke([(pi,.18),(pi,.30),(pi,.50),(pi,.7),(pi,.972)],
                    self.edge, 7., .22, rise=.0028)
        self.binding(lambda a: .068+.164*max(-cos(a),0.)**2, .009, .6)


def boots(tailor, side):
    _Greave(tailor, side).make(tailor.leather)


def _welt(bm, src, line, width, slot, taper=False):
    """Lay a stitched seam on the folded surface, interpolating local weights."""
    last = None
    for i, (p,n,face) in enumerate(line):
        along = line[min(i+1,len(line)-1)][0]-line[max(0,i-1)][0]
        span = n.cross(along).normalized()
        radius = width*(max(.04,sin(pi*i/(len(line)-1)))**.65 if taper else 1.)
        row = []
        for u,v in ((-1.,0.),(0.,-.55),(1.,0.),(.5,.73),(-.5,.73)):
            point = bm.verts.new(p)
            point.copy_from_face_interp(src[face])
            point.co += radius*u*span + n*(v+.52)*min(.001,radius)
            row.append(point)
        if last:
            for j in range(len(row)):
                f = bm.faces.new([last[j-1], last[j], row[j], row[j-1]])
                f.smooth = True
                f.material_index = slot
        last = row


def trousers(tailor, bm, mesh, tone, hip, ankle):
    """Add local knee loops and a shaped outer seam to the skinned trousers."""
    strength = tailor.design["attire"]["folds"]
    fire = tailor.design["attire"]["motif"] == "flame"
    length = hip-ankle
    mid = tailor.hip.x
    outer = [tailor.rig.data.bones["Thigh"+side].head_local.x for side in (".R",".L")]
    # Local subdivisions support larger folds under compression at the knee.
    band = [e for e in bm.edges if all(.397 < (v.co.z-ankle)/length < .64 for v in e.verts)]
    if band:
        bmesh.ops.subdivide_edges(bm, edges=band, cuts=1, use_grid_fill=True)
    bm.normal_update()
    for v in bm.verts:
        x,y,z = v.co
        t = (z-ankle)/length
        right = x > mid
        axis = outer[int(right)]
        side = 1. if right else -1.
        u = (x-axis)*side/.064
        # Pull one diagonal fold up toward the outer seam. Shorter opposing
        # folds bunch against the top of the greave and behind the kneecap.
        knee = t-.51
        crease = (.0031*sin(127*knee+4.95*u+19*y+.42*side)*exp(-((knee-.032*u)/.086)**2)
                  + .0024*sin(162*knee-4.8*u+.7*side)*exp(-((knee+.057)/.059)**2)
                  + .0018*cos(83*knee+4.1*u)*exp(-((knee-.119)/.153)**2))
        slack = .0069 + .0037*exp(-(knee/.12)**2)
        v.co += v.normal*float(slack+strength*crease)
        if t < .421:
            v.co = v.co.lerp(Vector((axis,.013,z)), min(.29,(.421-t)*3.8))
    bm.normal_update()
    bm.faces.index_update()
    source = list(bm.faces)
    tree = BVHTree.FromBMesh(bm)
    mesh.materials.append(_paint("Seam piping", tuple(tone*.46), .05, .53))
    mesh.materials.append(_paint("Topstitch", tuple(tone*1.24+.022), .09, .44))
    if not fire:
        mesh.materials.append(_paint("Thigh scroll", (.68,.414,.138), .46,.37))
    for sign,cx in zip((-1,1),outer):
        def draw(knots, width, slot, steps=4):
            points = []
            for a,t in _rounded(knots,steps):
                direction = Vector((sign*sin(a),-cos(a),0.))
                start = Vector((cx, -.004, ankle+t*length)) + direction*.146
                p, normal, index, dist = tree.ray_cast(start, -direction, .137)
                if p is None:
                    return
                points.append((p,normal,index))
            _welt(bm, source, points, width, slot, taper=slot==3)
        for ofs, width, slot in ((0.,.0022,1),(-.078,.00085,2)):
            draw([(1.41+ofs,.354),(1.33+ofs,.47),(1.25+ofs,.57),
                  (1.19+ofs,.72),(1.23+ofs,.87),(1.39+ofs,.975)], width, slot, 15)
        if not fire:
            draw([(.79,.61),(.98,.69),(.88,.731),(.57,.753),(.55,.788),(.84,.808),
                  (1.02,.795),(1.,.772),(.82,.766),(.76,.78)],.0048,3)
            draw([(.95,.694),(1.06,.74),(.88,.816),(.72,.89)],.0033,3)
