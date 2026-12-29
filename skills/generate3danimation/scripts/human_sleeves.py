"""Fitted silk sleeves and chased vambraces in the measured arm frame."""
from bisect import bisect_right
from math import cos, exp, floor, pi, sin, tau

from mathutils import Vector

from human_body import _chain, _rounded
from human_brocade import _color, _silk, _threads
from human_hands import _paint
from human_motifs import Needlework, RISING, cloud, flame, scroll
from human_surface import floss, stitch


def _palette(tailor, flame):
    if not hasattr(tailor, "_sleeve_paints"):
        arm = tailor.rig.data.bones["Forearm.L"]
        at = arm.head_local.lerp(arm.tail_local, .68)
        cloth = _color(tailor, "arm.L", arm.head_local.z+.028, tailor.design["gem"])
        leather = _color(tailor, "arm.L", at.z, cloth)
        shade = (.028, .016, .024) if flame else (.018, .057, .203)
        enamel = tuple(.8*s + .2*min(c, .38) for s, c in zip(shade, leather))
        tailor._sleeve_paints = (
            _silk("Gathered silk", cloth*.91, tailor.surface),
            _paint("Vambrace lacquer", enamel, .31, .34),
            _paint("Raised gilt", (1., .714, .309), .73, .26),
            _paint("Chased recess", (.109, .049, .026), .56, .39),
            floss(_paint("Sleeve floss", (.98, .485, .075), .9), sewn=True, metal=.85),
        )
        tailor._sleeve_paints += _threads()
    return tailor._sleeve_paints


class _Cut(Needlework):
    """Coordinates run from the front around the outside, then to the wrist."""
    sewn = False

    def __init__(self, arm, layer, material, rows, sectors, shape):
        self.layer = layer
        self.rows = rows
        self.sectors = sectors
        self.grid = []
        self.sign = arm.sign
        for length in rows:
            strip = []
            for i in range(sectors):
                angle = tau*i/sectors
                t, width, depth, offset = shape(angle, length)
                point = (arm.root + arm.reach*t
                         + arm.outer*(.001*arm.build*width*sin(angle))
                         + Vector((0, .001*(offset-arm.depth*depth*cos(angle)), 0)))
                weights = _chain(arm.bones, (-.09, arm.elbow, 1.), (.1, .115, .058), t)
                strip.append((point, weights, (abs(1.-angle/pi)*2.25, t*6.8)))
            self.grid.append(strip)
        self.wrap(self.grid, material)

    def wrap(self, rings, material):
        self.layer.shell([row[::-1] if self.sign > 0 else row for row in rings], material)

    def at(self, angle, length):
        """Bilinear stitch placement with the binding of all four corners."""
        i = min(len(self.rows)-2, max(0, bisect_right(self.rows, length)-1))
        f = (length-self.rows[i])/(self.rows[i+1]-self.rows[i])
        s = self.sectors*angle/tau
        g = s-floor(s)
        j, k = floor(s) % self.sectors, (floor(s)+1) % self.sectors
        a, b = self.grid[i][j], self.grid[i][k]
        c, d = self.grid[i+1][j], self.grid[i+1][k]
        left = a[0].lerp(c[0], f)
        right = b[0].lerp(d[0], f)
        down = (c[0]-a[0]).lerp(d[0]-b[0], g)
        normal = down.cross(right-left).normalized()*self.sign
        weights = {}
        for vertex, weight in ((a, (1-f)*(1-g)), (b, (1-f)*g),
                               (c, f*(1-g)), (d, f*g)):
            for bone, amount in vertex[1]:
                weights[bone] = weights.get(bone, 0.)+amount*weight
        return left.lerp(right, g), normal, list(weights.items())

    def sample(self, angle, length):
        return self.at(angle, min(self.rows[-1], max(self.rows[0], length)))

    def stroke(self, knots, mat, width, taper=.7, lift=.0013):
        """Brush strokes, chased in relief on a vambrace or sewn flat into silk."""
        path = [self.at(a, t) for a, t in _rounded(knots, 4)]
        strips = []
        for i, (point, normal, weights) in enumerate(path):
            tangent = path[min(i+1, len(path)-1)][0]-path[max(i-1, 0)][0]
            across = normal.cross(tangent).normalized()
            w = width*.0005*max(.042, sin(pi*i/(len(path)-1)))**taper
            crest = min(w, .0012)
            edge = 0.
            if self.sewn:
                w, crest, edge = .88*w, min(.5*w, .0004), .0008
            strips.append([(point + normal*(lift+crest*y-(edge if y <= 0 else 0)) + across*(w*x),
                            weights, (0, 0))
                           for x, y in ((-1,0), (0,-1), (1,0), (.55,.76), (0,1), (-.55,.76))])
        self.layer.shell(stitch(strips, (0., .5, 1., .78, .5, .22)), mat)

    def rim(self, center, width, height, metal):
        rings = []
        for offset, relief in ((-1,-.34), (-.97,.63), (0,1), (.97,.63), (1,-.34)):
            ring = []
            for j in range(self.sectors):
                p, n, weights = self.at(tau*(j+.5)/self.sectors, center+width*offset)
                ring.append((p+n*(height*relief), weights, (0, 0)))
            rings.append(ring)
        self.wrap(rings, metal)

    def jewel(self, x, t, frame, recess, gem, size=1.):
        # Each tier follows the curved plate. A recessed channel separates
        # the cut facets from the gold bezel.
        contour = ((0,-1), (.74,-.27), (1,0), (.74,.27), (0,1),
                   (-.74,.27), (-1,0), (-.74,-.27))
        for mat, tier, base in ((frame, 1., .002), (recess, .82, .004),
                                (gem, .68, .006)):
            rings = []
            for rise, scale in ((-.003,.97), (0,1.), (.002,.87), (.004,.45)):
                ring = []
                for u, v in contour:
                    p, n, w = self.sample(x+u*.246*size*tier*scale, t+v*.123*size*tier*scale)
                    ring.append((p+n*(base+rise), w, (0, 0)))
                rings.append(ring)
            self.wrap(rings, mat)


class _Arm:
    def __init__(self, tailor, side):
        bones = tailor.rig.data.bones
        self.root = bones["UpperArm"+side].head_local
        self.reach = bones["Hand"+side].head_local-self.root
        self.sign = 1 if side == ".L" else -1
        self.outer = self.reach.cross(Vector((0, 1, 0))).normalized()*self.sign
        self.bones = ["Chest", "UpperArm"+side, "Forearm"+side, "Hand"+side]
        self.elbow = bones["UpperArm"+side].length/self.reach.length
        self.build, self.depth = tailor.build, tailor.depth
        self.folds = tailor.design["attire"]["folds"]

    def sleeve(self, layer, silk):
        # More cross sections at the elbow allow thin compression folds
        # between the longer diagonal tension lines on the outside.
        sections = [(-.109,18,21,1), (-.079,51,57,3), (.012,70,74,3),
                    (.095,64,69,2), (.197,54,59,0), (.31,51,54,-2),
                    (.398,47,50,1), (.447,46,48,2), (.486,46,49,2),
                    (.518,46,48,2), (.542,47,49,1), (.566,48,50,1),
                    (.597,49,53,0), (.638,51,56,-1), (.675,51,56,-1),
                    (.701,48,53,-1), (.729,42,47,0), (.755,38,41,0)]
        profile = {t:(w, d, o) for t, w, d, o in _rounded(sections, 4)}

        def shape(a, t):
            w, d, offset = profile[t]
            bend = t-self.elbow
            pinch = bend + .029*sin(a+.36) + .016*cos(a*2.-.25)
            # Folds converge on the inside of the elbow and fade around the back.
            inside = (.5+.5*cos(a+.35))**1.4
            pleat = 3.1*sin(83*pinch+1.9*sin(a)) + 1.3*sin(151*pinch-2.3*sin(a)+1.4)
            pleat *= exp(-(bend/(.05+.05*inside))**2)*(.16+.84*inside)
            pleat += 1.5*sin(88*t-2.6*cos(a+.6))*exp(-((t-.655)/.05)**2)*(.45+.55*sin(a)**2)
            pleat += (1.75*cos(6*a+4*t) + 1.3*sin(37*t+3*a))*exp(-((t-.25)/.225)**2)
            return t, w+pleat*self.folds, d+pleat*self.folds, offset

        cut = _Cut(self, layer, silk, list(profile), 36, shape)
        cut.sewn = True
        return cut

    def guard(self, layer, lacquer):
        sections = [(0.,58,65), (.04,58,65), (.12,55,62), (.27,51,57),
                    (.47,44,50), (.67,38,45), (.79,33,40), (.91,29,35),
                    (.98,29,35), (1.,28,34)]
        profile = {t:(w, d) for t, w, d in sections}

        def shape(a, h):
            w, d = profile[h]
            # Sweep a point toward the elbow above the inset and a smaller
            # matching point toward the hand at the opposite end.
            tip = max(0., 1.-abs(sin((a-.46)*.5))*1.62)**2
            t = .716 + .292*h - .077*tip*(1.-h)**2 + .021*tip*h**2
            return t, w, d, -1.+h

        return _Cut(self, layer, lacquer, list(profile), 40, shape)


def _thread(silk, fire, gold, light, shade, pearl):
    """Fill the outside of the sleeve, above the vambrace and below the shoulder."""
    silk.stroke([(1.76,.128), (1.73,.232), (1.51,.31), (1.31,.42)],
                gold, 1.85, .27)
    motifs = (((.50,.70,.105,1), (1.25,.455,.150,-1)) if fire else
              ((.62,.62,.088,1), (1.05,.345,.100,-1)))
    for a, t, size, sign in motifs:
        at = silk.place(a, t, size, sign, up=-1)
        if fire:
            flame(silk, at, size, gold, light, shade, RISING)
        else:
            cloud(silk, at, size, gold, pearl)


def dress(tailor, side):
    """Cut the two wearable layers before mounting the shoulder guard."""
    flame = tailor.design["attire"]["motif"] == "flame"
    silk, lacquer, light, recess, *threads = _palette(tailor, flame)
    arm = _Arm(tailor, side)
    cloth = arm.sleeve(tailor.sleeves, silk)
    _thread(cloth, flame, *threads)
    cuff = arm.guard(tailor.cuffs, lacquer)
    for center, width, lift, metal in ((.032,.03,.0036,tailor.gold),
                                       (.092,.006,.0018,light),
                                       (.906,.008,.0017,light),
                                       (.969,.03,.0036,tailor.gold)):
        cuff.rim(center, width, lift, metal)
    for sign in (-1, 1):
        # One broad acanthus on each side of the spine, then a wrist scroll.
        scroll(cuff, cuff.place(.46+.05*sign, .60, .094, sign, up=-1), .094, tailor.gold)
        scroll(cuff, cuff.place(.46+.05*sign, .885, .044, sign, up=-1), .044, light)
    cuff.stroke([(.46,.332), (.46,.493), (.46,.622), (.46,.756), (.46,.963)],
                tailor.gold, 5.5, .35, .003)
    cuff.jewel(.46, .216, tailor.gold, recess, tailor.trim)
    cuff.jewel(.46, .905, tailor.gold, recess, tailor.trim, .62)
