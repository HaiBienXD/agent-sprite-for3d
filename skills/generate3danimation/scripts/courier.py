"""Build a small delivery robot in Blender. One skinned mesh, no external assets."""
from math import pi

import bmesh
import bpy
from mathutils import Color, Euler, Matrix, Vector


def _skeleton():
    data = bpy.data.armatures.new("Courier")
    rig = bpy.data.objects.new("Courier", data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    data.display_type = 'STICK'
    bpy.ops.object.mode_set(mode='EDIT')

    def bone(name, x, top, end, parent=None):
        joint = data.edit_bones.new(name)
        joint.head, joint.tail = (x, 0, top), (x, 0, end)
        joint.parent = parent
        return joint

    root = bone('Root', 0, 0, .20)
    hips = bone('Pelvis', 0, .81, .94, root)
    chest = bone('Chest', 0, .94, 1.48, hips)
    bone('Head', 0, 1.48, 2.08, chest)
    for sign, side in ((1, '.L'), (-1, '.R')):
        arm = bone('UpperArm' + side, sign * .50, 1.33, 1.01, chest)
        elbow = bone('Forearm' + side, sign * .50, 1.01, .73, arm)
        bone('Hand' + side, sign * .50, .73, .58, elbow)
        leg = bone('Thigh' + side, sign * .205, .81, .48, hips)
        knee = bone('Shin' + side, sign * .205, .48, .15, leg)
        bone('Foot' + side, sign * .205, .15, .04, knee)

    bpy.ops.object.mode_set(mode='OBJECT')
    return rig


def _paint(name, hex_color, roughness=.34, metal=.08, glow=0):
    material = bpy.data.materials.new(name)
    rgb = Color([v / 255 for v in bytes.fromhex(hex_color)]).from_srgb_to_scene_linear()
    material.diffuse_color = (*rgb, 1)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF").inputs
    shader["Base Color"].default_value = material.diffuse_color
    shader["Roughness"].default_value = roughness
    shader["Metallic"].default_value = metal
    if glow:
        emission = shader.get("Emission Color") or shader["Emission"]
        emission.default_value = material.diffuse_color
        shader["Emission Strength"].default_value = glow
    return material


def build():
    """Return a rest-pose courier armature facing -Y with its soles at Z = 0."""
    rig = _skeleton()
    mesh = bpy.data.meshes.new("Courier shell")
    body = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.collection.objects.link(body)
    # The armature modifier drives this mesh. Keep it at the scene root in glTF.
    cream = _paint("Porcelain", "FFF3D9")
    coral = _paint("Vermilion", "FF5426")
    amber = _paint("Saffron", "FFB62B")
    navy = _paint("Rubber", "15263B", .53)
    steel = _paint("Anodized steel", "56748D", .32, .57)
    glass = _paint("Display", "071831", .24, .15)
    mint = _paint("Mint LEDs", "5DFFE5", glow=2.3)
    vertices, faces, colors = [], [], []
    groups = {}

    def add(bm, joint, paint, point, rotation=0):
        offset = len(vertices)
        bm.verts.index_update()
        basis = Matrix.Rotation(rotation, 3, 'Y')
        center = Vector(point)
        vertices.extend(basis @ v.co + center for v in bm.verts)
        faces.extend([v.index + offset for v in f.verts] for f in bm.faces)
        groups.setdefault(joint, []).extend(range(offset, len(vertices)))
        if paint.name not in mesh.materials:
            mesh.materials.append(paint)
        colors.extend([mesh.materials.find(paint.name)] * len(bm.faces))
        bm.free()

    def bevel(bm, edges, radius, steps):
        bmesh.ops.bevel(bm, geom=edges, offset=radius, segments=steps,
                        affect='EDGES', profile=.5, clamp_overlap=True)

    def box(joint, paint, point, dimensions, radius, front=0, tilt=0):
        # Round the front outline independently of the plate's thickness.
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, vec=dimensions, verts=list(bm.verts))
        edges = list(bm.edges)
        if front:
            bevel(bm, [e for e in bm.edges if e.verts[0].co.y != e.verts[1].co.y], front, 5)
            edges = [e for e in bm.edges if e.verts[0].co.y == e.verts[1].co.y]
        bevel(bm, edges, radius, 3 if radius > .04 else 2)
        add(bm, joint, paint, point, tilt)

    def drum(joint, paint, point, radius, depth, sideways=False):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=radius, radius2=radius, depth=depth)
        bevel(bm, [e for e in bm.edges if e.verts[0].co.z == e.verts[1].co.z],
              min(radius * .15, depth * .27), 2)
        add(bm, joint, paint, point, pi / 2 if sideways else 0)

    def joint_ball(joint, paint, point, radius):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=radius)
        add(bm, joint, paint, point)

    # Helmet, inset display, two-tone headset and a radio beacon.
    box('Head', cream, (0, 0, 1.80), (.87, .59, .565), .10, .153)
    box('Head', steel, (0, -.264, 1.806), (.784, .103, .44), .028, .139)
    box('Head', glass, (0, -.285, 1.806), (.75, .106, .407), .038, .131)
    for s in (-1, 1):
        box('Head', mint, (s * .145, -.337, 1.83), (.062, .017, .133), .006, .030)
        box('Head', amber, (s * .219, -.337, 1.755), (.066, .013, .021), .005, .010)
        box('Head', mint, (s * .028, -.338, 1.744), (.067, .015, .017), .005, .008, -.38 * s)
        drum('Head', navy, (s * .428, 0, 1.79), .155, .080, True)
        drum('Head', coral, (s * .469, 0, 1.79), .139, .072, True)
        drum('Head', amber, (s * .505, 0, 1.79), .078, .010, True)
    drum('Head', navy, (-.25, .06, 2.078), .058, .052)
    drum('Head', steel, (-.25, .06, 2.16), .019, .13)
    joint_ball('Head', coral, (-.25, .06, 2.24), .062)

    # Chest shell, postal insignia and a strapped parcel.
    drum('Chest', navy, (0, 0, 1.46), .15, .19)
    drum('Chest', coral, (0, 0, 1.419), .23, .079)
    box('Chest', cream, (0, 0, 1.176), (.706, .461, .470), .096)
    box('Chest', coral, (0, -.231, 1.181), (.304, .037, .183), .010, .032)
    for s in (-1, 1):
        box('Chest', cream, (s * .064, -.251, 1.20), (.164, .015, .021), .005, tilt=-s * .54)
    box('Chest', navy, (0, .244, 1.18), (.57, .111, .408), .045)
    box('Chest', amber, (0, .366, 1.18), (.59, .234, .414), .041)
    for s in (-1, 1):
        box('Chest', coral, (s * .175, .366, 1.18), (.055, .25, .426), .022)
    box('Chest', cream, (0, .482, 1.211), (.189, .012, .112), .004, .012)
    for z, width in ((1.23, .118), (1.195, .075)):
        box('Chest', steel, (.018, .49, z), (width, .006, .011), .002)
    box('Pelvis', navy, (0, 0, .865), (.565, .354, .238), .09)
    box('Pelvis', steel, (0, -.173, .875), (.18, .039, .09), .015)
    box('Pelvis', mint, (0, -.194, .875), (.105, .009, .018), .004)

    for s, side in ((1, '.L'), (-1, '.R')):
        arm, elbow, hand = [part + side for part in ('UpperArm', 'Forearm', 'Hand')]
        x = s * .5
        drum('Chest', steel, (s * .384, 0, 1.33), .070, .178, True)
        joint_ball(arm, coral, (x, 0, 1.33), .121)
        drum(arm, navy, (x, 0, 1.206), .081, .289)
        drum(arm, cream, (x, 0, 1.174), .094, .131)
        drum(elbow, steel, (x, 0, 1.01), .084, .157, True)
        drum(elbow, navy, (x, 0, .86), .077, .279)
        box(elbow, coral, (x, 0, .862), (.226, .23, .206), .058)
        drum(elbow, amber, (x, 0, .781), .106, .042)
        box(hand, navy, (x, 0, .685), (.137, .162, .121), .042)
        for y in (-.057, 0, .057):
            box(hand, steel, (x, y, .613), (.115, .052, .086), .021)
        box(hand, navy, (s * .438, -.072, .666), (.075, .080, .100), .03)

        leg, shin, foot = [part + side for part in ('Thigh', 'Shin', 'Foot')]
        x = s * .205
        drum(leg, steel, (x, 0, .677), .087, .296)
        box(leg, cream, (x, 0, .641), (.209, .221, .183), .053)
        drum(shin, navy, (x, 0, .48), .10, .200, True)
        drum(shin, steel, (x, 0, .48), .063, .219, True)
        drum(shin, steel, (x, 0, .286), .092, .292)
        box(shin, cream, (x, 0, .32), (.234, .248, .205), .059)
        box(shin, coral, (x, -.125, .336), (.118, .018, .035), .008)
        joint_ball(foot, navy, (x, 0, .152), .097)
        box(foot, navy, (x, -.075, .038), (.336, .45, .076), .033)
        box(foot, coral, (x, -.075, .119), (.324, .437, .147), .061)

    mesh.from_pydata(vertices, [], faces)
    mesh.polygons.foreach_set("material_index", colors)
    mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
    mesh.update()
    for name, indices in groups.items():
        body.vertex_groups.new(name=name).add(indices, 1, 'REPLACE')
    # Bake the normals on the rest mesh before binding it to the skeleton.
    bpy.context.view_layer.objects.active = body
    normals = body.modifiers.new("Panel normals", 'WEIGHTED_NORMAL')
    bpy.ops.object.modifier_apply(modifier=normals.name)
    body.modifiers.new("Rigid joints", 'ARMATURE').object = rig
    bpy.context.view_layer.objects.active = rig
    # Frame the character on opening the editable file, even without a GPU.
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.shading.color_type = 'MATERIAL'
            space.shading.show_cavity = True
            space.overlay.show_outline_selected = False
            view = space.region_3d
            view.view_perspective = 'ORTHO'
            view.view_location = (0, 0, 1.14)
            view.view_rotation = Euler((1.39, 0, .45)).to_quaternion()
            view.view_distance = 2.65
    bpy.context.view_layer.update()
    return rig
