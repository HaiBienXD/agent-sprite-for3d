"""Filled needlework and chased ornament shared by every garment.

A motif is drawn in metres on the cloth, around an anchor given in the
garment's own pattern coordinates. Shapes are filled and follow the folds
and bone weights below them, so they read as sewn silk instead of cord.
"""
from math import cos, pi, sin, sqrt, tau

import numpy as np
from mathutils import Vector

from human_body import _rounded
from human_surface import stitch


def brush(count, root=.35, peak=.3, tip=1.15):
    """Relative width along a stroke that swells early and ends in a point."""
    widths = []
    for i in range(count):
        t = i/(count-1)
        if t < peak:
            widths.append(root+(1-root)*sin(.5*pi*t/peak))
        else:
            widths.append(max(.03, cos(.5*pi*(t-peak)/(1-peak))**tip))
    return widths


class Needlework:
    """Add filled shapes to a fabric with sample(x, t) -> point, normal, weights."""

    def measure(self, x, t, step=.006):
        """Metres travelled on the cloth per unit of each pattern coordinate."""
        a, b = self.sample(x-step, t)[0], self.sample(x+step, t)[0]
        c, d = self.sample(x, t-step)[0], self.sample(x, t+step)[0]
        # Panels clamp at their cut edge, where only half of the step remains.
        mid = self.sample(x, t)[0]
        across = max((b-mid, mid-a), key=lambda v: v.length)/step
        along = max((d-mid, mid-c), key=lambda v: v.length)/step
        return across, along

    def place(self, x, t, size, sign=1, turn=0., up=1):
        """Map motif units to pattern coordinates, keeping the drawn proportions."""
        across, along = self.measure(x, t)
        w, h = size/max(1e-4, across.length), up*size/max(1e-4, along.length)
        c, s = cos(turn), sin(turn)
        return lambda u, v: (x+sign*w*(u*c-v*s), t+h*(u*s+v*c))

    def level(self, x, t, size, sign=1):
        """Like place, but upright in the world where the cut runs aslant."""
        wide = .12
        root = self.sample(x, t)[0]
        u, v = self.measure(x, t, wide)
        # The plane of the whole leaf. Single pleats must not tilt the motif.
        normal = u.cross(v).normalized()
        flat = normal.cross(Vector((0, 0, 1))).normalized()
        if flat.dot(u) < 0:
            flat.negate()
        rise = flat.cross(normal)
        if rise.z < 0:
            rise.negate()

        def at(a, b):
            # A curved hem bends the pattern grid, so walk to the real spot.
            px, pt = x, t
            for _ in range(16):
                gap = self.sample(px, pt)[0]-root
                p, q = sign*a*size-gap.dot(flat), b*size-gap.dot(rise)
                u, v = self.measure(px, pt, wide)
                uf, ur, vf, vr = u.dot(flat), u.dot(rise), v.dot(flat), v.dot(rise)
                det = uf*vr-vf*ur
                px = min(.97, max(.03, px+.6*(p*vr-q*vf)/det))
                pt = min(.98, max(.02, pt+.6*(q*uf-p*ur)/det))
            return px, pt
        return at

    def tongue(self, path, widths, mat, rise=.0012, loft=.0005, sides=4):
        """Fill a brush stroke. Widths are half widths in metres at each knot."""
        spine = [self.sample(x, t) for x, t in path]
        spans = [2*k/sides-1 for k in range(sides+1)]
        rings, last = [], len(path)-1
        for i, ((x, t), w) in enumerate(zip(path, widths)):
            normal = spine[i][1]
            tangent = spine[min(i+1, last)][0]-spine[max(i-1, 0)][0]
            across = normal.cross(tangent)
            if across.length < 1e-9:
                continue
            across.normalize()
            # Step sideways in pattern space, so a broad stroke wraps the body.
            u, v = self.measure(x, t)
            uu, vv, uv = u.dot(u), v.dot(v), u.dot(v)
            det = max(1e-12, uu*vv-uv*uv)
            p, q = u.dot(across), v.dot(across)
            du, dv = (p*vv-q*uv)/det*w, (q*uu-p*uv)/det*w
            top = []
            for s in spans:
                point, n, weights = self.sample(x+du*s, t+dv*s)
                top.append((point, n, weights, rise+loft*min(1., w/.0025)*(1-s*s)))
            rings.append(self._sew(top))
        if len(rings) > 2:
            self._lay(stitch(rings, self._across(sides)), mat)

    @staticmethod
    def _across(sides):
        return [1.]+[1-k/sides for k in range(sides+1)]+[0.]

    @staticmethod
    def _sew(top):
        # Turn both edges down into the cloth.
        first, last = [(p-n*.0006, w, None) for p, n, w, _ in (top[0], top[-1])]
        return [last]+[(p+n*h, w, None) for p, n, w, h in reversed(top)]+[first]

    def _lay(self, rows, mat):
        # Leave the hidden back open. A flat back would cut through a pleat.
        self.layer.shell([row+[None] for row in rows], mat, cap=False)

    def fill(self, columns, mat, rise=.001, loft=.0004, sides=6, repeat=None):
        """Fill between two outlines, given as matching (lower, upper) points."""
        tops = []
        for (x0, t0), (x1, t1) in columns:
            top = []
            for k in range(sides+1):
                f = k/sides
                p, n, w = self.sample(x0+(x1-x0)*f, t0+(t1-t0)*f)
                top.append((p, n, w, rise+loft*(1-(2*f-1)**2)))
            tops.append(top)
        a, b = tops[len(tops)//2-1], tops[len(tops)//2+1]
        mid = tops[len(tops)//2]
        side = mid[sides//2][1].cross(b[sides//2][0]-a[sides//2][0])
        if side.dot(mid[-1][0]-mid[0][0]) < 0:
            tops = [top[::-1] for top in tops]
        rows = stitch([self._sew(top) for top in tops], self._across(sides))
        if repeat:
            # Woven cloth keeps the scale of its repeat in both directions.
            rows = [[(p, w, (u*(row[1][0]-row[-2][0]).length/repeat, v*.0076/repeat))
                     for p, w, (u, v) in row] for row in rows]
        self._lay(rows, mat)

    def border(self, width, mat, rise=.0011, bottom=True, sides=(True, True)):
        """A flat woven band inside the hem and the split edges of a panel."""
        u0, v0 = self.measure(.03, .04)
        u1, _ = self.measure(.97, .04)
        a, b = width/u0.length, 1-width/u1.length
        h = width/v0.length
        if bottom:
            self.fill([((x, .002), (min(b, max(a, x)), h)) for x in np.linspace(.002, .998, 37)],
                      mat, rise, .0002, 2)
        for wanted, edge in zip(sides, (0, 1)):
            if not wanted:
                continue
            rows = []
            for t in np.linspace(.002, .998, 33):
                across = self.measure(.03 if not edge else .97, t)[0].length
                inner = width/across
                rows.append(((.002 if not edge else .998, t),
                             (inner if not edge else 1-inner, max(h, t))))
            self.fill(rows, mat, rise+.00005, .0002, 2)


# Knots run from the root to the tip in units of the motif's height. The
# leading number is the half width at the fullest point.
SWEEP = (
    (.070, [(-.02,-.02),(.07,.13),(.24,.27),(.47,.36),(.65,.47),(.64,.60),
            (.49,.69),(.41,.79),(.48,.90),(.62,1.)]),
    (.046, [(.03,.05),(.18,.17),(.40,.24),(.60,.29),(.76,.41)]),
    (.044, [(.42,.33),(.63,.38),(.83,.48),(.86,.61),(.78,.71)]),
    (.034, [(.62,.42),(.79,.55),(.75,.68),(.62,.76),(.63,.85),(.72,.92)]),
    (.040, [(.02,.06),(.03,.19),(.15,.31),(.17,.43),(.11,.53)]),
    (.034, [(.20,.23),(.27,.36),(.41,.45),(.41,.55),(.32,.63)]),
    (.028, [(.56,.63),(.36,.68),(.26,.78),(.31,.88),(.27,.96)]),
    (.020, [(.05,.03),(.20,.10),(.37,.14),(.50,.13)]),
    (.018, [(.10,.27),(.06,.37),(-.03,.43),(-.05,.51)]),
    (.017, [(.52,.70),(.55,.78),(.65,.81),(.73,.79)]))

RISING = (
    (.056, [(.02,-.02),(.12,.11),(.09,.25),(-.05,.38),(-.06,.52),(.08,.65),
            (.13,.78),(.05,.89),(.10,1.02)]),
    (.034, [(.05,.02),(.21,.12),(.24,.25),(.13,.37),(.11,.49),(.22,.60),(.24,.70)]),
    (.032, [(-.02,.0),(-.12,.10),(-.08,.22),(-.19,.33),(-.21,.45),(-.14,.54)]),
    (.027, [(-.05,.33),(-.18,.44),(-.17,.57),(-.07,.67),(-.09,.79)]),
    (.026, [(.05,.60),(.20,.70),(.23,.81),(.17,.90),(.22,.99)]),
    (.018, [(.15,.09),(.29,.17),(.33,.28),(.30,.37)]),
    (.016, [(.03,.72),(-.03,.81),(-.01,.89),(-.06,.97)]),
    (.014, [(-.11,.10),(-.21,.17),(-.22,.26),(-.28,.32)]))


def flame(cloth, at, size, gold, light, shade, shape=RISING, rise=.0013):
    """Overlapping tongues with a dark couched outline and a bright core."""
    strokes = [(w*size, [at(u, v) for u, v in _rounded(knots, 5)]) for w, knots in shape]
    for i, (w, path) in enumerate(strokes):
        cloth.tongue(path, [w*b+.0011+.0012*b for b in brush(len(path))], shade, rise-.0004, .0001, 2)
    for i, (w, path) in reversed(list(enumerate(strokes))):
        # Later licks sit slightly lower, tucked in behind the main body.
        cloth.tongue(path, [w*b for b in brush(len(path))], gold,
                     rise+.0004-.00004*i, .0006)
        if i < 5:
            core = path[2:-5]
            cloth.tongue(core, [.22*w*b for b in brush(len(core), .1, .45)], light,
                         rise+.00105-.00004*i, .0003, 2)


# Circles whose union forms the scalloped edge, in units of the cloud width.
PUFFS = ((-.40,-.055,.105),(-.235,.045,.150),(.0,.120,.205),(.245,.035,.165),(.405,-.065,.100))


def _scallops(count=57):
    """Matching bottom and top edges of the merged puffs."""
    left = PUFFS[0][0]-PUFFS[0][2]
    right = PUFFS[-1][0]+PUFFS[-1][2]
    columns = []
    for i in range(count):
        x = (left+right)/2-(right-left)/2*cos(pi*i/(count-1))
        arcs = [(cy, sqrt(max(0., r*r-(x-cx)**2))) for cx, cy, r in PUFFS if abs(x-cx) <= r+1e-9]
        top = max(cy+s for cy, s in arcs)
        low = min(cy-s for cy, s in arcs)
        floor = -.135-.026*abs(sin(3*pi*(x-left)/(right-left)))
        columns.append(((x, min(top, max(low, floor))), (x, top)))
    return columns


def _whorl(cx, cy, r, start, turns, hand=1):
    path = []
    for i in range(int(18*turns)+1):
        f = i/int(18*turns)
        a = start+hand*tau*turns*f
        s = r*(1-.84*f)
        path.append((cx+s*cos(a), cy+s*sin(a)))
    return path


def cloud(cloth, at, size, gold, satin, tail=True):
    """A padded ruyi cloud with a gold outline, two curls and a wind tail."""
    columns = [(at(*low), at(*top)) for low, top in _scallops()]
    if tail:
        for w, knots in ((.026, [(.36,-.10),(.52,-.135),(.70,-.09),(.84,-.10),(1.0,-.04)]),
                         (.020, [(-.38,-.11),(-.53,-.13),(-.66,-.08),(-.80,-.11)])):
            path = [at(u, v) for u, v in _rounded(knots, 5)]
            cloth.tongue(path, [w*size*b for b in brush(len(path), .5, .2)], gold, .0011, .0003, 2)
    cloth.fill(columns, satin, .0010, .0007)
    line = max(.0010, .0105*size)
    for path in ([c[1] for c in columns], [c[0] for c in columns]):
        cloth.tongue(path, [line]*len(path), gold, .0015, .0005, 2)
    for (cx, cy, r), hand, turns in ((PUFFS[2], 1, 1.35), (PUFFS[3], -1, 1.15), (PUFFS[1], 1, .95)):
        path = [at(u, v) for u, v in _whorl(cx, cy-.03, .70*r, -.62*pi, turns, hand)]
        cloth.tongue(path, [.85*line*b for b in brush(len(path), .7, .3, .5)], gold, .0017, .0005, 2)


SCROLL = (
    (.060, [(0.,0.),(.12,.19),(.31,.38),(.40,.60),(.30,.79),(.14,.79),(.09,.66),(.18,.60)]),
    (.044, [(.10,.17),(.32,.24),(.50,.38),(.55,.58)]),
    (.032, [(.33,.44),(.47,.62),(.45,.80),(.37,.93)]),
    (.028, [(.03,.08),(.04,.24),(.14,.37),(.13,.49)]))


def scroll(plate, at, size, metal, rise=.0019):
    """An acanthus curl with side leaves, raised on lacquer or leather."""
    for i, (w, knots) in reversed(list(enumerate(SCROLL))):
        path = [at(u, v) for u, v in _rounded(knots, 5)]
        plate.tongue(path, [w*size*b for b in brush(len(path), .4, .35, .75)], metal,
                     rise-.0001*i, .0014)
