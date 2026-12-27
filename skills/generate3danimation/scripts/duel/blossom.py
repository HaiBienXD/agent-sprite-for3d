"""Dusk lighting, flowering trees and windblown petals for the image duel."""
from math import sin, cos, tau
from random import Random

import bpy
from mathutils import Vector

from .arena import _Batch, _material


def _dusk():
    # Map the sky's existing clouds, stars and halo to twilight hues. Keep
    # the packed image intact so the sky can be graded again in the scene.
    tree = bpy.data.materials["Moonlight"].node_tree
    color = tree.nodes.new("ShaderNodeValToRGB")
    color.label = "Twilight"
    color.location = (-275, 70)
    ramp = color.color_ramp
    ramp.elements.remove(ramp.elements[1])
    for t, rgb in ((0, (.008, .005, .039)), (.022, (.043, .024, .123)),
                   (.074, (.158, .067, .196)), (.18, (.40, .165, .246)),
                   (.36, (.76, .36, .28)), (.62, (1, .72, .54)), (1, (1, .93, .85))):
        point = ramp.elements[0] if not t else ramp.elements.new(t)
        point.color = (*rgb, 1)
    image = tree.nodes["Image Texture"]
    image.location = (-650, 70)
    tree.links.new(image.outputs[0], color.inputs[0])
    tree.links.new(color.outputs[0], tree.nodes["Emission"].inputs[0])

    # Apply depth haze independently to each mountain ridge.
    for layer in range(4):
        tree = bpy.data.materials[f"Blue ridge {layer}"].node_tree
        tint = tree.nodes.new("ShaderNodeMixRGB")
        tint.blend_type = "MULTIPLY"
        tint.inputs[0].default_value = 1
        tint.inputs[2].default_value = (2.81, .66, 1.03, 1)
        source = tree.nodes["Emission"].inputs[0]
        tree.links.new(source.links[0].from_socket, tint.inputs[1])
        tree.links.new(tint.outputs[0], source)
    inlay = bpy.data.materials["Jade inlay"]
    inlay.node_tree.nodes["Emission"].inputs[0].default_value = (.93, .39, .22, 1)
    bpy.context.scene.world.color = (.14, .121, .226)
    for name, tint, power in (("Cool key", (.88, .92, 1), 600),
                              ("Apricot fill", (1, .78, .77), 395),
                              ("Moon rim", (1, .51, .58), 685)):
        lamp = bpy.data.lights[name]
        lamp.color = tint
        lamp.energy = power


def _grove(batch, rng, x, y, scale, side, bark, rock, blossoms):
    """A tapered, arched tree with layered sprays of blossom on a small crag."""
    def here(u, v, z):
        return Vector((x + u*scale*side, y + v*scale, z*scale))

    def branch(points):
        rings = []
        for i, (p, radius) in enumerate(points):
            tangent = points[min(i+1, len(points)-1)][0] - points[max(i-1, 0)][0]
            right = tangent.cross(Vector((0, 1, 0))).normalized()
            up = tangent.cross(right).normalized()
            rings.append([p + scale*radius*(right*cos(tau*j/6) + up*sin(tau*j/6)) for j in range(6)])
        batch.loft(rings, bark)

    ribs = [rng.uniform(.69, 1.23) for _ in range(15)]
    batch.loft([[here(r*radius*cos(side*i*tau/15), r*radius*sin(side*i*tau/15),
                      height+rng.uniform(-.15, .15)) for i, r in enumerate(ribs)]
                for height, radius in ((-6, 1.95), (-2, 1.46), (-1.45, 1.35), (-.66, .91))], rock)

    def spray(p, radius):
        # A cluster consists of many distinct, tilted blossoms. The brightest
        # ones sit on top and at the exposed tips of each branch.
        for i in range(78):
            angle, depth = rng.uniform(0, tau), rng.uniform(-1, 1)
            r = rng.random()**.48
            pos = p + scale*radius*Vector((cos(angle)*r, sin(angle)*r, .39*depth))
            size = radius*scale*rng.uniform(.072, .255)
            u = Vector((size, 0, size*rng.uniform(-.68, .68)))
            v = Vector((0, size*rng.uniform(-.7, .7), size*rng.uniform(.48, .93)))
            color = int(2.65 + 1.64*depth + .7*r + rng.uniform(-1.4, 1.4))
            flower = [pos + (u*cos(j*tau/10) + v*sin(j*tau/10))*(1 if j%2 else .63)
                      for j in range(10)]
            batch.add(flower, [tuple(range(10))], blossoms[min(len(blossoms)-1, max(0, color))])

    trunk = [(here(u, 0, z), width) for z, u, width in
             ((-1, .09, .25), (-.31, 0, .21), (.13, .03, .181),
              (.67, -.3, .14), (1.18, -.51, .106), (1.69, -.39, .091),
              (2.22, -.68, .072), (2.8, -.78, .034))]
    branch(trunk)
    for i, u, z in ((3, 1.17, 1.45), (4, -1.57, 1.76), (5, .94, 2.19),
                    (6, -1.78, 2.57), (6, .47, 2.97), (7, -.92, 3.33)):
        start, width = trunk[i]
        end = here(u, rng.uniform(-.56, .67), z)
        mid = start.lerp(end, .44) + Vector((0, -.08, -.14))
        branch([(start, width*.76), (mid, width*.53), (end, .014)])
        for k in range(6):
            base = mid.lerp(end, k/6)
            tip = base + scale*Vector((rng.uniform(-.52, .53), rng.uniform(-.51, .49),
                                       rng.uniform(.14, .45)))
            branch([(base, .024), (base.lerp(tip, .58)+Vector((.05, .02, -.074)), .013), (tip, .003)])
            spray(tip, rng.uniform(.21, .51))


def _petals(rng):
    pink = _material("Blown silk", (1, .215, .341), glow=1.31)
    pale = _material("Pale silk", (1, .59, .49), glow=1.26)
    # Shared, folded geometry catches different angles as it tumbles.
    for mat in (pink, pale):
        group = _Batch()
        group.add([(-1, 0, 0), (-.12, -.52, .15), (.59, -.47, .36),
                   (1, -.17, .4), (.77, 0, .23), (1, .17, .4), (.59, .47, .36),
                   (-.12, .52, .15), (0, 0, 0)],
                  [(i, (i+1)%8, 8) for i in range(8)], mat)
        drift = _Batch()
        for _ in range(84):
            a = rng.uniform(0, tau)
            r = rng.uniform(1.95, 4.44)
            angle = rng.uniform(0, tau)
            size = rng.uniform(.012, .036)
            drift.add([(r*cos(a) + size*(x*cos(angle) - y*sin(angle)),
                        r*sin(a) + size*(x*sin(angle) + y*cos(angle)), .005+z*size)
                       for x, y, z in group.verts], group.faces, mat)
        drift.finish("Scattered petals", scenery=True)
        petal = group.finish("Drifting petals", scenery=True)
        for i in range(34):
            obj = petal if i == 0 else petal.copy()
            if i:
                obj.animation_data_clear()
                bpy.context.scene.collection.objects.link(obj)
            obj.scale = (rng.uniform(.009, .036),)*3
            x, y, z = rng.uniform(-8, 4), rng.uniform(1.3, 5), rng.uniform(3.6, 7)
            speed = rng.uniform(.47, 1.19)
            phase = rng.uniform(0, tau)
            for f in range(1, 201, 20):
                t = (f-1)/24
                obj.location = (x + t*speed, y+.35*cos(phase+2*t),
                                z - .57*t*speed + .16*sin(phase+2*t))
                obj.rotation_euler = (t*3.6*speed, phase+t, t*speed+phase)
                obj.keyframe_insert("location", frame=f)
                obj.keyframe_insert("rotation_euler", frame=f)


def build():
    _dusk()
    rng = Random(1782)
    bark = _material("Plum bark", (.029, .009, .029), glow=1)
    rock = _material("Floating crag", (.033, .023, .067), glow=1)
    blossoms = [_material(f"Petal {i}", color, glow=1) for i, color in enumerate((
        (.082, .014, .052), (.14, .021, .06), (.24, .034, .085), (.42, .07, .13),
        (.58, .132, .184), (.74, .226, .212), (.97, .442, .294)))]
    grove = _Batch()
    for x, y, scale, side in ((-5.3, 6.6, 1.07, 1), (5.34, 6.3, .91, -1),
                              (9.2, 3.1, 1.3, -1), (-8.5, 3.4, .84, 1)):
        _grove(grove, rng, x, y, scale, side, bark, rock, blossoms)
    grove.finish("Blossom isles", scenery=True)
    _petals(rng)
    bpy.context.view_layer.update()
