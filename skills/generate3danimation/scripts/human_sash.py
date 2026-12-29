"""A fitted silk sash with shaped rails, linked chains and a cloisonné clasp."""
from math import atan2, cos, pi, sin, tau

import numpy as np
from mathutils import Vector

from human_body import _weight
from human_brocade import _silk
from human_cloth import _cord
from human_hands import _paint


class _Sash:
    def __init__(self, tailor):
        self.layer = tailor.belt
        self.tailor = tailor
        self.flame = tailor.design["attire"]["motif"] == "flame"
        self.folds = tailor.design["attire"]["folds"]
        waist = tailor.figure["waist"]
        # Seat the lower lip just over the split panels. The wrap follows
        # the same changing torso section and spine weights as the bodice.
        self.profile = np.array([
            (.21, 166, 119), (.26, 151, 110), (.285, 144, 104),
            (.316, 133*waist, 97), (.355, 126*waist, 92),
            (.407, 129*waist, 94), (.443, 136*waist, 99), (.50, 148, 106)
        ])
        gem = np.array(tailor.design["gem"])
        tint = gem / max(.055, gem.max())
        base = (.016, .010, .013) if self.flame else (.011, .029, .104)
        self.silk = _silk("Sash damask", np.array(base) + .038*gem)
        self.fold = _paint("Folded sash", np.array(base)*1.7 + .046*tint, .12, .40)
        self.edge = _paint("Burnished rim", (1., .723, .362), .78, .23)
        self.bronze = _paint("Clasp recess", (.32, .116, .029), .73, .31)
        self.gold = tailor.gold
        self.stone = _paint("Clasp crystal", .81*tint, .23, .15)
        light = (.98, .105, .045) if self.flame else (.40, .92, 1.)
        self.light = _paint("Crystal crown", .32*tint+.68*np.array(light), .25, .19)
        self.dark = _paint("Crystal pavilion", .28*tint, .36, .19)

    def sample(self, angle, height, rise=0.):
        """Measure height on the torso and relief in millimetres."""
        t = self.tailor
        w, d = (np.interp(height, self.profile[:, 0], col) for col in self.profile.T[1:])
        w *= 1 + .055*t.figure["frame"]
        p = Vector((t.hip.x + .001*(w+rise)*t.scale*sin(angle),
                    -.001*(3.5+(d+rise)*cos(angle))*t.depth,
                    t.hip.z + height*t.height))
        return p, _weight("Pelvis", "Chest", (height-.09)/.43), (abs(angle)*2, height*8)

    def band(self, center, section, mat):
        rings = []
        for dz, raised in section:
            ring = []
            for j in range(80):
                a = tau*(j/80-.5)
                height, lift = center(a)
                ring.append(self.sample(a, height+dz, lift+raised))
            rings.append(ring)
        self.layer.shell(rings, mat, cap=False)

    def wrap(self):
        def bottom(a):
            return .277+.016*cos(2*a)-.008*cos(5*a), 0.

        def top(a):
            peak = max(0., 1-abs(a)/.56)
            return .438+.041*peak-.032*cos(a)**4, 0.

        # Vary the tension between the buckle and the back seam.
        rings = []
        for i in range(13):
            row = []
            u = i/12
            for j in range(80):
                a = tau*(j/80-.5)
                height = (1-u)*bottom(a)[0]+u*top(a)[0]
                tension = sin(5*pi*u+1.55*sin(3*a))*sin(pi*u)
                row.append(self.sample(a, height, self.folds*1.31*tension))
            rings.append(row)
        self.layer.shell(rings, self.silk)
        for edge in (bottom, top):
            self.band(edge, [(-.010,-2.),(-.010,2.),(-.008,4.),(-.004,4.5),
                             (.005,4.5),(.008,4.),(.010,2.),(.010,-2.)], self.gold)
            self.band(edge, [(-.006,4.),(-.005,5.),(-.004,4.)], self.edge)

        # Two overlapping diagonals leave a narrow, dark line at the fold.
        for sign in (-1, 1):
            def diagonal(a):
                return .351+sign*.039*sin(2*a), 4.6+sign*1.85

            self.band(diagonal, [(-.018,-2.8),(-.018,0),(-.015,1.1),(-.006,1.5),
                                 (.004,.74),(.013,1.4),(.017,.7),(.017,-1.8)], self.fold)
            self.band(diagonal, [(.011,1.),(.013,2.3),(.016,1.)], self.edge)

    def front(self, x, z, raised):
        # Local coordinates follow the curved face of the cincher. Reference
        # dimensions are relative to its circumference and vertical span.
        return self.sample(x/127., .354+z/600., raised)

    def petal(self, start, end, width, lift, fill, bend=0.):
        """Seat a folded coloured insert inside a slightly wider gold bezel."""
        x, z = start
        w, h = end[0]-x, end[1]-z
        a = atan2(w, h)
        for bezel in (True, False):
            rings = []
            for i in range(11):
                t = .1*i if bezel else .09*i+.05
                arc = sin(pi*t)
                r = width*(.018+.982*arc**.81)*(1. if bezel else .805)
                center = lift+3.1*arc+(0 if bezel else 1.7)
                row = []
                for across, proud in ((0,1),(.73,.49),(1,0),(.81,-.44),
                                      (0,-.55),(-.81,-.44),(-1,0),(-.73,.49)):
                    u = bend*arc + across*r
                    depth = center+proud*r*(.29 if bezel else .40)
                    row.append(self.front(x+t*w+cos(a)*u, z+t*h-sin(a)*u, depth))
                rings.append(row)
            self.layer.shell(rings, self.gold if bezel else fill)

    def jewel(self, x, z, width, height, depth, drop=False):
        """A prismatic stone with flat triangular facets on a polished collet."""
        self.petal((x, z-height*1.19), (x, z+height*1.19), width*1.29,
                   depth-2.6, self.bronze)
        rings = []
        for y, size in ((-1,.036),(-.56,.80),(-.22,1.),(.24,.79),(1,.025)):
            if not drop and y < 0:
                y = -y*y
            row = []
            for k in range(8):
                u = tau*k/8
                row.append(self.front(x+width*size*sin(u), z+height*y,
                                      depth+width*(.54+.58*size*cos(u))))
            rings.append(row)
        # Layer.finish keeps triangles flat while smoothing cloth quads.
        first = len(self.layer.faces)
        self.layer.shell(rings, self.stone)
        for mat in (self.light, self.dark):
            if mat not in self.layer.palette:
                self.layer.palette.append(mat)
        for i in range(first, first+32):
            a, b, c, d = self.layer.faces[i]
            self.layer.faces[i] = (a, b, c)
            self.layer.faces.append((a, c, d))
            row, col = divmod(i-first, 8)
            if (row, col) in ((3,0),(2,1),(1,7),(2,6)):
                accent = self.light
            elif (row, col) in ((0,0),(0,1),(1,1),(2,7)):
                accent = self.dark
            else:
                accent = self.stone
            self.layer.slots.append(self.layer.palette.index(accent))

    def chain(self, side):
        # Alternating oval links follow the natural sag between two pins.
        def locate(t):
            a = side*(.48+.94*t)
            height = .357+.036*t-.058*sin(pi*t)
            return self.sample(a, height, 10.5+2.5*sin(pi*t))

        for j in range(19):
            t = j/18
            center, weights, uv = locate(t)
            tangent = (locate(t+.01)[0]-locate(t-.01)[0]).normalized()
            up = Vector((0,0,1))
            sideward = tangent.cross(up).normalized()
            across = sideward.cross(tangent).normalized()
            v = (across + sideward*(.62 if j%2 else -.62)).normalized()
            n = tangent.cross(v)
            rings = []
            for i in range(11):
                a = i*tau/10
                radial = tangent*cos(a) + v*sin(a)
                p = center+.0048*cos(a)*tangent+.0027*sin(a)*v
                rings.append([(p+.00083*(radial*cos(k*tau/5)-n*sin(k*tau/5)), weights, uv)
                              for k in range(5)])
            self.layer.shell(rings, self.edge, cap=False)
        self.jewel(1.42*127*side, 23, 5.6, 11, 11.)

    def clasp(self):
        # Two knotted cords loop back under the outstretched wings.
        for side in (-1,1):
            for sign in (-1,1):
                thread = []
                for j in range(41):
                    a = tau*j/40
                    p = self.front(side*(73+32*cos(a)), 4+sign*12*sin(2*a),
                                   11+sign*2*cos(2*a)+sin(a))
                    thread.append(p)
                _cord(self.layer, thread, .00162, self.gold if sign>0 else self.edge)
            self.chain(side)
        # The two fan silhouettes share an inset, a central spine and a drop.
        self.petal((0,-30), (0,54), 21, 10., self.dark)
        for s in (-1,1):
            if self.flame:
                self.petal((26*s,-4), (91*s,18), 10, 12., self.edge, -4*s)
                self.petal((14*s,-11), (67*s,38), 12, 14., self.bronze, 8*s)
                self.petal((6*s,-18), (49*s,29), 14, 16., self.stone, -4*s)
                self.petal((7*s,-13), (73*s,9), 10, 17., self.stone, 6*s)
                self.petal((6*s,-16), (66*s,-16), 6, 16., self.edge, 5*s)
            else:
                self.petal((13*s,-10), (85*s,27), 10, 11., self.edge, -6*s)
                self.petal((6*s,-19), (54*s,35), 16, 14., self.stone, 5*s)
                self.petal((7*s,-19), (86*s,7), 13, 16., self.light, 6*s)
                self.petal((5*s,-19), (71*s,-15), 9, 18., self.light, 4*s)
        self.petal((0,-20), (0,43), 17, 18., self.stone if self.flame else self.light)
        self.jewel(0, 0, 13, 23, 24.)
        self.petal((0,-56), (0,-15), 13, 13., self.edge)
        self.jewel(0, -35, 6.6, 14, 19., drop=True)


def dress(tailor):
    sash = _Sash(tailor)
    sash.wrap()
    sash.clasp()
