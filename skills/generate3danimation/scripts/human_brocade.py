"""Surface-fitted jacquard, lapels and raised metallic thread for layered tunics."""
from math import floor, pi, sin, tau

import bpy
from mathutils import Vector
import numpy as np

from human_body import _rounded
from human_face import _linear
from human_hands import _paint


def _color(tailor, area, height, fallback):
    """Measure the central fabric and reject transparent background pixels."""
    ref = tailor.ref
    h, w = ref.pixels.shape[:2]
    u, v = ref.uv(area, height, 0.)
    x, y = round(w*u), round(h*v)
    radius = max(2, round(ref.scale*.023))
    width = radius if area != "body" else int(ref.scale*.078)
    block = ref.pixels[max(y-radius, 0):y+radius, max(x-width, 0):x+width]
    good = block[block[:, :, 3] > .75, :3]
    if not len(good):
        return np.asarray(fallback)
    return np.clip(_linear(np.median(good, axis=0)), .004, .92)


def _silk(name, base):
    """Pack a small repeating damask swatch shared by both renderers."""
    material = _paint(name, tuple(base), .07, .48)
    nodes = material.node_tree.nodes
    shader = nodes.get("Principled BSDF")
    sheen = shader.inputs.get("Sheen Weight") or shader.inputs.get("Sheen")
    if sheen is not None:
        sheen.default_value = .115
    size = 256
    y, x = np.mgrid[:size, :size] * (tau/size)
    flower = np.cos(3*x + .78*np.sin(2*y))*np.cos(3*y + .78*np.sin(2*x))
    petals = np.exp(-((np.cos(x)+np.cos(y)+.24*flower)/.18)**2)
    diamonds = np.cos(x-y)*np.cos(x+y)
    weave = np.cos(71*x+57*y)*np.cos(23*x-34*y)
    shade = 1 + .065*flower + .20*petals + .055*diamonds + .047*weave
    linear = np.clip(shade[:, :, None]*base, 0, 1)
    pixels = np.ones((size, size, 4), np.float32)
    pixels[:, :, :3] = np.where(linear <= .0031308, 12.92*linear,
                                1.055*linear**(1/2.4)-.055)
    image = bpy.data.images.new(name + ".png", size, size, alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.update()
    image.pack()
    swatch = nodes.new("ShaderNodeTexImage")
    swatch.location = (-440, 230)
    swatch.image = image
    material.node_tree.links.new(swatch.outputs["Color"], shader.inputs["Base Color"])
    nodes.active = swatch
    return material


class _Patch:
    """Interpolate points and weights on the actual garment, including its folds."""

    def __init__(self, tailor, start, end, mat, side=None):
        self.layer = layer = tailor.coat
        first, last = layer.faces[start], layer.faces[end]
        self.n = len(first)
        self.origin = min(first)
        limit = max(last) + 1
        self.grid = np.asarray(layer.points[self.origin:limit]).reshape(-1, self.n, 3)
        self.weights = [{} for _ in self.grid]
        for (bone, value), indices in layer.weights.items():
            for i in indices:
                if self.origin <= i < limit and (i-self.origin) % self.n == 0:
                    self.weights[(i-self.origin)//self.n][bone] = value
        if side:
            bones = tailor.rig.data.bones
            shoulder = np.asarray(bones["UpperArm"+side].head_local)
            reach = np.asarray(bones["Hand"+side].head_local)-shoulder
            self.rows = ((self.grid.mean(axis=1)-shoulder) @ reach) / (reach @ reach)
        else:
            self.rows = (self.grid[:, self.n//4, 2]-tailor.hip.z) / tailor.height
        if mat not in layer.palette:
            layer.palette.append(mat)
        first_face = start - (len(self.grid)-1)*self.n
        layer.slots[first_face:end+1] = [layer.palette.index(mat)]*(end+1-first_face)
        for i, t in enumerate(self.rows):
            for j in range(self.n):
                layer.uv[self.origin+i*self.n+j] = (
                    abs(j/self.n-.5)*(5 if side else 12), t*9)

    def sample(self, x, t):
        # Angle around the section, longitudinal coordinate along the pattern.
        q = self.n*x/tau
        j = floor(q)
        u = q-j
        a, b = j % self.n, (j+1) % self.n
        row = min(max(int(np.searchsorted(self.rows, t)), 1), len(self.rows)-1)
        v = max(0., min(1., (t-self.rows[row-1])/(self.rows[row]-self.rows[row-1])))
        lo, hi = self.grid[row-1], self.grid[row]
        left, right = lo[a]*(1-v)+hi[a]*v, lo[b]*(1-v)+hi[b]*v
        point = Vector(left*(1-u)+right*u)
        tangent = Vector(right-left)
        normal = tangent.cross(Vector((hi[a]-lo[a])*(1-u)+(hi[b]-lo[b])*u)).normalized()
        bottom, top = self.weights[row-1], self.weights[row]
        weights = [(key, bottom.get(key, 0.)*(1-v) + top.get(key, 0.)*v)
                   for key in sorted(bottom.keys() | top.keys())]
        return point, normal, weights

    def stroke(self, knots, mat, width, taper=0., rise=.0013):
        """A closed, ridged thread, with optional brush-shaped tapered tips."""
        path = [self.sample(x, y) for x, y in _rounded(knots, 6)]
        rings = []
        for i, (point, normal, weights) in enumerate(path):
            tangent = path[min(i+1, len(path)-1)][0]-path[max(0, i-1)][0]
            across = normal.cross(tangent).normalized()
            radius = width*.0005*max(.05, sin(pi*i/(len(path)-1)))**taper
            center = point + rise*normal
            ring = []
            for u, v in ((-1, 0), (0, -1), (1, 0), (.46, .63), (0, 1), (-.46, .63)):
                p = center + radius*u*across + v*min(radius, .001)*normal
                ring.append((p, weights, (0, 0)))
            rings.append(ring)
        self.layer.shell(rings, mat)

    def band(self, path, material, edging, height=.0015):
        """Lay a strip of bias-cut silk between two gold outlines."""
        rows = []
        for left, right, t in _rounded(path, 6):
            row = []
            for j in range(9):
                x = left+(right-left)*j/8
                p, n, w = self.sample(x, t)
                row.append((p+n*(height+.0008*sin(pi*j/8)), w, (j/20, 7*t)))
            rows.append(row)
        # A thin underside keeps the exposed edges opaque at grazing angles.
        for row in rows:
            inside = []
            for p, w, uv in reversed(row):
                n = Vector((p.x, p.y, 0.)).normalized()
                inside.append((p-.0021*n, w, uv))
            row.extend(inside)
        self.layer.shell(rows, material)
        for edge in (0, 1):
            self.stroke([(row[edge], row[2]) for row in path], edging, 2.4, rise=height+.001)


def _cloud(fabric, x, y, scale, metal, sign):
    """A continuous ruyi outline with two inner curls and a wind tail."""
    def line(points, weight):
        fabric.stroke([(x+sign*u*scale, y+v*scale*.23) for u, v in points],
                      metal, weight, .35)
    line([(-.55,-.23),(-.33,-.12),(-.25,.015),(-.18,.11),(-.09,.1),
          (.02,.19),(.14,.17),(.2,.10),(.30,.09),(.35,.01),(.31,-.06),
          (.23,-.07),(.16,-.15),(.06,-.14),(-.01,-.09),(-.10,-.14),
          (-.22,-.11),(-.28,-.04),(-.33,-.08),(-.45,-.12)], 3.3)
    line([(-.16,.08),(-.03,.11),(.08,.06),(.08,0),(.02,-.03),(-.02,.005),(.01,.025)], 2.25)
    line([(.22,-.07),(.28,0),(.25,.055),(.17,.06),(.14,.015)], 1.6)


def _plume(fabric, x, y, scale, metal, sign=1):
    """Swept feather barbs converge into a flame on the front of the robe."""
    strokes = (
        (8., [(-.35,0.),(-.21,.074),(-.11,.145),(.14,.206),(.41,.239),
              (.53,.28),(.47,.319),(.36,.346),(.43,.394),(.45,.433)]),
        (4., [(-.32,.006),(-.15,.1),(.03,.147),(.39,.189),(.53,.221)]),
        (6., [(-.10,.143),(.13,.198),(.49,.23),(.63,.265),(.61,.31)]),
        (4., [(.29,.229),(.43,.27),(.31,.302),(.19,.333),(.21,.383)]),
        (3., [(.2,.215),(.27,.254),(.12,.295),(.10,.328)]),
        (4., [(-.18,.084),(-.12,.163),(-.025,.22),(-.04,.261)]),
        (3., [(-.24,.044),(-.24,.116),(-.3,.145),(-.31,.181)]),
        (3., [(-.13,.078),(.04,.112),(.14,.115),(.25,.14)]),
        (2., [(.45,.316),(.49,.349),(.56,.383),(.53,.427)]),
        (2., [(.32,.267),(.18,.283),(.19,.31)]))
    for width, knots in strokes:
        fabric.stroke([(x+sign*u*scale, y+v*scale) for u, v in knots],
                      metal, width*scale*1.24, .87)


def dress(tailor):
    """Add fitted brocade after tailoring and before layer mesh construction."""
    layer = tailor.coat
    paint = layer.palette.index(tailor.ref.paint)
    # The original tunic uses capped rings for the torso and sleeves.
    # The skirt follows a separate pattern with a doubled fabric edge.
    caps = [i for i, face in enumerate(layer.faces)
            if len(face) in (48, 32) and layer.slots[i] == paint]
    if [len(layer.faces[i]) for i in caps] != [48, 48, 32, 32, 32, 32]:
        raise ValueError("Brocade needs a fitted torso and two sleeve patterns")
    color = _color(tailor, "body", tailor.hip.z + .64*tailor.height, tailor.design["gem"])
    arm = tailor.rig.data.bones["Forearm.L"]
    sleeve = _color(tailor, "arm.L", arm.head_local.z+.028, color)
    warm = tailor.design["gem"][0] > tailor.design["gem"][2]
    flame = tailor.design["crown"] == "phoenix" or (tailor.design["crown"] == "none" and warm)
    silk = _silk("Figured satin", color*.96)
    sleeves = _silk("Sleeve damask", sleeve*.96)
    facing = _silk("Folded silk", np.asarray(tailor.brocade.diffuse_color[:3])*.86)
    edge = _paint("Raised gold thread", (.99,.625,.194), .58, .285)
    ground = _Patch(tailor, *caps[:2], silk)
    for sign in (-1, 1):
        side = [(.53,1.75,.419),(.58,1.76,.481),(.76,1.72,.559),
                (1.14,1.58,.63),(1.42,1.48,.725)]
        ground.band([(a if sign>0 else -b, b if sign>0 else -a, t)
                     for a,b,t in side], facing, tailor.seam)
    lapel = [(-.55,-.405,.417),(-.54,-.39,.511),(-.58,-.43,.618),
             (-.57,-.419,.693),(-.40,-.22,.757),(-.205,-.031,.81),(-.11,.019,.874)]
    ground.band(lapel, facing if flame else silk, edge, .003)
    if flame:
        _plume(ground, .036,.437,.915, edge)
        _plume(ground, -.81,.692,.35, edge, -1)
    else:
        _cloud(ground, -.006,.704,.903, edge, 1)
        _cloud(ground, .29,.534,.863, edge, 1)
        ground.stroke([(-.09,.763),(.07,.786),(.47,.78),(.84,.732),(1.13,.703)],
                      edge, 4.5, .85)
    for sign, start in ((1, 2), (-1, 4)):
        patch = _Patch(tailor, caps[start], caps[start+1], sleeves, ".L" if sign>0 else ".R")
        if flame:
            _plume(patch, -.27*sign, .237, .49, edge, sign)
        else:
            _cloud(patch, -.21*sign, .4, .98, tailor.seam, sign)
        patch.stroke([(-1.23*sign,.185),(-1.11*sign,.309),(-1.22*sign,.48),
                      (-1.045*sign,.582),(-.73*sign,.673)], tailor.seam, 1.65, .4)


class _Panel(_Patch):
    """Follow the outer surface of a split skirt from the hem up to the sash."""

    def __init__(self, layer, start, end, panel, silk, trim):
        self.layer = layer
        first = min(layer.faces[start])
        stop = max(layer.faces[end])+1
        # Each row returns across the inside of the same fabric panel.
        size = len(layer.faces[start])//2
        points = np.asarray(layer.points[first:stop]).reshape(-1, 2*size, 3)
        self.grid = points[:, :size]
        self.influences = [{} for _ in range(stop-first)]
        for (bone, weight), ids in layer.weights.items():
            for index in ids:
                if first <= index < stop:
                    self.influences[index-first][bone] = weight
        m = len(points)
        for i in range(m):
            for j in range(size):
                u, v = j/(size-1), i/(m-1)
                uv = (u*(6 if panel else 2), v*3.2)
                row = first + 2*i*size
                layer.uv[row+j] = layer.uv[row+2*size-1-j] = uv
        # Retain all of the original cut edges and their gold piping.
        offset = start-(m-1)*size*2
        for k in range(offset, end+1):
            column = (k-offset) % (size*2)
            lining = column == 0 or column >= size
            layer.slots[k] = layer.palette.index(trim if lining or k >= start else silk)

    def sample(self, x, t):
        rows, cols = self.grid.shape[:2]
        x = min(max(x, 0.), 1.)*(cols-1)
        t = min(max(t, 0.), 1.)*(rows-1)
        i, j = min(floor(t), rows-2), min(floor(x), cols-2)
        u, v = x-j, t-i
        bottom, top = self.grid[i:i+2, j:j+2]
        left = bottom[0]*(1-v)+top[0]*v
        right = bottom[1]*(1-v)+top[1]*v
        normal = Vector(right-left).cross(Vector((top[0]-bottom[0])*(1-u)
                                                 +(top[1]-bottom[1])*u)).normalized()
        weights = {}
        for row, a in ((i, 1-v), (i+1, v)):
            for col, b in ((j, 1-u), (j+1, u)):
                for name, value in self.influences[row*2*cols+col].items():
                    weights[name] = weights.get(name, 0.) + value*a*b
        return Vector(left*(1-u)+right*u), normal, list(weights.items())


def _hem_cloud(fabric, edge, sign, width, metal, side):
    """A cloud scroll with the wind tail angled toward the center of the skirt."""
    def line(points, weight):
        height = .51 if side else .183
        fabric.stroke([(edge + sign*width*u, height+v) for u,v in points], metal, weight, .4)
    line([(.49,-.09),(.336,-.054),(.27,.036),(.208,.104),(.137,.105),
          (.097,.074),(.049,.062),(.029,.007),(.071,-.032),(.136,-.029),
          (.168,-.066),(.225,-.068),(.285,-.032),(.281,.014),(.23,.037),
          (.153,.03),(.13,.005),(.156,-.018),(.192,-.004)], 3.2)
    line([(.071,-.03),(.074,.022),(.126,.061),(.19,.068),(.218,.051)], 1.7)
    line([(.31,-.027),(.35,-.005),(.39,-.012),(.39,-.04),(.36,-.047)], 2.)


def _hem_flame(fabric, edge, sign, width, metal):
    """Flame tongues follow each split, turning inward over the gold binding."""
    strokes = (
        (7.4, [(.07,.054),(.10,.15),(.21,.23),(.30,.32),(.23,.44),(.16,.56),
               (.24,.66),(.20,.78)]),
        (4.8, [(.07,.05),(.08,.22),(.21,.34),(.22,.41),(.15,.52),(.13,.64)]),
        (4.3, [(.12,.15),(.23,.22),(.34,.25),(.38,.36),(.35,.45)]),
        (3.4, [(.18,.52),(.24,.59),(.31,.65),(.32,.73)]),
        (2.5, [(.24,.06),(.24,.11),(.18,.15)]))
    for weight, path in strokes:
        fabric.stroke([(edge + sign*width*x, y) for x,y in path], metal,
                      weight, .76, rise=.00165)


def skirt(tailor):
    """Re-use the bodice's jacquard on all three articulated skirt panels."""
    layer = tailor.coat
    paint = layer.palette.index(tailor.ref.paint)
    caps = [i for i, face in enumerate(layer.faces)
            if len(face) == 58 and layer.slots[i] == paint]
    if len(caps) != 6:
        raise ValueError("Expected three paired, lined skirt panels")
    silk = next(m for m in layer.palette if m.name.startswith("Figured satin"))
    trim = next(m for m in layer.palette if m.name.startswith("Folded silk"))
    edge = next(m for m in layer.palette if m.name.startswith("Raised gold thread"))
    warm = tailor.design["gem"][0] > tailor.design["gem"][2]
    flame = tailor.design["crown"] == "phoenix" or (tailor.design["crown"] == "none" and warm)
    for idx, panel in enumerate((-1, 0, 1)):
        fabric = _Panel(layer, caps[2*idx], caps[2*idx+1], panel, silk, trim)
        for sign in ((panel,) if panel else (-1, 1)):
            origin = 0. if sign > 0 else 1.
            width = .39 if panel else 1.
            inset = origin+.028*sign*width
            fabric.stroke([(inset, y/7) for y in range(8)], edge, 1.6, rise=.0014)
            if flame:
                _hem_flame(fabric, origin, sign, width, edge)
            elif panel:
                _hem_cloud(fabric, origin, sign, .48, edge, True)
                fabric.stroke([(origin+sign*u, y) for u,y in
                               ((.025,.16),(.074,.238),(.147,.272),(.211,.352),(.307,.278))],
                              edge, 2.6, .72)
            else:
                _hem_cloud(fabric, origin, sign, 1., edge, False)
