"""A fitted silk sash with shaped rails, linked chains and a cloisonné clasp."""
from math import atan2, cos, pi, sin, tau

import numpy as np
from mathutils import Vector

from human_body import _weight
from human_brocade import _silk
from human_hands import _paint
from human_surface import cloth, crystal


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
        self.silk = _silk("Sash damask", np.array(base) + .038*gem, tailor.surface)
        self.fold = cloth(_paint("Folded sash", np.array(base)*1.7 + .046*tint, roughness=.40),
                          tailor.surface)
        self.edge = _paint("Burnished rim", (1., .723, .362), .78, .23)
        self.bronze = _paint("Clasp recess", (.32, .116, .029), .73, .31)
        self.gold = tailor.gold
        self.stone = _paint("Clasp crystal", .81*tint, .23, .15)
        light = (.98, .105, .045) if self.flame else (.40, .92, 1.)
        self.light = _paint("Crystal crown", .32*tint+.68*np.array(light), .25, .19)
        self.dark = _paint("Crystal pavilion", .28*tint, .36, .19)
        # Glassy petals, tinted by the gem from the root to the tip.
        root, tip = ((.50*tint+.004, .15*tint) if self.flame else
                     ([.24+.56*c**.5 for c in tint], .03+.56*tint))
        self.petals = crystal(_paint("Clasp petal", tuple(tint), .12, .18), root, tip)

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

    def petal(self, start, end, width, lift, fill, bend=0., rim=True):
        """Seat a folded, pointed insert inside a slightly wider gold bezel."""
        x, z = start
        w, h = end[0]-x, end[1]-z
        a = atan2(w, h)
        count = 15
        for bezel in ((True, False) if rim else (False,)):
            rings = []
            for i in range(count):
                t = i/(count-1) if bezel else .03+.93*i/(count-1)
                arc = sin(pi*t)
                r = width*max(.012, 1.93*(t+.012)**.62*(1-t)**.70)*(1. if bezel else .79)
                center = lift+3.1*arc+(0 if bezel else 1.5)
                row = []
                for across, proud in ((0,1),(.73,.49),(1,0),(.81,-.44),
                                      (0,-.55),(-.81,-.44),(-1,0),(-.73,.49)):
                    u = bend*arc + across*r
                    depth = center+proud*r*(.20 if bezel else .30)
                    p, skin, _ = self.front(x+t*w+cos(a)*u, z+t*h-sin(a)*u, depth)
                    row.append((p, skin, (.5+.5*across, t)))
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

    def clasp(self):
        """An upright lotus over gilt sepals, with a pointed drop below."""
        root = -30
        for side in (-1, 1):
            # Sepals spread along the sash. A second pair curls underneath.
            self.petal((30*side,-2), (104*side,12), 9, 7., self.bronze, -5*side)
            self.petal((26*side,-8), (92*side,31), 10, 8.5, self.edge, -7*side)
            self.petal((14*side,-26), (72*side,-30), 8, 9., self.edge, 7*side)
            for lift, angle, length, width in ((11., 74, 84, 14), (13., 49, 88, 17),
                                               (15.5, 25, 90, 17)):
                u, v = sin(angle*pi/180)*side, cos(angle*pi/180)
                self.petal((4*side, root), (4*side+length*u, root+length*v), width, lift,
                           self.petals, 3*side)
        self.petal((0,root), (0,root+94), 18, 18., self.petals)
        for side in (-1, 1):
            # Shorter petals open in front of the stone's setting.
            for lift, angle, length, width in ((19., 62, 55, 13), (21., 34, 56, 13)):
                u, v = sin(angle*pi/180)*side, cos(angle*pi/180)
                self.petal((2*side, root-3), (2*side+length*u, root-3+length*v), width, lift,
                           self.petals, 2*side)
        self.jewel(0, 0, 12, 25, 25.)
        self.petal((0,-24), (0,-82), 13, 12., self.edge)
        self.jewel(0, -45, 5.5, 12, 18., drop=True)


def dress(tailor):
    sash = _Sash(tailor)
    sash.wrap()
    sash.clasp()
