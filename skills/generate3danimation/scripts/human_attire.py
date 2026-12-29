"""Build an overlapping, lined robe in the fitted figure's rest space.

The body, sleeves, collar, skirt panels, belt and trailing fabric stay
independently editable. Embroidery samples the same folds and skin weights
as the fabric below it. Coordinates follow the wearer's local measurements.
"""
from math import cos, pi, sin, tau

import numpy as np
from mathutils import Vector

from human_body import _chain, _rounded, _weight
from human_brocade import _Patch, _Panel, _color, _silk, _threads, _hem_cloud, _hem_flame
from human_cloth import _cloth, _silk as _lining
from human_flow import APRON, TRAIN, flap_weights, train_weights
from human_hands import _paint
from human_motifs import RISING, SWEEP, cloud, flame
from human_surface import floss, stitch, textile


def controls(settings, design):
    if not isinstance(settings, dict) or settings.keys() - {"motif", "folds", "train", "yoke"}:
        raise ValueError("Use an attire object with motif, folds, train and yoke")
    warm = int(design["gem"].lstrip("#")[:2], 16) > int(design["gem"][-2:], 16)
    fire = design["crown"] == "phoenix" or (design["crown"] == "none" and warm)
    opts = {"motif": "flame" if fire else "cloud", "folds": 1., "train": .78, "yoke": False, **settings}
    if opts["motif"] not in ("cloud", "flame"):
        raise ValueError("Use cloud or flame for attire.motif")
    if type(opts["yoke"]) is not bool:
        raise ValueError("Use a boolean for attire.yoke")
    for key, limit in (("folds", 1.5), ("train", 1.)):
        if type(opts[key]) not in (int, float) or not 0 <= opts[key] <= limit:
            raise ValueError(f"Use attire.{key} from 0 to {limit}")
    return opts


def _jacquard(name, base, fire, opts):
    """A repeat of satin petals, raised over the twill of the ground cloth."""
    size = 512
    # Three repeats per tile keep the figure small beside the embroidery.
    y, x = 3*np.mgrid[:size, :size]*tau/size
    if fire:
        x = x+.51*np.sin(2*y)+.16*np.sin(3*y)
    a, b = np.cos(x), np.cos(y)
    lattice = a*b
    petals = np.abs(np.sin(x+y)*np.sin(x-y))
    line = np.exp(-((petals-.57+.30*lattice)/.081)**2)
    curl = np.sin(4*x+1.7*np.sin(2*y))*np.sin(4*y+1.7*np.sin(2*x))
    bud = np.exp(-((abs(lattice)-.845+.085*curl)/.055)**2)
    jacquard = .53*line+.31*bud+.14*curl+.19*lattice
    linear = (1+(.30 if fire else .15)*jacquard)[:, :, None]*base
    return textile(_paint(name, tuple(base), roughness=.44), linear, (.8 if fire else .55)*jacquard, opts)


class _Thread:
    """Narrow satin stitches on a sampled patch, with a low, sewn-down crown."""
    def stroke(self, knots, mat, width, taper=0., rise=.0014):
        path = [self.sample(u, t) for u, t in _rounded(knots, 4)]
        rings = []
        for j, (point, n, skin) in enumerate(path):
            t = j/(len(path)-1)
            tangent = path[min(len(path)-1, j+1)][0]-path[max(j-1, 0)][0]
            across = n.cross(tangent).normalized()
            r = .00044*width*max(.04, sin(pi*t))**taper
            edge, crown = rise-.0009, rise+min(.00038, .55*r)
            rings.append([(point+across*(k*r)+n*h, skin, None)
                          for k, h in ((-1, edge), (0, edge-.0004), (1, edge),
                                       (.55, crown-.0001), (-.55, crown))])
        self.layer.shell(stitch(rings, (0., .5, 1., .78, .22)), mat)


class _Bodice(_Thread, _Patch):
    pass


class _Skirt(_Thread, _Panel):
    pass


def _cord(layer, samples, radius, mat):
    rings = []
    for j, (p, w, _) in enumerate(samples):
        path = samples[min(j+1, len(samples)-1)][0]-samples[max(j-1, 0)][0]
        tangent = path.normalized()
        axis = tangent.cross(Vector((0, 1, 0)))
        if axis.length < .08:
            axis = tangent.cross(Vector((1, 0, 0)))
        axis.normalize()
        b = tangent.cross(axis)
        rings.append([(p + radius*(axis*cos(k*tau/6)+b*sin(k*tau/6)), w, (0., 0.))
                      for k in range(6)])
    layer.shell(stitch(rings, [abs(k/3-1) for k in range(6)]), mat)


def _binding(layer, grid, mat, trim, accent):
    _cloth(layer, grid, mat, .0022)
    for column, radius, color in ((0, .0019, trim), (-1, .00135, trim), (2, .00082, accent)):
        _cord(layer, [row[column] for row in grid], radius, color)


def _wrap():
    # Center, width and height of the upper leaf, from the sash to the neck.
    return np.array(list(_rounded([
        (-.47,.125,.426),(-.51,.120,.515),(-.545,.118,.60),(-.53,.122,.668),
        (-.435,.132,.735),(-.265,.146,.795),(-.045,.180,.848),(.23,.262,.893)], 7)))


def _crossed(t, patch, face, gold, straw):
    """Two bias-cut wraps. Turn each leaf up the neck and meet at the nape."""
    wrap = _wrap()
    for hand in (1, -1):
        grid = []
        for center, width, h in wrap:
            if h < (.426 if hand > 0 else .795):
                continue
            row = []
            for k in range(13):
                u = k/12
                a = center+(u-.5)*width
                if hand < 0:
                    # Cut the lower leaf along the upper one, just inside its edge.
                    cover = np.interp(h, wrap[:, 2], wrap[:, 0]+.5*wrap[:, 1])-.03
                    a = max(a, -cover)
                a *= hand
                p, n, w = patch.sample(a, h)
                # The lower leaf also has to clear the stitching underneath.
                lift = (.0056 if hand>0 else .0034) + .0012*sin(pi*u)
                row.append((p+n*lift, w, (u*.32, h*6)))
            grid.append(row)
        edge = grid[-1]
        for j in range(1, 53):
            a = .39+(pi-.39+.04)*j/52
            f = max(0, cos(a))
            row = []
            for k in range(13):
                u = k/12
                width = .035*u
                radius = .060+width+.002*sin(pi*u)
                x = hand*(radius+.003)*sin(a)*t.scale
                y = -cos(a)*(radius+.014*f)*t.depth
                z = t.hip.z+t.height*(.989-.063*u-.126*f**2)
                v = min(1., j/10)
                v = v*v*(3-2*v)
                point = edge[k][0].lerp(Vector((x, y, z)), v)
                w = _weight("Chest", "Head", ((point.z-t.hip.z)/t.height-.91)/.16)
                row.append((point, w, (u*.32, .893*6+j*.039)))
            grid.append(row)
        if hand < 0:
            grid = [row[::-1] for row in grid]
        _binding(t.lapels, grid, face, gold, straw)


def _yoke(patch, face, gold):
    """Contrast shoulder panels that end under the upper lapel."""
    wrap = _wrap()[21:]
    def leaf(a):
        return np.interp(a, wrap[:, 0], wrap[:, 2])
    seams = ([(-1.42,.838),(-1.24,.812),(-.98,.775),(-.70,.752),(-.47,.742)],
             [(.0,.853),(.25,.843),(.50,.824),(.80,.808),(1.10,.812),(1.42,.838)])
    for right, seam in enumerate(seams):
        path = list(_rounded(seam, 8))
        columns = [((a, h), (a, min(.933, leaf(a)) if right and a < .23 else .933))
                   for a, h in path]
        if not right:
            # Above the crossing, the cut follows the leaf up to the neck.
            columns += [((a, leaf(a)), (a, .933)) for a in np.linspace(-.44, .50, 18)]
        patch.fill([(low, (top[0], max(top[1], low[1]+.001))) for low, top in columns],
                   face, .0017, .0002, 12, repeat=.08)
        patch.tongue(path, [.0027]*len(path), gold, .0026, .0006, 2)


def _robe(t, coat, silk, face, gold, straw, shade, pearl, fire):
    # Let the underskirt take over below the sash. This keeps the lower
    # edge of the inner bodice clear of the articulated front splits.
    pattern = [(.194, 160, 104, -2)] + coat[3:]
    t.trunk(t.coat, list(_rounded(pattern, 6)), silk, True, n=80, rounded=False)
    grid = np.array(t.coat.points, dtype=float).reshape(-1, 80, 3)
    a = np.arange(80)[None, :]*tau/80
    h = (grid[:, 20:21, 2]-t.hip.z)/t.height
    # Tension originates at the sash and converges on the armholes. Low
    # diagonal ridges alternate with deeper gathers across the lower back.
    side = np.sin(a)
    front = np.cos(a)
    ribs = np.exp(-((h-.508-.064*side**2)/.086)**2)
    bias = 72*h+3*side+3.3*np.cos(2*a)
    crease = .00225*ribs*(np.sin(bias)+.54*np.sin(1.78*bias+side))
    crease += .0029*np.exp(-((h-.76-.051*abs(side))/.064)**2)*np.sin(69*h+9*front)*side**4
    crease += .0024*np.sin(15*a+3*h)*np.exp(-((h-.612)/.222)**2)*np.maximum(0.,-front)
    crease *= t.attire["folds"]
    grid[:, :, 0] += side*crease
    grid[:, :, 1] -= front*crease
    grid[:, :, 1] += .014*np.exp(-((h-.77)/.107)**2-((front+.525)/.286)**2)
    t.coat.points = [tuple(p) for p in grid.reshape(-1,3)]
    patch = _Bodice(t, len(t.coat.faces)-2, len(t.coat.faces)-1, silk)
    for s in (-1, 1):
        side = [(.51,1.97,.416),(.65,1.92,.485),(.93,1.83,.553),
                (1.27,1.66,.638),(1.43,1.51,.745)]
        patch.band([(a if s>0 else -b, b if s>0 else -a, v)
                    for a,b,v in side], face, gold)
        patch.stroke([(s*a, h) for a,h in ((.593,.449),(.77,.493),(1.04,.566),
                      (1.30,.618),(1.467,.704))], straw, 1.5, .52, .0027)
        # Shoulder seams and the back darts visible beneath the hair.
        patch.stroke([(s*x, h) for x,h in ((1.15,.774),(.94,.829),(.85,.87),(.61,.914))],
                     gold, 3.1, .35, .0034 if t.attire["yoke"] else .0014)
        patch.stroke([(s*x, h) for x,h in ((2.49,.43),(2.34,.64),(2.08,.784),(2.17,.87))],
                     gold, 2.35, .25)
    if t.attire["yoke"]:
        _yoke(patch, face, gold)
    _crossed(t, patch, face, gold, straw)
    if fire:
        for x, h, size, sign, turn, shape in ((-.27,.432,.245,1,.24,SWEEP),
                                              (-.90,.545,.118,-1,-.08,RISING)):
            flame(patch, patch.place(x, h, size, sign, turn), size, gold, straw, shade, shape)
    else:
        for x, h, size, sign in ((-.02,.690,.132,1), (.42,.528,.122,1)):
            cloud(patch, patch.place(x, h, size, sign), size, gold, pearl)


def _panel(layer, grid, side, silk, facing, gold):
    """Stitch a second surface across the inside of a panel and bind its edges."""
    if facing not in layer.palette:
        layer.palette.append(facing)
    # Line the open cloth along its own surface normal. A radial inset
    # folds back through the corner of a flared train.
    for row in grid:
        inside = []
        for j, (p, w, uv) in enumerate(row):
            tangent = row[min(len(row)-1, j+1)][0]-row[max(0, j-1)][0]
            normal = tangent.cross(Vector((0,0,1))).normalized()
            inside.append((p-.0038*normal, w, uv))
        row.extend(inside[::-1])
    layer.shell(grid, silk)
    grid = [row[:len(row)//2] for row in grid]
    patch = _Skirt(layer, len(layer.faces)-2, len(layer.faces)-1, side, silk, facing)
    for col in (0, -1):
        _cord(layer, [row[col] for row in grid], .0023, gold)
    _cord(layer, grid[0], .00235, gold)
    _cord(layer, grid[1], .00092, gold)
    return patch


def _panels(t, silk, facing, gold, straw, shade, pearl, fire):
    """Flared, overlapping front and side gores with shaped hems."""
    hem = t.design["hem"]
    for side in (-1, 0, 1):
        grid = []
        for h in np.linspace(1., 0., 36):
            row = []
            for u in np.linspace(0, 1, 41 if side else 25):
                if side:
                    outer = u if side>0 else 1-u
                    a = side*(.245+.235*h + outer*(pi-.217-.235*h))
                    drop = .075-.117*sin(pi*outer)+.074*outer**3
                    # Flat gores at the front, loosening into soft pleats behind.
                    back = .22+.78*outer**1.6
                    gather = back*(.026*cos(9*a+.73*h)+.009*sin(17*a-1.72*h))
                else:
                    a = (2*u-1)*(.30+.068*h)
                    drop = .065-.102*abs(u-.5) if fire else .035-.061*(u-.5)**2
                    gather = .007*cos(4*pi*u+.16*h)
                z = .326 + (hem-.326)*h - h*h*drop
                flare = h*h*(3-2*h)
                wave = 1+t.attire["folds"]*gather*(.27+.73*flare)
                w = .124*t.figure["waist"] + .109*h**.84*t.figure["hips"]+.009*flare
                d = .092+.047*sin(h*pi*.68)+.013*h+(.017+.031*max(0,-cos(a)))*flare
                if not side:
                    d += .006
                x = t.hip.x+sin(a)*w*wave*t.scale
                y = -cos(a)*d*wave*t.depth
                p = Vector((x, y, t.hip.z+t.height*z))
                if z > .21:
                    skin = _weight("Pelvis", "Chest", (z-.09)/.43 * min(1., (z-.21)/.088))
                elif t.flow and not side:
                    # One leaf hangs in front of both thighs. Swing it as a
                    # whole, or the raised knee folds it down the middle.
                    skin = _chain(("Pelvis", *APRON), (.036, .186), (.036, .080), .206-z)
                else:
                    lift = min(.97, max(0., (.206-z)/.25))*min(1., 4*abs(sin(a)))
                    skin = _weight("Pelvis", "Thigh.L" if a>0 else "Thigh.R", lift)
                    if t.flow:
                        suffix = ".L" if a>0 else ".R"
                        if t.attire["train"]:
                            # The seat lies under the train and swings with it.
                            skin = _chain(("Pelvis", *(n+suffix for n in TRAIN)), *train_weights(),
                                          1-p.z/t.hip.z)
                        skin = flap_weights(skin, suffix, abs(a), .206-z)
                row.append((p, skin, (u, h)))
            grid.append(row)
        cloth = _panel(t.skirt, grid, side, silk, facing, gold)
        cloth.border(.0088, gold)
        for s in ((side,) if side else (-1, 1)):
            edge = 0. if s > 0 else 1.
            if fire:
                _hem_flame(cloth, edge, s, gold, straw, shade, bool(side))
            else:
                _hem_cloud(cloth, edge, s, gold, pearl, bool(side))


def _train(t, facing, gold, straw, shade, pearl, fire):
    """Two long pleated leaves, weighted to the existing paired robe pivots."""
    length = t.attire["train"]
    if not length:
        return
    height = t.hip.z
    lining = _silk("Train lining", np.asarray(facing.diffuse_color[:3])*.56, t.surface)
    for side, suffix in ((1, ".L"), (-1, ".R")):
        grid = []
        for h in np.linspace(1., 0., 43):
            row = []
            for u in np.linspace(0., 1., 22):
                v = 1-u if side > 0 else u
                spread = sin(.5*pi*min(1., h*2.85))
                start = .319*t.height
                drop = length*height*(.84+.163*sin(pi*v*.79)-.082*(1-v))
                point = .042*cos(2*pi*v+.73) if fire else .028*cos(2*pi*v)
                z = height+start*(1-h)-h*drop + h**3*point*length
                # Wrap over the back of the peplum before releasing into
                # the longer folds, keeping a little space behind the seat.
                a = .052+1.101*v
                release = min(1., max(0., (height+start-z)/(.42*t.height)))
                ease = sin(release*pi*.5)
                x = (.13+.123*ease)*sin(a)
                x += (.049+.015*v)*h**2+.018*h*sin(8*h+2*v+side)
                pleat = .015*cos(5*pi*v+.815*h)+.004*sin(9*pi*v-1.7*h)
                y = (.091+.15*ease)*cos(a)+.016*ease
                y += .072*h*(.6+v)+.031*h*sin(h*8+2*v)+pleat*spread*t.attire["folds"]
                p = Vector((t.hip.x+side*x*t.scale, y*t.depth, z))
                if t.flow:
                    weights = _chain(("Pelvis", *(n+suffix for n in TRAIN)), *train_weights(), 1-z/height)
                elif t.silk:
                    if z > .875*height:
                        weights = _weight("Pelvis","Robe"+suffix,(1.11*height-z)/(.235*height))
                    else:
                        weights = _weight("Robe"+suffix,"RobeTip"+suffix,(.782*height-z)/(.26*height))
                else:
                    weights = [("Pelvis", 1.)]
                row.append((p, weights, (u, h)))
            grid.append(row)
        cloth = _panel(t.train, grid, side, facing, lining, gold)
        cloth.border(.0105, gold)
        # Keep the motifs between the pleats, clear of both bound edges.
        motifs = (((.60,.05,.30,-1), (.25,.06,.19,1)) if fire else
                  ((.40,.125,.128,1), (.58,.255,.104,-1), (.40,.365,.078,1)))
        for x, h, size, s in motifs:
            x = x if side > 0 else 1-x
            if fire:
                flame(cloth, cloth.place(x, h, size, s*side), size, gold, straw, shade)
            else:
                cloud(cloth, cloth.level(x, h, size, s*side), size, gold, pearl, tail=h > .2 and size > .09)


def dress(t, coat):
    t.rig["woven_coat"] = True
    _lining(t)
    fire = t.attire["motif"] == "flame"
    color = _color(t, "body", t.hip.z+.64*t.height, t.design["gem"])
    # Normalize highlights on pale satin, preserve a deep dye in dark fabric.
    tint = color * (np.array([.92, .83, .88]) if fire else np.array([.96, .99, 1.04]))
    silk = _jacquard("Silk jacquard", tint, fire, t.surface)
    facing = _silk("Contrast satin", np.asarray(t.brocade.diffuse_color[:3])*.68, t.surface)
    gold = floss(_paint("Couched gold", (.98,.485,.075), .9), sewn=True, metal=.85)
    straw, shade, pearl = _threads()
    _robe(t, coat, silk, facing, gold, straw, shade, pearl, fire)
    _panels(t, silk, facing, gold, straw, shade, pearl, fire)
    _train(t, facing, gold, straw, shade, pearl, fire)
