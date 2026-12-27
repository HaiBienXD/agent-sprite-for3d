"""Jian trails, protective seals, impact sparks and a summoned sword array."""
from math import cos, pi, sin, tau
from random import Random

import bpy
from mathutils import Vector

from .choreography import HITS


def light_material(name, color, strength):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    light = nodes.new("ShaderNodeEmission")
    light.inputs[0].default_value = (*color, 1)
    light.inputs[1].default_value = strength
    mat.node_tree.links.new(light.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs[0])
    # Separate point flashes illuminate the duellists. Sampling hundreds of
    # subpixel emissive streaks as area lights adds distracting fireflies.
    if hasattr(mat.cycles, "emission_sampling"):
        mat.cycles.emission_sampling = "NONE"
    return mat


def animate(obj, field, keys):
    for frame, value in keys:
        setattr(obj, field, value)
        obj.keyframe_insert(field, frame=frame)


def size(obj, *keys):
    animate(obj, "scale", [(f, (s,)*3) for f, s in keys])


def draw(name, paths, material, width):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 1
    curve.bevel_depth = width
    curve.bevel_resolution = 1
    curve.materials.append(material)
    for path in paths:
        spline = curve.splines.new("POLY")
        spline.points.add(len(path)-1)
        for i, p in enumerate(path):
            spline.points[i].co = (*p[:3], 1)
            spline.points[i].radius = p[3] if len(p) == 4 else 1
    obj = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def flash(loc, f, color, power):
    data = bpy.data.lights.new("Flash", "POINT")
    data.color = color
    data.shadow_soft_size = .42
    ob = bpy.data.objects.new(data.name, data)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    animate(data, "energy", [(f-2, 0), (f, power), (f+1, power*.4), (f+5, 0)])


def circle(radius, n=96, phase=0):
    return [(0, radius*cos(tau*i/n+phase), radius*sin(tau*i/n+phase)) for i in range(n+1)]


def mandala(point, begin, end, mat, angle, turn):
    paths = [circle(r) for r in (.54, .59, .91, .96, 1)]
    paths.extend([circle(.91, 3, phase) for phase in (0, pi/3)])
    for k in range(32):
        a = k*tau/32
        def mark(r, offset=0):
            return (0, r*cos(a+offset), r*sin(a+offset))
        if k % 4 == 0:
            paths.append([mark(.62), mark(.81,-.10), mark(1.08), mark(.81,.10), mark(.62)])
        else:
            paths.append([mark(.84), mark(.89)])
    seal = draw("Celestial seal", paths, mat, .0052)
    seal.location = point
    animate(seal, "rotation_euler", [(begin, (0, 0, angle)), (end, (turn, 0, angle))])
    size(seal, (begin-1, 0), (begin+8, 1.13), (begin+14, 1.0), (end-3, 1), (end, 0))


def burst(rng, loc, frame, radius, gold, white):
    for i, mat in enumerate([white, gold]):
        paths = []
        for _ in range(23):
            t = rng.uniform(0, tau)
            direction = Vector((cos(t), rng.uniform(-.7, .7), sin(t)))
            length = radius*rng.uniform(.25, 1.3)
            paths.append([(*direction*length*s, w) for s, w in ((.47, .01), (.78, 1), (1, .03))])
        sparks = draw("Steel sparks", paths, mat, .007 if i else .004)
        sparks.location = loc
        size(sparks, (frame-1, 0), (frame, .27), (frame+3+i, .88), (frame+7+i, 1.2))
        animate(sparks.data, "bevel_depth", [(frame, .012), (frame+2, .008), (frame+7+i, 0)])
        animate(sparks, "hide_render", [(frame-1, True), (frame, False), (frame+7+i, True)])
    flash(loc, frame, (1, .52, .15), 290*radius)


def traces(samples, material):
    # Keep each arc visible for precisely one frame, following the actual blade.
    for f, (base, tip) in samples.items():
        line = [[base.lerp(tip, .14), tip]]
        if f > 3 and (samples[f-1][1]-tip).length > .14:
            for fraction in (1, .91):
                path = []
                for k in (2, 1):
                    a, b = samples[f-k]
                    c, d = samples[f-k+1]
                    for j in range(5):
                        t = j/5
                        direction = (b-a).lerp(d-c, t).normalized()
                        point = a.lerp(c,t) + direction * (1.12*fraction)
                        path.append((*point, .82*(1-(k-t)/2)**.72))
                path.append((*base.lerp(tip, fraction), .84))
                line.append(path)
        obj = draw("Sword light", line, material, .009)
        animate(obj, "hide_render", [(f-1, True), (f, False), (f+1, True)])
        animate(obj, "hide_viewport", [(f-1, True), (f, False), (f+1, True)])


def flying_swords(teal, white):
    # Blades are drawn along -X with a double edge, guard, hilt and tassel.
    paths = [[(.18, 0, 0), (-.76, 0, 0)], [(0, 0, -.105), (-.04, 0, 0), (0, 0, .105)],
             [(.17, 0, 0), (.33, .02, .04), (.67, .01, .01, .02)]]
    for s in (-1, 1):
        paths.append([(-.04, 0, 0), (-.12, 0, s*.037), (-.59, 0, s*.022), (-.79, 0, 0)])
    for i in range(13):
        t = (i-6)*pi/12
        y, z = sin(t), cos(t)
        p = Vector((2.16, y*1.74, 1.42+z*1.58))
        target = Vector((-.85, y*.74, 1.10+z*.68))
        begin = 112 + abs(i-6)
        strike = 142 + (i*3) % 11
        blade = draw("Spirit blade", paths, white if i % 3 == 0 else teal, .0075)
        size(blade, (begin-1, 0), (begin+7, 1), (strike-2, 1), (strike, .02), (strike+1, 0))
        animate(blade, "location", [(begin, (2.37, y*.21, 1.6)), (begin+8, p), (strike-9, p),
                                    (strike-5, p + Vector((.19, 0, 0))), (strike, target)])
        animate(blade, "rotation_euler", [(begin, (t, 1.25, 0)), (begin+8, (t, .23, -.27*y)),
                                         (strike-9, (t, .15, -.27*y)), (strike-3, (t, -.4*z, .25*y))])


def build(samples, frost=False):
    rng = Random(27)
    teal = light_material("Frost", (.035, .48, 1), 6.7) if frost else light_material("Jade fire", (.015, 1, .70), 6.4)
    red = light_material("Vermilion fire", (1, .026, .10) if frost else (1, .055, .009), 7.5)
    gold = light_material("Spark", (1, .42, .045), 7)
    white = light_material("Lightning", (.73, .95, 1), 6)
    for track, mat in zip(samples, [teal, red]):
        traces(track, mat)
    for start, _, pos in HITS:
        burst(rng, pos, start, 1, gold, white)
    mandala((2.58, .54, 1.69), 112, 143, teal, 1.05, 1.1)
    mandala((-.78, 0, 1.1), 126, 158, red, -.44, -2.4)
    flying_swords(teal, white)
    for i in range(5):
        burst(rng, (-.84, rng.uniform(-.53, .53), rng.uniform(.92, 1.65)), 143+i*3,
              .55 if i < 4 else 1.23, gold, teal)
    flash((1.93, -.2, 1.9), 127, (.06, .48, 1) if frost else (.05, 1, .75), 85)
    flash((-.8, -.25, 1.5), 138, (1, .085, .03), 126)
    for i, mat in enumerate((gold, teal)):
        dust = []
        for _ in range(90):
            x, y, z = rng.uniform(-5, 5), rng.uniform(-1.2, 3), rng.uniform(-1.7, 5)
            r = rng.uniform(.002, .009)
            dust.append([(x-r, y, z-r, .1), (x, y, z, r*125), (x+r, y, z+r, .1)])
        motes = draw("Embers", dust, mat, .005)
        animate(motes, "location", [(1, (0, 0, 0)), (180, (1-i*2, .52, 1.3+i*.6))])
