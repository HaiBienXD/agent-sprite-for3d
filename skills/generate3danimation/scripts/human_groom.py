"""Brush a skinned, UV-mapped hair mesh around an existing portrait.

All guide positions are in the same measured units as the crown and earrings.
A closed foundation, overlapping locks and individual tapered flyaways share
one mesh so all three levels of detail survive a normal glTF export.
"""
from math import cos, pi, sin, tau

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

from human_face import _smooth
from human_hair import _spline, _unit


def controls(settings):
    defaults = dict(part=0., volume=1., length=1., wave=1., seed=17, strands=20)
    if not isinstance(settings, dict) or settings.keys() - defaults.keys():
        raise ValueError("Use groom with part, volume, length, wave, seed and strands")
    opts = {**defaults, **settings}
    for key, lo, hi in (("part", -.45, .45), ("volume", .8, 1.2),
                        ("length", .6, 1.25), ("wave", .1, 1.55)):
        if type(opts[key]) not in (float, int) or not lo <= opts[key] <= hi:
            raise ValueError(f"Use groom.{key} from {lo} to {hi}")
    if type(opts["seed"]) is not int or not 0 <= opts["seed"] <= 65535:
        raise ValueError("Use an integer groom.seed between 0 and 65535")
    if type(opts["strands"]) is not int or not 0 <= opts["strands"] <= 48:
        raise ValueError("Use an integer groom.strands between 0 and 48")
    return opts


def _map(name, pixels, linear=False):
    height, width = pixels.shape[:2]
    image = bpy.data.images.new(name+".png", width, height, alpha=False)
    if linear:
        image.colorspace_settings.name = "Non-Color"
    else:
        pixels = np.where(pixels <= .0031308, 12.92*pixels, 1.055*pixels**(1/2.4)-.055)
    rgba = np.ones((height, width, 4), dtype=np.float32)
    rgba[:, :, :3] = pixels.clip(0, 1)
    image.pixels.foreach_set(rgba.ravel())
    image.update()
    image.pack()
    return image


def _fiber_material(rgb, rng):
    """Bake a seamless cross-strand color and tangent-normal atlas."""
    h, w = 512, 1024
    t, u = np.ogrid[0:1:complex(0, h), :w]
    # A subtle, slow drift keeps adjacent fine strands in the same locks.
    waves = u + 1.6*np.sin(3*t+4*tau*u/w) + .65*np.cos(8*t-13*tau*u/w)
    def noise(n):
        v = waves*n/w
        j = np.floor(v).astype(int)
        colors = rng.normal(0., 1., n)
        return colors[j % n] + (colors[(j+1) % n]-colors[j % n])*_smooth(v-j)
    tuft, grain, fine = noise(16), noise(173), noise(513)
    bright = float(np.mean(rgb)) > .18
    pattern = .17*tuft + .38*grain + .37*fine
    shade = np.clip(1. + pattern, .24, 1.82)
    falloff = .56 + .36*_smooth(t/.28) - .18*_smooth((t-.75)/.25)
    color = np.asarray(rgb)*(shade*falloff)[:, :, None]
    # Draw a little cool color into the shadows of pale hair.
    if bright:
        color *= 1 - (1-shade.clip(0, 1))[:, :, None]*[.24, .15, .02]
    relief = .36*tuft + .28*grain + .12*fine
    dx = np.roll(relief, -1, axis=1)-np.roll(relief, 1, axis=1)
    normal = _unit(np.stack((-.38*dx, -.13*np.gradient(relief, axis=0),
                             np.ones_like(dx)), axis=2))
    mat = bpy.data.materials.new("Combed hair")
    mat.diffuse_color = (*rgb, 1.)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = .43 if bright else .46
    for key, value in (("Anisotropic IOR Level", .62), ("Anisotropic", .62),
                       ("Anisotropic Rotation", .25), ("Specular IOR Level", .31)):
        if key in shader.inputs:
            shader.inputs[key].default_value = value
    albedo = nodes.new("ShaderNodeTexImage")
    albedo.location = (-650, 210)
    albedo.image = _map("Fiber pigment", color)
    links.new(albedo.outputs["Color"], shader.inputs["Base Color"])
    texture = nodes.new("ShaderNodeTexImage")
    texture.location = (-650, -160)
    texture.image = _map("Fiber direction", .5+.5*normal, True)
    relief = nodes.new("ShaderNodeNormalMap")
    relief.location = (-290, -170)
    links.new(texture.outputs["Color"], relief.inputs["Color"])
    links.new(relief.outputs["Normal"], shader.inputs["Normal"])
    nodes.active = albedo
    return mat


def _frame(path, start):
    """Parallel transport keeps a lock from flipping at a ponytail crest."""
    tangents = _unit(np.gradient(path, axis=0))
    width = np.empty_like(path)
    direction = np.asarray(start, dtype=float)
    for i, tangent in enumerate(tangents):
        axis = direction - tangent*np.dot(direction, tangent)
        if np.dot(axis, axis) < 1e-6:
            axis = np.eye(3)[np.argmin(abs(tangent))]
            axis -= tangent*np.dot(axis, tangent)
        direction = width[i] = _unit(axis)
    return width, np.cross(tangents, width)


class Groom:
    def __init__(self, options):
        self.opts = options
        self.rng = np.random.default_rng(options["seed"])
        self.points, self.faces, self.uv = [], [], []
        self.sections = {}
        self.region, self.chain = "Roots", ""
        self.weights = []
        self.guides = []

    def surface(self, grid, repeat, *, close=True):
        """Wrap per-corner UVs without a split down the mesh."""
        m, n = grid.shape[:2]
        self.sections.setdefault(self.region, []).append((len(self.weights), m*n))
        offset = len(self.weights)
        if n > 3:
            self.guides.append((offset, m, n))
        self.points.append(grid.reshape(-1, 3))
        self.weights.extend([self.chain]*(m*n))
        i = np.arange((m-1)*n)
        j = i+1-n*(i % n == n-1)
        self.faces.extend((offset+np.column_stack((i, j, j+n, i+n))).tolist())
        u0 = self.rng.random()
        u = u0 + repeat*(i % n)/n
        v = .009 + .982*(i//n)/(m-1)
        quad = np.stack((u, v), 1)[:, None, :] + np.array(
            [(0, 0), (repeat/n, 0), (repeat/n, .982/(m-1)), (0, .982/(m-1))])
        self.uv.append(quad.reshape(-1, 2))
        if close:
            ring = np.arange(n)
            a = tau*ring/n
            for row, order in ((0, ring[::-1]), (m-1, ring)):
                self.faces.append((offset+row*n+order).tolist())
                self.uv.append(.5+.14*np.stack((np.cos(a[order]), np.sin(a[order])), 1))

    def hair(self, path, width, seed_axis=(1, 0, 0)):
        """Fine physical fibers. Taper the tip to a fraction of a millimeter."""
        x, y = _frame(path, seed_axis)
        theta = np.arange(3)[:, None]*tau/3
        cross = x[:, None]*np.cos(theta) + y[:, None]*np.sin(theta)
        t = np.linspace(0, 1, len(path))
        radius = width*(.07+.93*np.sin(pi*t)**.49)
        self.surface(path[:, None] + cross*radius[:, None, None], .008)

    def lock(self, path, *, axis=(1, 0, 0), depth=.45, twist=0., sides=14,
             wisps=0, lift=.052, steps=4):
        curve = _spline(path, steps)
        p = curve[:, :3]
        r = np.maximum(curve[:, 3], .002)*self.opts["volume"]
        x, y = _frame(p, axis)
        t = np.linspace(0, 1, len(p))
        angle = (twist*_smooth(t))[:, None]
        x, y = x*np.cos(angle)+y*np.sin(angle), y*np.cos(angle)-x*np.sin(angle)
        u = np.arange(sides)[None, :, None]*(tau/sides)
        across = np.cos(u)*x[:, None]
        out = np.sin(u)*y[:, None]*depth
        groove = 1 + .023*np.sin(5*u+3*t[:, None, None]) + .013*np.sin(8*u-t[:, None, None])
        grid = p[:, None] + (across+out)*r[:, None, None]*groove
        self.surface(grid, max(.018, 1.55*r.mean()))
        for k in range(wisps):
            a = tau*(k+self.rng.random())/wisps
            phase = self.rng.uniform(0, tau)
            theta = a + .21*np.sin(4*t+phase)
            halo = lift*self.rng.uniform(.28, 1.48)*np.sin(pi*t)**.82
            halo *= 1+.45*np.sin(8*t+phase)
            strand = (p + x*((r+halo)*np.cos(theta))[:, None]
                      + y*((r*depth+halo)*np.sin(theta))[:, None])
            self.hair(strand, self.rng.uniform(.0031, .0062), axis)


def _cap(g, portrait, origin, unit):
    """Measure the artist's forehead and temples with horizontal mesh rays."""
    verts = np.empty(len(portrait.data.vertices)*3, dtype=np.float32)
    portrait.data.vertices.foreach_get("co", verts)
    vertices = (verts.reshape(-1, 3)-origin)/unit
    surface = BVHTree.FromPolygons(vertices.tolist(), [p.vertices[:] for p in portrait.data.polygons])
    u = np.arange(192)*tau/192
    a = np.minimum(u, tau-u)
    z = np.interp(a, [0,.21,.39,.64,.87,1.13,1.29,1.56,1.85,2.16,2.51,pi],
                  [1.89,2.01,1.99,1.78,1.55,.99,.71,.76,.40,-.98,-1.58,-1.92])
    z += .029*np.sin(17*u+1.6*np.sin(4*u))+.013*np.cos(43*u)
    bottom = np.column_stack((np.sin(u)*2.04, -np.cos(u)*2.44-.24, z))
    for i, angle in enumerate(u):
        v = np.array([sin(angle), -cos(angle), 0.])
        center = np.array([0, -.24, z[i]])
        hit = surface.ray_cast(center+v*5., -v, 5.)[0]
        if hit is not None:
            bottom[i] = hit
    # The arcs comb away from a small part. Their lower rim starts just
    # inside the skin, so baby hairs are visible before the solid volume.
    t = np.linspace(0, 1, 33)[:, None]
    turn = u + .60*np.sin(u)*(1-(1-t)**5)
    turn += .044*np.sin(4*u+1.7*t)*np.sin(pi*t)
    phi = (1-t)*np.arccos(np.clip((z-.62)/2.61, -.997, .997))
    root = np.stack((np.sin(turn)*np.sin(phi)*2.11,
                     -np.cos(turn)*np.sin(phi)*2.47-.24,
                     .62+2.61*np.cos(phi)), axis=2)
    crown = bottom[None]+(root-root[0])
    blend = _smooth(t/.45)[:, :, None]
    grid = crown*(1-blend)+root*blend
    normal = _unit(root-[0., -.24, .62])
    ripple = np.sin(22*u+1.6*np.sin(5*u)+1.2*t)
    height = -.045 + g.opts["volume"]*_smooth(t/.33)*(.48+.034*ripple+.025*np.sin(9*u))
    grid += normal*height[:, :, None]
    grid[:, :, 1] += .31*t**2
    # Leave a tiny top ring and close it under the knot.
    grid[-1] = grid[-1].mean(axis=0) + .06*(grid[-2]-grid[-2].mean(axis=0))
    g.surface(grid, 6)
    for idx in range(0, len(u), 2):
        count = 14 if a[idx] < 1.5 else 19
        path = grid[:count, idx].copy()
        out = normal[:count, idx]
        k = np.linspace(0, 1, count)
        path += out*(g.rng.uniform(.016,.086)*np.sin(pi*k))[:, None]
        path[:, 2] -= g.rng.uniform(.02,.123)*(1-k)**2
        path[0] -= out[0]*.07
        path[-1] -= out[-1]*.055
        g.hair(path, g.rng.uniform(.0032,.006))


def _part(g, high, short):
    """Stagger layers from the exposed center part toward the temples."""
    g.region = "Forelocks"
    shift = g.opts["part"]
    for side in (-1, 1):
        start = side*shift
        def sweep(path, **kw):
            g.lock([(x*side, y, z, w) for x, y, z, w in path], **kw)
        # A raised, narrow brow root fans up and back, outside the eyes.
        for i in range(4):
            h = i/3
            d = .12*side*shift
            sweep([(start,-2.39+.35*h,1.86+.43*h,.014),
                   (.23+start,-2.65+.38*h,2.15+.51*h,.105+.06*h),
                   (.69+start*.85,-2.82+.52*h,2.35+.55*h,.223),
                   (1.23+start*.55,-2.65+.55*h,2.26+.52*h+d,.274),
                   (1.67+start*.35,-2.26+.46*h,1.93+.52*h+d,.276),
                   (1.99,-1.78+.38*h,1.33+.58*h,.239),
                   (2.20,-1.17+.36*h,1.02+.75*h,.212),
                   (2.35,-.42+.33*h,.87+.89*h,.165),
                   (2.34,.65,1.13+.76*h,.081),
                   (1.83,1.01,1.83+.61*h,.007)],
                  axis=(0,0,1), depth=.58, twist=-.57*side, sides=18, wisps=5, lift=.06)
        # Soft overlapping arcs break the boundary between fringe and scalp.
        for i in range(5):
            h = i/4
            sweep([(.57+h*.81,-2.47+h*.43,2.37-.21*h,.018),
                   (1.26+.49*h,-2.29+.37*h,2.51-.47*h,.094),
                   (1.85+.24*h,-1.81+.08*h,2.27-.89*h,.145),
                   (2.20+.08*h,-1.02,2.02-1.04*h,.188),
                   (2.35+.04*h,-.07,1.92-1.04*h,.184),
                   (2.21,1.01,1.97-.82*h,.161),
                   (1.59,1.86,2.37-.43*h,.1),
                   (.61,1.87,3.29,.005)],
                  axis=(0,0,1), depth=.6, twist=side*.19, sides=10, wisps=2)
        # Graduated hairs at the hairline meet the forehead at different
        # heights, instead of ending along a single painted edge.
        for i in range(52):
            h = g.rng.random()
            r = g.rng.uniform(-.12, .06)
            knots = [(start+.62*h,-2.46,1.76+.21*h+r),
                     (start+.19+.45*h,-2.71,2.09+.13*h+r),
                     (start*.8+.73+.17*h,-2.87+r,2.28+.34*h),
                     (1.22+.14*h,-2.76+r,2.13+.35*h),
                     (1.67+.06*h,-2.45+r,1.71+.48*h),
                     (2.03,-1.87+r,1.32+.36*h),
                     (2.18,-1.38,.93+.38*h)]
            line = _spline(knots, 3)
            line[:,0] *= side
            g.hair(line, g.rng.uniform(.0023,.0053))
        # Thin, lifted hairs interrupt the otherwise uniform crest of the part.
        for i in range(27):
            h = g.rng.uniform(.0,.85)
            lift = g.rng.uniform(.02,.17)
            d = g.rng.uniform(-.065,.065)
            crest = _spline([(start,-2.44+.19*h,1.82+.33*h+d),
                             (.21+start,-2.69+.21*h-lift,2.10+.42*h+d),
                             (.68+start,-2.91+.35*h-lift,2.39+.51*h+lift),
                             (1.19,-2.81+.32*h-lift,2.32+.48*h+d+lift),
                             (1.63,-2.40+.36*h-lift,1.95+.45*h+lift),
                             (2.04,-1.73+.28*h,1.41+.50*h),
                             (2.17,-1.06,1.19+.5*h)], 4)
            crest[:, 0] *= side
            g.hair(crest, g.rng.uniform(.0021,.0039))
        if short:
            continue
        # Two different lengths leave the cheek, pendant and brow visible.
        curl = .13*side*g.opts["wave"]
        end = (-2.32 if high else -3.92) + .42*side
        trail = [(1.04,-2.43,2.16,.035),(1.40,-2.54,1.95,.098),
                 (1.68,-2.52,1.32,.101),(1.87,-2.37,.62,.087),
                 (1.93,-2.13,-.20,.066),(1.85,-2.01,-.92,.045),
                 (1.72+curl,-2.04,end*.67,.031),(1.72-curl,-1.94,end*.89,.014),
                 (1.89-curl,-1.74,end,.002)]
        sweep(trail, axis=(1,0,0), depth=.43, twist=side*.53, sides=12, wisps=6, lift=.096)
        # Loose ends at the cheek can separate from the main lock. Vary
        # their actual cut lengths as well as the amount of curl.
        line = _spline([pt[:3] for pt in trail], 3)
        t = np.linspace(0, 1, len(line))
        for k in range(46):
            phase = g.rng.uniform(0, tau)
            strand = line.copy()
            strand[:,0] += (.11*np.sin(phase+4*t)+.041*np.sin(phase*5+8*t))*t**.56
            strand[:,0] += g.rng.uniform(-.22,.36)*np.sin(t*pi*.71)
            strand[:,0] *= side
            strand[:,1] += g.rng.uniform(-.19,.28)*np.sin(t*pi*.84)
            strand[:,2] += g.rng.uniform(-.38,.85 if high else 1.03)*t**2
            g.hair(strand, g.rng.uniform(.0022,.0047))
        sweep([(1.64,-2.10,1.53,.045),(1.96,-1.97,1.10,.059),
               (2.03,-1.71,.44,.039),(2.02,-1.59,-.27,.024),
               (1.82,-1.59,-1.03,.021),(1.93,-1.62,-1.74,.002)],
              axis=(1,0,0), depth=.61, twist=-side*.83, sides=8, wisps=8, lift=.105)
        sweep([(2.12,-1.05,1.13,.06),(2.22,-.82,.65,.096),
               (2.09,-.86,.01,.057),(2.07,-.99,-.54,.042),
               (2.07,-1.22,-.93,.018),(2.17,-1.35,-1.39,.002)],
              depth=.53, twist=side*.92, sides=10, wisps=4)


def _chignon(g, high):
    """Fold two offset coils through the open band of the headdress."""
    g.region = "Knot"
    u = np.arange(88)[None, :]*tau/88
    v = np.linspace(-1.54, 1.54, 22)[:, None]
    angle = u + .64*v+.18*np.sin(2*u+v)
    w = (1+.037*np.sin(9*u+.83*v)+.007*np.cos(23*u-2*v))*np.cos(v)
    core = np.stack((1.88*w*np.sin(angle),
                     .22-1.63*w*np.cos(angle),
                     4.45+1.27*np.sin(v)+.075*np.cos(angle)*w), axis=2)
    g.surface(core, 5.)
    for i in range(7):
        turn = i*tau/7
        arc = []
        for j in range(10):
            t = j/9
            a = turn+1.69*t+.08*sin(pi*t*2+turn)
            d = sin(pi*t)
            radial = (1-(2*t-1)**2)**.48
            height = 3.43 + 2.30*t+.12*d*cos(turn+t*pi)
            arc.append((1.64*radial*sin(a), .23-1.50*radial*cos(a),
                        height, .043+.47*d))
        g.lock(arc, axis=(cos(turn),sin(turn),0), depth=.58,
               sides=15, twist=.74, wisps=3)
    # A crossing wrap with its ends buried under the opposite side.
    for i in range(3):
        g.lock([(-1.15,.42,4.4,.075),(-1.52,-.47,4.68,.24),
                (-1.06,-1.02,5.03+.18*i,.29),
                (-.14,-1.24+.27*i,5.29+.18*i,.266),
                (.91,-1.08+.22*i,5.41+.14*i,.29),
                (1.58,-.49,5.05+.14*i,.226),
                (1.74,.32,4.59,.171),(1.22,.88,4.32,.014)],
               axis=(0,0,1), twist=.87, depth=.62, sides=14, wisps=3)
    if high:
        # Gather the hair up the occiput and turn it into the tie.
        for i in range(-6, 7):
            f = i/6
            s = f*f
            g.lock([(1.3*f,1.05-.66*s,-1.57+.89*s,.07),
                    (1.65*f,1.53-.62*s,-1.06+1.14*s,.225),
                    (2.08*f,2.32-1.1*s,.07+.62*s,.33),
                    (2.21*f,2.86-1.4*s,1.15+.45*s,.347),
                    (1.92*f,2.58-.97*s,2.25+.17*s,.335),
                    (1.21*f,1.94-.46*s,3.08,.289),
                    (.37*f,1.13,4.35,.04)],
                   depth=.59, twist=.71*f, wisps=3, sides=12)


def _lengths(g, high, loose=False):
    """Stagger long locks along a fan or a single tied crest."""
    g.region = "Lengths"
    length, wave = g.opts["length"], g.opts["wave"]
    for layer, count in enumerate((9, 8, 7)):
        for i, f in enumerate(np.linspace(-1, 1, count)):
            g.chain = "L" if f > .34 else "R" if f < -.34 else "C"
            jitter = g.rng.uniform(-1, 1)
            bend = sin(4.32*i+layer*1.17)*wave
            twist = .63*cos(i*5.13+layer)
            if high:
                x = 1.08*f
                cut = 2.37*f+1.91*jitter+layer*.56
                tail = [
                    (.29*f,.64,4.61,.12),(.49*f,1.62,4.94,.32),
                    (.76*f-.16,2.44,5.08+.12*bend,.35),
                    (x-.51,3.45,4.82+.24*bend,.38),
                    (1.18*x-1.31,4.41,3.89+.38*bend,.43),
                    (1.32*x-2.26,4.76,2.44+.51*bend,.41),
                    (1.55*x-2.91,4.88,.47+.53*bend,.455),
                    (1.69*x-3.32,5.21,-1.66+.45*bend,.41),
                    (1.79*x-3.64-.17*bend,5.60,-4.21+.37*bend,.469),
                    (1.86*x-3.54-.31*bend,5.91,-6.76+.33*cut,.44),
                    (1.68*x-2.92-.59*bend,6.62,-9.31+.54*cut,.378),
                    (1.91*x-2.96-.69*bend,7.52,-11.96+.68*cut,.324),
                    (1.88*x-3.61-.96*bend,8.55,-14.21+.82*cut,.205),
                    (2.06*x-4.36-.95*bend,9.13,-15.48+.93*cut,.083),
                    (2.22*x-5.16-.82*bend,9.37,-16.91+cut,.003)]
            else:
                edge = f*f
                cut = 3.6*edge+1.49*jitter+1.24*layer
                tail = [
                    (.76*f,.68,3.57,.11),
                    (1.6*f,1.98-.71*edge,3.16,.37),
                    (2.32*f,2.77-1.12*edge,2.19,.51),
                    (2.71*f,3.04-1.51*edge,1.12,.56),
                    (2.91*f,3.25-1.61*edge,-.54,.52),
                    (3.11*f+.18*bend,3.67-1.17*edge,-2.34,.55),
                    (3.29*f+.42*bend,3.94-.65*edge,-4.21,.549),
                    (3.62*f+.71+.36*bend,4.56+.13*edge,-6.45+.22*cut,.57),
                    (3.66*f+.99+.25*bend,4.98+.39*edge,-8.62+.33*cut,.55),
                    (3.54*f+.72+.51*bend,5.88+.43*edge,-10.86+.48*cut,.507),
                    (3.31*f-.06+.63*bend,6.69+.17*edge,-13.02+.59*cut,.439),
                    (3.53*f-.13+.82*bend,7.31,-15.5+.73*cut,.352),
                    (3.89*f+.47+.86*bend,8.23,-17.41+.9*cut,.196),
                    (4.12*f+1.34+.85*bend,8.63,-18.35+.98*cut,.081),
                    (4.06*f+2.21+.98*bend,8.76,-19.25+cut,.002)]
            guide = []
            for j, (x, y, z, w) in enumerate(tail):
                p = j/(len(tail)-1)
                spread = sin(min(1.,p*2.9)*pi/2)
                x += (.28*jitter+.37*(layer-1)*bend)*spread
                y += ((layer-1)*.43+.33*jitter)*spread
                if high:
                    z += (layer-1)*.27*sin(pi*min(1.,p*2.5))
                if loose:
                    z = min(2.94, z)
                if z < -2.:
                    z = -2. + (z+2.)*length
                guide.append((x,y,z,w*(1.-.153*layer)))
            g.lock(guide, depth=.57, twist=twist+.54*bend,
                   sides=14, wisps=4, lift=.139+.096*layer, steps=3)
    for s in (-1, 1):
        g.chain = "L" if s>0 else "R"
        for i in range(3):
            k = i*.29
            if high:
                # Independent slender overlocks bridge the ponytail crest.
                path = [(.34*s,1.1,4.55,.09),(.73*s-.33,2.15,5.56-k*.38,.15),
                        (1.26*s-.97,3.47,5.04+k,.168),
                        (1.86*s-1.85,3.8+k,3.86+k*.7,.142),
                        (2.07*s-2.48,4.4+k,1.62+k,.167),
                        (2.28*s-3.08,4.62+k,-.81+.4*i,.157),
                        (2.44*s-3.51,5.16+k,-3.33+.7*i,.089),
                        (1.99*s-3.71,5.77+k,-5.33+.64*i,.026),
                        (1.66*s-3.36,5.97,-6.9+.89*i,.003)]
            else:
                path = [(1.49*s,1.1,2.53,.06),(2.12*s,.83+k,1.91,.199),
                        ((2.47+.37*k)*s,.81+k,.85,.235),
                        ((2.57+.5*k)*s,.54+k,-.49,.22),
                        ((2.69+.73*k)*s,1.03+k,-1.61,.18),
                        ((2.73+k)*s,2.32+k,-3.11,.229),
                        ((3.13+k)*s,3.74+k,-4.23,.246),
                        ((3.6+k)*s,4.14+k,-5.64,.264),
                        ((3.31+k)*s,4.97+k,-7.8+k,.189),
                        ((2.87+.6*k)*s,5.66,-9.61+.66*i,.113),
                        ((3.08+k)*s,5.77,-11.47+.96*i,.017),
                        ((3.62+k)*s,5.89,-12.51+.94*i,.003)]
            path = [(x,y,z if z>-2 else -2+(z+2)*length,w) for x,y,z,w in path]
            g.lock(path, twist=s*(.61+k), depth=.54, sides=12, wisps=5, lift=.093)


def _bind(g, obj, rig, xyz, origin, unit, drape):
    """Mount side chains behind the ears or just below the tie.

    Center lengths use the existing silk pivots. The two additional chains
    share the same orientation, with separate pivots for their moving tips.
    """
    rig["groom_motion"] = drape
    which = np.asarray(g.weights)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        bones = rig.data.edit_bones
        for key in ("L", "R"):
            section = xyz[which == key]
            top = origin[2]+unit*(.76 if drape=="ponytail" else -.13)
            end = float(section[:,2].min())
            hinge = top+.49*(end-top)
            def at(z):
                distances = np.abs(section[:, 2]-z)
                return section[distances <= max(unit, distances.min())].mean(axis=0)
            pivot, center = at(top), at(hinge)
            for name, parent, start, z, last in (
                    ("Hair."+key, "Head", pivot, top, hinge),
                    ("HairTip."+key, "Hair."+key, center, hinge, end)):
                bone = bones.new(name)
                bone.parent = bones[parent]
                bone.head = (*start[:2], z)
                bone.tail = (*start[:2], last)
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")

    # Adjacent fibers follow the same height field. Use a broad transition
    # between segments so posing a lock never opens seams along its width.
    base = rig.data.bones["Head"].tail_local.z
    waist = rig.data.bones["Pelvis"].head_local.z
    hub = base-.24*(base-rig.data.bones["Head"].head_local.z)
    hinge = hub-(base-waist)*.87*.47
    head = obj.vertex_groups.new(name="Head")
    head.add(np.flatnonzero(which == "").tolist(), 1., "REPLACE")
    for key in ("C", "L", "R"):
        suffix = "" if key == "C" else "."+key
        ids = np.flatnonzero(which == key)
        z = xyz[ids,2]
        mid = hinge if not suffix else rig.data.bones["HairTip"+suffix].head_local.z
        flow = np.rint(64*_smooth((origin[2]+unit*.65-z)/(unit*5.5))).astype(int)
        tip = np.minimum(flow, np.rint(64*_smooth(.5+(mid-z)/(unit*6))).astype(int))
        for group, levels in ((head, 64-flow), (obj.vertex_groups.new(name="Hair"+suffix), flow-tip),
                              (obj.vertex_groups.new(name="HairTip"+suffix), tip)):
            for level in np.unique(levels[levels>0]):
                group.add(ids[levels==level].tolist(), float(level)/64, "REPLACE")


def build(rig, fit, color, style, drape, animate, options):
    cx, eye, unit = fit[:3]
    origin = np.array((cx, 0., eye))
    portrait = next(o for o in bpy.context.scene.objects
                    if o.type == "MESH" and o.name.startswith("Portrait") and o.find_armature() == rig)
    g = Groom(options)
    high = drape == "ponytail"
    _cap(g, portrait, origin, unit)
    _part(g, high, style == "short")
    if style == "bun":
        _chignon(g, high)
    if drape or style == "loose":
        _lengths(g, high, style == "loose")

    xyz = np.vstack(g.points)*unit + origin
    mesh = bpy.data.meshes.new("Hair")
    mesh.from_pydata(xyz.tolist(), [], g.faces)
    mesh.update()
    mesh.polygons.foreach_set("use_smooth", [True]*len(g.faces))
    layer = mesh.uv_layers.new(name="Comb")
    layer.data.foreach_set("uv", np.vstack(g.uv).astype(np.float32).ravel())
    mesh.materials.append(_fiber_material(color, g.rng))
    obj = bpy.data.objects.new("Hair", mesh)
    bpy.context.scene.collection.objects.link(obj)
    if animate and (drape or style == "loose"):
        _bind(g, obj, rig, xyz, origin, unit, drape or "cascade")
    else:
        obj.vertex_groups.new(name="Head").add(list(range(len(xyz))), 1., "REPLACE")
    for label, spans in g.sections.items():
        group = obj.vertex_groups.new(name="Select "+label)
        group.add([i for start, n in spans for i in range(start, start+n)], 1., "REPLACE")
    obj.modifiers.new("Skin", "ARMATURE").object = rig
    count = options.get("strands", 20)
    if count and bpy.app.version >= (4, 0, 0):
        from human_strands import comb
        comb(obj, g.guides, color, unit, count, options["seed"])
    return obj
