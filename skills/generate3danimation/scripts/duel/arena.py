"""The Court of the Moon. Build the duel stage once, before animating the camera."""
from math import cos, sin, tau
from random import Random

import bpy
import numpy as np
from mathutils import Vector


def _material(name, color, glow=0, metal=0, rough=.5):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    if glow:
        shader = nodes.new("ShaderNodeEmission")
        shader.inputs["Color"].default_value = mat.diffuse_color
        shader.inputs["Strength"].default_value = glow
        mat.node_tree.links.new(shader.outputs[0], nodes.get("Material Output").inputs[0])
        nodes.remove(nodes.get("Principled BSDF"))
        if hasattr(mat.cycles, "emission_sampling"):
            mat.cycles.emission_sampling = "NONE"
    else:
        shader = nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = mat.diffuse_color
        shader.inputs["Metallic"].default_value = metal
        shader.inputs["Roughness"].default_value = rough
    return mat


class _Batch:
    """Keep decorative geometry in a few meshes, even with hundreds of details."""
    def __init__(self):
        self.verts, self.faces, self.indices, self.mats = [], [], [], []

    def add(self, vertices, faces, material):
        if material not in self.mats:
            self.mats.append(material)
        index = self.mats.index(material)
        start = len(self.verts)
        self.verts.extend(vertices)
        for f in faces:
            self.faces.append(tuple(start + i for i in f))
            self.indices.append(index)

    def loft(self, rings, mat, caps=True):
        n = len(rings[0])
        faces = [(j+i, j+(i+1)%n, j+(i+1)%n+n, j+i+n)
                 for j in range(0, (len(rings)-1)*n, n) for i in range(n)]
        if caps:
            faces += [tuple(reversed(range(n))), tuple(range((len(rings)-1)*n, len(rings)*n))]
        self.add([p for ring in rings for p in ring], faces, mat)

    def column(self, x, y, z, h, r, mat, n=8, top=None):
        self.loft([[(x + radius*cos(tau*(i+.5)/n), y + radius*sin(tau*(i+.5)/n), a)
                    for i in range(n)] for a, radius in ((z, r), (z+h, r if top is None else top))], mat)

    def finish(self, name, scenery=False):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts, [], self.faces)
        for mat in self.mats:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set("material_index", self.indices)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        if scenery:
            obj.visible_shadow = obj.visible_diffuse = False
        return obj


def _sky():
    """Bake the sky gradient, moon and wind-streaked clouds into a packed texture."""
    rng = np.random.default_rng(730)
    w, h = 3072, 1024
    x = np.linspace(-1.7, 1.7, w, dtype=np.float32)[None, :]
    z = np.linspace(-.51, .64, h, dtype=np.float32)[:, None]

    def noise(nx, ny):
        # Smooth rectangular value noise, deliberately stretched along the wind.
        values = rng.random((ny+1, nx+1), dtype=np.float32)
        def axis(count, length):
            t = np.arange(length, dtype=np.float32) * (count / length)
            i = t.astype(np.int32)
            f = t - i.astype(np.float32)
            return i, f * f * (3 - 2 * f)
        i, fx = axis(nx, w)
        j, fy = axis(ny, h)
        mid = values[:, i]*(1-fx) + values[:, i+1]*fx
        return mid[j, :]*(1-fy[:, None]) + mid[j+1, :]*fy[:, None]

    color = np.empty((h, w, 4), dtype=np.float32)
    haze = np.exp(-np.maximum(z + .05, 0)*9)
    distance = np.hypot(x+.017, z-.102)
    halo = np.exp(-distance*13)
    cloud = sum(noise(15 * 2**i, 24 * 2**i) * gain
                for i, gain in enumerate((.52, .27, .13, .08)))
    veil = np.clip((cloud-.50)*3.5, 0, 1) * np.exp(-abs(z-.045)*7)
    moon = np.clip((.069 - distance)*950, 0, 1)
    lunar = .80 + .10*noise(150, 56) + .10*noise(360, 130)
    for i, (night, mist, glow, disc, wind) in enumerate((
        (.040, .29, .84, 1, .17), (.042, .46, .72, .884, .16), (.154, .54, .56, .65, .19),
    )):
        plane = night + haze*mist + halo*glow + veil*wind
        color[:, :, i] = plane*(1-moon) + moon*disc*lunar
    color[:, :, 3] = 1
    for _ in range(2450):
        col, row = rng.integers(w), rng.integers(h//2, h)
        if distance[row, col] > .085:
            color[row, col, :3] += rng.uniform(.13, .64)

    image = bpy.data.images.new("Moon and silken clouds", w, h, alpha=False)
    image.pixels.foreach_set(color.clip(0, 1).ravel())
    image.pack()
    sky = _material("Moonlight", (1, 1, 1), glow=2.4)
    texture = sky.node_tree.nodes.new("ShaderNodeTexImage")
    texture.image = image
    texture.extension = "EXTEND"
    sky.node_tree.links.new(texture.outputs[0], sky.node_tree.nodes.get("Emission").inputs[0])
    batch = _Batch()
    uv = []
    for i in range(160):
        for lo, hi in ((-1.8, -.51), (-.51, .64), (.64, 2.0)):
            coords = ((i, lo), (i+1, lo), (i+1, hi), (i, hi))
            batch.add([(108*sin(3.4*t/160-1.7), 108*cos(3.4*t/160-1.7), 1.4+108*s)
                       for t, s in coords], [(0, 1, 2, 3)], sky)
            uv.extend((t/160, (s+.51)/1.15) for t, s in coords)
    obj = batch.finish("Nightfall", scenery=True)
    obj.data.uv_layers.new(name="Sky").data.foreach_set("uv", np.asarray(uv, dtype=np.float32).ravel())


def _pagoda(batch, x, y, z, size, tiers, wall, roof, window):
    """Tapered galleries, an upturned eave on each tier and a slender finial."""
    for _ in range(tiers):
        batch.column(x, y, z, size*.54, size*.31, wall, n=4)
        batch.column(x, y, z+.15*size, .12*size, size*.32, window, n=4)
        for i in range(-2, 3):
            batch.column(x+size*i*.10, y-size*.226, z+.12*size, .24*size, size*.019, roof, n=4)
        rings = []
        for radius, elev, lip in ((.97, .39, .14), (1, .425, .14), (.58, .53, .04), (.33, .76, 0)):
            ring = []
            for i in range(16):
                t = tau*i/16
                k = max(abs(cos(t)), abs(sin(t)))
                r = size*radius*.59/k
                ring.append((x+r*cos(t), y+r*sin(t), z+size*(elev+lip*sin(2*t)**6)))
            rings.append(ring)
        batch.loft(rings, roof)
        z += .71*size
        size *= .86
    batch.column(x, y, z, .82*size, .085*size, roof, top=.006*size)
    batch.column(x, y, z+.21*size, .12*size, .122*size, roof)


def _pine(batch, x, y, z, size, mat):
    batch.column(x, y, z, size*.78, size*.055, mat, n=4, top=.006*size)
    for k in range(3):
        width = size*(.29-.066*k)
        batch.column(x, y, z+size*(.31+.179*k), size*.40, width, mat, n=6, top=.008*size)


def _mountains():
    """Layered 3D karst ridges with cool depth haze and sparse mountaintop shrines."""
    rng = Random(185)
    for layer, (distance, count, color, floor) in enumerate((
        (79, 49, (.053, .126, .212), -.22),
        (48, 36, (.021, .078, .148), -.18),
        (27, 31, (.009, .035, .065), -.18),
        (15, 22, (.004, .017, .037), -.2),
    )):
        batch = _Batch()
        cliff = _material(f"Blue ridge {layer}", color, glow=1)
        walls = _material(f"Watchtowers {layer}", tuple(c*.65 for c in color), glow=1)
        eaves = _material(f"Sloping roofs {layer}", tuple(c*.38 for c in color), glow=1)
        windows = _material(f"Temple fire {layer}", (1, .33, .075), glow=1.7)
        points = []
        for i in range(count):
            angle = 3.4*((i+rng.random()*.55)/count-.5)
            radius = distance*rng.uniform(.93, 1.11)
            top = rng.uniform(-.064, .134) - layer*.023
            if abs(angle) < .15:
                top = min(top, .005-layer*.025)
            tower = 0
            if layer == 2 and (i in (11, 19, 6, 24)):
                angle, top, tower = {11: (-.344, .022, 5), 19: (.382, -.023, 4),
                                     6: (-1.01, .021, 5), 24: (.936, .014, 3)}[i]
            width = rng.uniform(.045, .105) * distance
            points.append((radius*sin(angle), radius*cos(angle), 1.4 + top*distance, width, tower))

        for x, y, top, width, tower in points:
            base = distance*floor-3
            warp = rng.uniform(-.46, .46)
            ribs = [rng.uniform(.65, 1.22) for _ in range(14)]
            rings = []
            for u, scale in ((0, 2.3), (.37, 1.5), (.56, 1.02), (.69, .73), (.87, .62),
                             (.93, .54), (.967, .54), (1, .40 if tower else .25)):
                ring = []
                for j, rib in enumerate(ribs):
                    t = tau*j/len(ribs)
                    r = width*scale*rib*rng.uniform(.86, 1.1)
                    ring.append((x+r*cos(t)+width*warp*(1-u), y+r*sin(t),
                                 base+(top-base)*u+rng.uniform(-.095, .095)*width))
                rings.append(ring)
            batch.loft(rings, cliff)
            if tower:
                _pagoda(batch, x, y, top-.10, .044*distance, tower, walls, eaves, windows)
            grove = Random(round(y*262))
            for _ in range(5):
                dx = rng.uniform(-.32, .32)*width
                h = rng.uniform(.05, .21)*width
                for q in range(3 if layer > 0 else 1):
                    _pine(batch, x+dx+q*.05*width, y, top-.10*width,
                          h*grove.uniform(.48, .96)+.10*width, walls)
        obj = batch.finish(f"Misty summits {layer}", scenery=True)
        # Vary color down each rock face. The vertices below the horizon
        # blend into a common bank of haze, with slight facet variation.
        rock = obj.data.color_attributes.new(name="Haze", type="FLOAT_COLOR", domain="POINT")
        colors = []
        for x, y, z in batch.verts:
            blend = min(1, max(0, ((1.4-z)/distance + .030) * 7.7))**1.6
            grain = rng.uniform(.49, 1.16)
            colors.append([c*grain*(1-blend)+v*blend for c, v in zip(color, (.051, .129, .198))]+[1])
        rock.data.foreach_set("color", np.asarray(colors, np.float32).ravel())
        attr = cliff.node_tree.nodes.new("ShaderNodeVertexColor")
        attr.layer_name = "Haze"
        cliff.node_tree.links.new(attr.outputs[0], cliff.node_tree.nodes.get("Emission").inputs[0])


def _ring(batch, radius, width, mat, z=.002, count=144):
    points = [(r*cos(tau*i/count), r*sin(tau*i/count), z)
              for i in range(count) for r in (radius, radius+width)]
    batch.add(points, [(2*i, 2*i+1, 2*((i+1)%count)+1, 2*((i+1)%count))
                       for i in range(count)], mat)


def _platform():
    rng = Random(533)
    batch = _Batch()
    slate = _material("Honed midnight slate", (.065, .122, .165), rough=.42, metal=.21)
    edge = _material("Seams", (.009, .017, .029), metal=.19)
    brass = _material("Old brass", (.54, .252, .075), rough=.31, metal=.71)
    jade = _material("Jade inlay", (.07, .85, .78), glow=3)
    nodes = slate.node_tree.nodes
    links = slate.node_tree.links
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 29
    noise.inputs["Detail"].default_value = 4
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = .29
    ramp.color_ramp.elements[0].color = (.007, .014, .026, 1)
    ramp.color_ramp.elements[1].position = .71
    ramp.color_ramp.elements[1].color = (.037, .065, .094, 1)
    links.new(noise.outputs[0], ramp.inputs[0])
    links.new(ramp.outputs[0], nodes.get("Principled BSDF").inputs["Base Color"])

    batch.column(0, 0, -.42, .42, 4.62, slate, n=128)
    batch.column(0, 0, -.41, .15, 4.635, edge, n=128)
    batch.column(0, 0, -.22, .044, 4.646, brass, n=128)
    batch.column(0, 0, -.095, .021, 4.64, jade, n=128)
    batch.column(0, 0, -6.2, 5.78, 3.7, edge, n=48, top=4.55)
    for r0, r1, count in ((.72, 1.56, 10), (1.91, 2.67, 16), (2.67, 3.34, 22), (3.34, 4.31, 24)):
        _ring(batch, r0, .016, edge, z=.001)
        phase = rng.uniform(0, tau)
        for i in range(count):
            t = phase + tau*i/count
            batch.add([(r*cos(t)-k*sin(t), r*sin(t)+k*cos(t), .001)
                       for r, k in ((r0, -.008), (r1, -.008), (r1, .008), (r0, .008))],
                      [(0, 1, 2, 3)], edge)
    for r in (.45, .68, 1.49, 1.585, 1.9, 3.29, 4.22, 4.36, 4.52):
        _ring(batch, r, .026, brass)
    for r in (.71, 1.54, 1.865, 4.29, 4.48):
        _ring(batch, r, .011, jade)
    for i in range(64):
        t = i*tau/64
        def mark(coords, mat):
            batch.add([(r*cos(t)-k*sin(t), r*sin(t)+k*cos(t), .003) for r, k in coords],
                      [tuple(range(len(coords)))], mat)
        if i % 8 == 0:
            mark([(1.61, 0), (1.72, -.072), (1.85, 0), (1.72, .072)], jade)
            mark([(.11, 0), (.52, -.082), (1.18, 0), (.52, .082)], brass)
        else:
            for j in range(3):
                r = 1.65+j*.075
                if (i >> j) % 2:
                    mark([(r,-.049), (r+.028,-.049), (r+.028,.049), (r,.049)], brass)
                else:
                    for s in (-1, 1):
                        k = s*.033
                        mark([(r,k-.013), (r+.028,k-.013), (r+.028,k+.013), (r,k+.013)], brass)
        mark([(4.385, -.021), (4.47, 0), (4.385, .021)], jade if i%4==0 else brass)
    batch.finish("Court of the Moon")


def _light(name, kind, location, color, power, size, target=(0, 0, .9)):
    data = bpy.data.lights.new(name, kind)
    data.energy, data.color = power, color
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    if kind == "AREA":
        obj.rotation_euler = (Vector(target)-obj.location).to_track_quat("-Z", "Y").to_euler()
        data.shape = "DISK"
        data.size = size
    else:
        data.shadow_soft_size = size


def _lanterns():
    batch = _Batch()
    wood = _material("Lacquer", (.039, .019, .024))
    bronze = _material("Oxidized bronze", (.32, .145, .056), metal=.65)
    glow = _material("Waxed paper", (1, .26, .034), glow=5)
    for i in (-1, 1):
        for x, y, s in ((3.55*i, 2.68, .92), (4.36*i, .66, .72), (1.92*i, 4.02, .43)):
            for base, h, r, mat in ((0, .12, .33, wood), (.12, .05, .283, bronze),
                                    (.17, .10, .236, wood), (.27, .52, .092, wood),
                                    (.76, .072, .145, bronze), (.83, .099, .289, wood),
                                    (.929, .37, .221, glow), (1.31, .06, .265, wood)):
                batch.column(x, y, base*s, h*s, r*s, mat, n=6)
            for j in range(6):
                t = j*tau/6+tau/12
                batch.column(x+.225*s*cos(t), y+.225*s*sin(t), .9*s, .46*s, .021*s, wood, n=4)
            for k in (1, 1.22):
                batch.column(x, y, k*s, .021*s, .232*s, wood, n=6)
            for a in (0, tau/6, tau/3):
                for sign in (-1, 1):
                    dx, dy = sign*cos(a)*s, sign*sin(a)*s
                    batch.add([(x+dx*r, y+dy*r, s*z) for r, z in
                               ((.24, 1.35), (.44, 1.45), (.36, 1.35), (.24, 1.32))], [(0,1,2,3)], bronze)
            batch.column(x, y, 1.35*s, .095*s, .385*s, wood, n=6, top=.14*s)
            batch.column(x, y, 1.44*s, .156*s, .15*s, wood, n=6, top=.04*s)
            batch.column(x, y, 1.58*s, .10*s, .065*s, bronze, n=6, top=.013*s)
            if s > .8:
                _light("Lantern glow", "POINT", (x*.90, y-.12, 1.03*s), (1, .228, .048), 85, .43)
    batch.finish("Shrine lanterns")


def build():
    """Create the set around world origin. Fighters, cameras and animation are independent."""
    scene = bpy.context.scene
    if scene.view_settings.view_transform == "AgX":
        scene.view_settings.look = "AgX - Medium High Contrast"
    scene.world = bpy.data.worlds.new("Twilight")
    scene.world.color = (.065, .099, .17)
    _sky()
    _mountains()
    _platform()
    _lanterns()
    _light("Cool key", "AREA", (-3.8, -4.3, 5.2), (.78, .886, 1), 585, 4.2)
    _light("Apricot fill", "AREA", (4.4, -2.6, 3.2), (1, .53, .35), 330, 3.1)
    _light("Moon rim", "AREA", (.4, 3.4, 4.6), (.32, .81, 1), 710, 2.5)
    bpy.context.view_layer.update()
