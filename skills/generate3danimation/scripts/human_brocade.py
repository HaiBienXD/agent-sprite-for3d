"""Surface-fitted jacquard, lapels and raised metallic thread for layered tunics."""
from math import floor, pi, sin, tau

from mathutils import Vector
import numpy as np

from human_body import _rounded
from human_face import _linear
from human_hands import _paint
from human_motifs import Needlework, SWEEP, cloud, flame
from human_surface import floss, stitch, textile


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


def _silk(name, base, opts):
    """A small repeating damask, with the dye and weave visible in both renderers."""
    size = 512
    y, x = 2*np.mgrid[:size, :size] * (tau/size)
    flower = np.cos(3*x + .78*np.sin(2*y))*np.cos(3*y + .78*np.sin(2*x))
    petals = np.exp(-((np.cos(x)+np.cos(y)+.24*flower)/.18)**2)
    diamonds = np.cos(x-y)*np.cos(x+y)
    relief = .20*flower + .62*petals + .17*diamonds
    shade = 1 + .045*flower + .085*petals + .04*diamonds
    material = _paint(name, tuple(base), roughness=.48)
    return textile(material, shade[:, :, None]*base, .7*relief, opts)


class _Patch(Needlework):
    """Interpolate points and weights on the actual garment, including its folds."""
    sewn = True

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
        """A closed satin stitch or metal ridge, with optional brush-shaped tips."""
        path = [self.sample(x, y) for x, y in _rounded(knots, 6)]
        rings = []
        for i, (point, normal, weights) in enumerate(path):
            tangent = path[min(i+1, len(path)-1)][0]-path[max(0, i-1)][0]
            across = normal.cross(tangent).normalized()
            radius = width*.0005*max(.05, sin(pi*i/(len(path)-1)))**taper
            edge, crown = 0., min(radius, .001)
            if self.sewn:
                # Turn the edges down into the cloth. A tube held above the
                # surface reads as wire, however soft the thread shader is.
                radius, edge, crown = .88*radius, .0008, min(.5*radius, .00042)
            ring = []
            for u, v in ((-1, 0), (0, -1), (1, 0), (.46, .63), (0, 1), (-.46, .63)):
                lift = rise + v*crown - (edge if v <= 0 else 0)
                ring.append((point + radius*u*across + lift*normal, weights, (0, 0)))
            rings.append(ring)
        self.layer.shell(stitch(rings, (0., .5, 1., .73, .5, .27)), mat)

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


def _threads():
    """Outline, core and padding threads that go with the main gold."""
    return (floss(_paint("Bright floss", (1., .74, .31), .8), sewn=True),
            floss(_paint("Outline floss", (.30, .085, .020), .6), sewn=True),
            floss(_paint("Pearl floss", (.86, .94, 1.)), sewn=True))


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
    flames = tailor.design["crown"] == "phoenix" or (tailor.design["crown"] == "none" and warm)
    opts = tailor.surface
    silk = _silk("Figured satin", color*.96, opts)
    sleeves = _silk("Sleeve damask", sleeve*.96, opts)
    facing = _silk("Folded silk", np.asarray(tailor.brocade.diffuse_color[:3])*.86, opts)
    edge = floss(_paint("Raised gold thread", (.99,.625,.194), .58), sewn=True)
    light, shade, pearl = tailor.threads = _threads()
    ground = _Patch(tailor, *caps[:2], silk)
    for sign in (-1, 1):
        side = [(.53,1.75,.419),(.58,1.76,.481),(.76,1.72,.559),
                (1.14,1.58,.63),(1.42,1.48,.725)]
        ground.band([(a if sign>0 else -b, b if sign>0 else -a, t)
                     for a,b,t in side], facing, tailor.seam)
    lapel = [(-.55,-.405,.417),(-.54,-.39,.511),(-.58,-.43,.618),
             (-.57,-.419,.693),(-.40,-.22,.757),(-.205,-.031,.81),(-.11,.019,.874)]
    ground.band(lapel, facing if flames else silk, edge, .003)
    if flames:
        flame(ground, ground.place(-.30, .437, .225), .225, edge, light, shade, SWEEP)
        flame(ground, ground.place(-.88, .66, .105, -1), .105, edge, light, shade)
    else:
        cloud(ground, ground.place(.02, .69, .125), .125, edge, pearl)
        cloud(ground, ground.place(.36, .53, .115), .115, edge, pearl)
        ground.stroke([(-.09,.763),(.07,.786),(.47,.78),(.84,.732),(1.13,.703)],
                      edge, 4.5, .85)
    for sign, start in ((1, 2), (-1, 4)):
        patch = _Patch(tailor, caps[start], caps[start+1], sleeves, ".L" if sign>0 else ".R")
        if flames:
            flame(patch, patch.place(.25*sign, .66, .12, sign, up=-1), .12, edge, light, shade)
        else:
            cloud(patch, patch.place(.25*sign, .40, .10, sign, up=-1), .10, edge, pearl)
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


def _hem_cloud(fabric, edge, sign, gold, satin, side):
    """Clouds banked in the lower corner, with a smaller one drifting above."""
    across, _ = fabric.measure(edge+.1*sign, .1)
    step = sign/across.length
    size = .092 if side else .066
    x = edge+step*(.075 if side else .046)
    cloud(fabric, fabric.place(x, .165, size, sign), size, gold, satin)
    if side:
        cloud(fabric, fabric.place(edge+step*.088, .57, .082, sign), .082, gold, satin)
        cloud(fabric, fabric.place(edge+step*.205, .25, .074, -sign), .074, gold, satin)


def _hem_flame(fabric, edge, sign, gold, light, shade, side):
    """Flames climb from the hem beside each split, leaning into the panel."""
    across, _ = fabric.measure(edge+.1*sign, .1)
    step = sign/across.length
    size = .172 if side else .150
    x = edge+step*(.056 if side else .037)
    flame(fabric, fabric.place(x, .11, size, sign), size, gold, light, shade)
    if side:
        flame(fabric, fabric.place(edge+step*.150, .10, .108, -sign), .108, gold, light, shade)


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
    light, shade, pearl = tailor.threads
    warm = tailor.design["gem"][0] > tailor.design["gem"][2]
    flames = tailor.design["crown"] == "phoenix" or (tailor.design["crown"] == "none" and warm)
    for idx, panel in enumerate((-1, 0, 1)):
        fabric = _Panel(layer, caps[2*idx], caps[2*idx+1], panel, silk, trim)
        for sign in ((panel,) if panel else (-1, 1)):
            origin = 0. if sign > 0 else 1.
            if flames:
                _hem_flame(fabric, origin, sign, edge, light, shade, bool(panel))
            else:
                _hem_cloud(fabric, origin, sign, edge, pearl, bool(panel))
        fabric.border(.0085, edge, sides=(panel >= 0, panel <= 0))
