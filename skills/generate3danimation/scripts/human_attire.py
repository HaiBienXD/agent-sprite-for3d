"""Build an overlapping, lined robe in the fitted figure's rest space.

The body, sleeves, collar, skirt panels, belt and trailing fabric stay
independently editable. Embroidery samples the same folds and skin weights
as the fabric below it. Coordinates follow the wearer's local measurements.
"""
from math import cos, pi, sin, tau

import bpy
import numpy as np
from mathutils import Vector

from human_body import _rounded, _weight
from human_brocade import _Patch, _Panel, _color, _silk, _cloud, _hem_cloud, _hem_flame
from human_cloth import _cloth, _silk as _lining
from human_hands import _paint


def controls(settings, design):
    if not isinstance(settings, dict) or settings.keys() - {"motif", "folds", "train"}:
        raise ValueError("Use an attire object with motif, folds and train")
    warm = int(design["gem"].lstrip("#")[:2], 16) > int(design["gem"][-2:], 16)
    fire = design["crown"] == "phoenix" or (design["crown"] == "none" and warm)
    opts = {"motif": "flame" if fire else "cloud", "folds": 1., "train": .78, **settings}
    if opts["motif"] not in ("cloud", "flame"):
        raise ValueError("Use cloud or flame for attire.motif")
    for key, limit in (("folds", 1.5), ("train", 1.)):
        if type(opts[key]) not in (int, float) or not 0 <= opts[key] <= limit:
            raise ValueError(f"Use attire.{key} from 0 to {limit}")
    return opts


def _jacquard(name, base, fire):
    """A repeat of satin petals, with alternating warp and weft relief."""
    mat = _paint(name, tuple(base), .058, .41)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes["Principled BSDF"]
    for key, value in (("Sheen Weight", .19), ("Sheen Roughness", .49),
                       ("Anisotropic IOR Level", .23), ("Specular IOR Level", .34)):
        if key in shader.inputs:
            shader.inputs[key].default_value = value
    size = 512
    y, x = np.mgrid[:size, :size]*tau/size
    if fire:
        x = x+.51*np.sin(2*y)+.16*np.sin(3*y)
    a, b = np.cos(x), np.cos(y)
    lattice = a*b
    petals = np.abs(np.sin(x+y)*np.sin(x-y))
    line = np.exp(-((petals-.57+.30*lattice)/.081)**2)
    curl = np.sin(4*x+1.7*np.sin(2*y))*np.sin(4*y+1.7*np.sin(2*x))
    bud = np.exp(-((abs(lattice)-.845+.085*curl)/.055)**2)
    jacquard = .53*line+.31*bud+.14*curl+.19*lattice
    fibers = np.cos(121*x+2*np.sin(y))*np.cos(96*y)
    height = jacquard + .115*fibers
    linear = (1+.24*jacquard+.051*fibers)[:, :, None]*base
    color = np.where(linear <= .0031308, 12.92*linear, 1.055*linear**(1/2.4)-.055)
    dx = np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)
    dy = np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)
    normal = np.dstack((-.29*dx, -.32*dy, np.ones_like(height)))
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    for label, pixels, pos in (("Pattern", color, 235), ("Weave", .5+.5*normal, -120)):
        image = bpy.data.images.new(name+" "+label+".png", size, size, alpha=False)
        if label == "Weave":
            image.colorspace_settings.name = "Non-Color"
        rgba = np.ones((size, size, 4), np.float32)
        rgba[:, :, :3] = pixels.clip(0, 1)
        image.pixels.foreach_set(rgba.ravel())
        image.update()
        image.pack()
        tex = nodes.new("ShaderNodeTexImage")
        tex.location = (-645, pos)
        tex.image = image
        if label == "Pattern":
            links.new(tex.outputs[0], shader.inputs["Base Color"])
            pigment = tex
        else:
            relief = nodes.new("ShaderNodeNormalMap")
            relief.location = (-290, -140)
            links.new(tex.outputs[0], relief.inputs["Color"])
            links.new(relief.outputs[0], shader.inputs["Normal"])
    nodes.active = pigment
    return mat


class _Thread:
    """Narrow satin stitches on a sampled patch, with a domed cross section."""
    def stroke(self, knots, mat, width, taper=0., rise=.0014):
        path = [self.sample(u, t) for u, t in _rounded(knots, 4)]
        rings = []
        for j, (point, n, skin) in enumerate(path):
            t = j/(len(path)-1)
            tangent = path[min(len(path)-1, j+1)][0]-path[max(j-1, 0)][0]
            across = n.cross(tangent).normalized()
            r = .0005*width*max(.04, sin(pi*t))**taper
            rings.append([(point+across*(k*r)+n*(rise+min(.00086, r)*h), skin, (k, t))
                          for k, h in ((-1, 0), (0, -.8), (1, 0), (.27, 1), (-.48, .86))])
        self.layer.shell(rings, mat)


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
    layer.shell(rings, mat)


def _binding(layer, grid, mat, trim, accent):
    _cloth(layer, grid, mat, .0022)
    for column, radius, color in ((0, .0019, trim), (-1, .00135, trim), (2, .00082, accent)):
        _cord(layer, [row[column] for row in grid], radius, color)


def _crossed(t, patch, face, gold, straw):
    """Two bias-cut wraps. Turn each leaf up the neck and meet at the nape."""
    for hand in (-1, 1):
        grid = []
        start = .426 if hand > 0 else .759
        for center, width, h in _rounded([
                (-.53,.191,.426),(-.56,.163,.515),(-.59,.153,.616),
                (-.56,.171,.681),(-.413,.192,.745),(-.198,.192,.807),
                (.033,.215,.854),(.23,.284,.893)], 7):
            if h < start:
                continue
            row = []
            for k in range(13):
                u = k/12
                a = hand*(center+(u-.5)*width)
                p, n, w = patch.sample(a, h)
                lift = (.0049 if hand>0 else .002) + .0015*sin(pi*u)
                lift += .00082*cos(4*pi*u)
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


def _phoenix(patch, gold, straw, shadow):
    """Long sweeping flight feathers terminating in a curled phoenix crest."""
    paths = [
        (14, [(-.33,.438),(-.27,.492),(-.06,.558),(.27,.605),(.46,.646),
              (.42,.699),(.27,.728),(.20,.765),(.34,.797)]),
        (8, [(-.27,.46),(-.31,.528),(-.17,.592),(.046,.621),(.21,.65),(.3,.69)]),
        (6, [(-.17,.524),(.073,.56),(.36,.582),(.59,.623),(.66,.694)]),
        (6, [(-.28,.467),(-.093,.505),(.15,.512),(.32,.551)]),
        (6, [(.037,.58),(.10,.632),(.069,.689),(-.055,.726),(.005,.785)]),
        (5, [(.184,.60),(.241,.636),(.20,.682),(.103,.711)]),
        (4, [(.38,.631),(.521,.678),(.48,.738),(.61,.783)]),
        (4, [(.255,.737),(.297,.763),(.446,.787),(.432,.835)]),
        (3, [(.194,.759),(.158,.792),(.22,.827),(.165,.853)]),
        (4, [(-.329,.483),(-.353,.55),(-.28,.598),(-.304,.65)]),
        (4, [(.12,.561),(.45,.561),(.68,.585)]),
        (5, [(-.70,.642),(-.71,.714),(-.594,.768),(-.51,.809),(-.61,.858)]),
        (4, [(-.70,.705),(-.76,.773),(-.69,.84)]),
        (3, [(-.775,.743),(-.894,.79),(-.86,.856)])]
    for i, (width, knots) in enumerate(paths):
        if i < 6:
            patch.stroke(knots, shadow, width+2.4, .76, .0011)
        patch.stroke(knots, gold if i%3 != 1 else straw, width, .83, .00195)
        if i < 5:
            patch.stroke([(x-.012, y+.002) for x,y in knots], straw, 1.4, .55, .0029)


def _robe(t, coat, silk, face, gold, straw, shade, fire):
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
                     gold, 3.1, .35)
        patch.stroke([(s*x, h) for x,h in ((2.49,.43),(2.34,.64),(2.08,.784),(2.17,.87))],
                     gold, 2.35, .25)
    _crossed(t, patch, face, gold, straw)
    if fire:
        _phoenix(patch, gold, straw, shade)
    else:
        for a,h,scale,sign in ((-.035,.711,1.,1),(.344,.523,.913,1),
                               (.604,.821,.63,1),(-.867,.794,.53,-1)):
            _cloud(patch, a, h, scale, gold, sign)
        for d in (0, .012):
            patch.stroke([(-.064,.756+d),(.195,.787+d),(.45,.774+d),
                          (.78,.722+d),(1.1,.705+d)], gold if not d else straw,
                         5.4 if not d else 2.1, .84)
        patch.stroke([(-.33,.564),(-.235,.579),(-.12,.608),(.029,.624),(.425,.61),
                      (.69,.621),(.74,.652),(.66,.671),(.55,.655)], gold, 2.3, .59)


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


def _panels(t, silk, facing, gold, straw, fire):
    """Flared, overlapping front and side gores with shaped hems."""
    hem = t.design["hem"]
    for side in (-1, 0, 1):
        grid = []
        for h in np.linspace(1., 0., 36):
            row = []
            for u in np.linspace(0, 1, 41 if side else 25):
                if side:
                    outer = u if side>0 else 1-u
                    a = side*(.245+.248*h + outer*(pi-.217-.248*h))
                    drop = .075-.117*sin(pi*outer)+.074*outer**3
                    gather = .041*cos(14*a+.73*h)+.018*sin(23*a-1.72*h)
                else:
                    a = (2*u-1)*(.29+.126*h)
                    drop = .065-.102*abs(u-.5) if fire else .035-.061*(u-.5)**2
                    gather = .024*cos(4*pi*u+.16*h)+.011*cos(9*pi*u-.4*h)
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
                else:
                    lift = min(.97, max(0., (.206-z)/.25))*min(1., 4*abs(sin(a)))
                    skin = _weight("Pelvis", "Thigh.L" if a>0 else "Thigh.R", lift)
                row.append((p, skin, (u, h)))
            grid.append(row)
        cloth = _panel(t.skirt, grid, side, silk, facing, gold)
        for s in ((side,) if side else (-1, 1)):
            edge = 0. if s > 0 else 1.
            width = .39 if side else 1.
            cloth.stroke([(edge+.033*width*s, y/8) for y in range(9)], straw, 1.7)
            if fire:
                _hem_flame(cloth, edge, s, width, gold)
                cloth.stroke([(edge+s*x*width, y) for x,y in
                              ((.11,.11),(.28,.17),(.38,.23),(.448,.35),(.423,.43))],
                             straw, 3.6, .87)
            else:
                _hem_cloud(cloth, edge, s, .474 if side else .94, gold, bool(side))
                if side:
                    cloth.stroke([(edge+s*x,y) for x,y in
                                  ((.021,.115),(.079,.18),(.119,.266),(.208,.32),
                                   (.279,.296),(.299,.22),(.235,.19),(.203,.239))],
                                 gold, 3.8, .62)
                    _hem_cloud(cloth, edge+s*.163, s, .371, straw, False)
                else:
                    cloth.stroke([(edge+s*x,y) for x,y in
                                  ((.103,.225),(.216,.295),(.391,.317),(.485,.409))],
                                 straw, 2.4, .62)
        if side:
            # Gilt border and a contrasting lining along the rear split.
            edge = 1. if side>0 else 0.
            cloth.stroke([(edge-.025*side,y/10) for y in range(11)], gold, 4.6)


def _train(t, facing, gold, straw, fire):
    """Two long pleated leaves, weighted to the existing paired robe pivots."""
    length = t.attire["train"]
    if not length:
        return
    height = t.hip.z
    lining = _silk("Train lining", np.asarray(facing.diffuse_color[:3])*.56)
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
                if t.silk:
                    if z > .875*height:
                        weights = _weight("Pelvis","Robe"+suffix,(1.11*height-z)/(.235*height))
                    else:
                        weights = _weight("Robe"+suffix,"RobeTip"+suffix,(.782*height-z)/(.26*height))
                else:
                    weights = [("Pelvis", 1.)]
                row.append((p, weights, (u, h)))
            grid.append(row)
        cloth = _panel(t.train, grid, side, facing, lining, gold)
        for s in (-1, 1):
            edge = 0. if s>0 else 1.
            for inset, width, mat in ((.035, 3.5, gold), (.069, 1.6, straw)):
                cloth.stroke([(edge+s*inset, y/18) for y in range(19)], mat, width)
            if fire:
                _hem_flame(cloth, edge+s*.067, s, .92, gold)
            else:
                _hem_cloud(cloth, edge+s*.055, s, .79, gold, False)
                cloth.stroke([(edge+s*x, y) for x,y in
                              ((.127,.26),(.178,.334),(.349,.382),(.435,.45),
                               (.32,.558),(.125,.622),(.124,.74))], straw, 4, .9)


def dress(t, coat):
    t.rig["woven_coat"] = True
    _lining(t)
    fire = t.attire["motif"] == "flame"
    color = _color(t, "body", t.hip.z+.64*t.height, t.design["gem"])
    # Normalize highlights on pale satin, preserve a deep dye in dark fabric.
    tint = color * (np.array([.92, .83, .88]) if fire else np.array([.96, .99, 1.04]))
    silk = _jacquard("Silk jacquard", tint, fire)
    facing = _silk("Contrast satin", np.asarray(t.brocade.diffuse_color[:3])*.68)
    gold = _paint("Couched gold", (.94,.546,.137), .64, .30)
    straw = _paint("Silk floss", (1.,.777,.389), .4, .33)
    shadow = _paint("Antique gold", (.43,.146,.036), .62, .33)
    _robe(t, coat, silk, facing, gold, straw, shadow, fire)
    _panels(t, silk, facing, gold, straw, fire)
    _train(t, facing, gold, straw, fire)
