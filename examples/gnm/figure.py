"""Render the Twin Moons costume and three anatomical views, without saving the scene.

blender -b --factory-startup --disable-autoexec duel.blend --python-exit-code 1 \
    -P figure.py -- output-folder [--optix] [--draft] [--orbit | --workshop]
"""
from math import cos, pi, radians, sin
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector


def configure(scene):
    scene.frame_set(1)
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = 2560
    scene.render.resolution_y = 1440
    scene.render.resolution_percentage = 50 if "--draft" in sys.argv else 100
    scene.render.use_compositing = False
    scene.render.use_persistent_data = True
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.exposure = 0
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8 if "--draft" in sys.argv else 32
    scene.cycles.max_bounces = 3
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    if "--optix" in sys.argv:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for device in prefs.devices:
            device.use = device.type == "OPTIX"
        if any(d.use for d in prefs.devices):
            scene.cycles.device = "GPU"
            scene.cycles.denoiser = "OPTIX"
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.color = (.029, .035, .061)


def surface(label, rgb, roughness, metal=0):
    mat = bpy.data.materials.new(label)
    mat.use_nodes = True
    inputs = mat.node_tree.nodes["Principled BSDF"].inputs
    inputs["Base Color"].default_value = (*rgb, 1)
    inputs["Roughness"].default_value = roughness
    inputs["Metallic"].default_value = metal
    return mat


def studio(scene):
    # A curved sweep keeps floor shadows and the backdrop in a single exposure.
    section = [(-10, 0)]
    for n in range(49):
        angle = pi*n/96
        section.append((.78+1.35*sin(angle), 1.35*(1-cos(angle))))
    section.append((2.13, 8))
    mesh = bpy.data.meshes.new("Cyclorama")
    mesh.from_pydata([(x, y, z) for y, z in section for x in (-9, 9)], [],
                     [(i, i+1, i+3, i+2) for i in range(0, 2*len(section)-2, 2)])
    sweep = surface("Slate", (.021, .04, .068), .45)
    nodes, links = sweep.node_tree.nodes, sweep.node_tree.links
    pos = nodes.new("ShaderNodeNewGeometry")
    xyz = nodes.new("ShaderNodeSeparateXYZ")
    links.new(pos.outputs["Position"], xyz.inputs[0])
    scale = nodes.new("ShaderNodeMapRange")
    scale.inputs["From Max"].default_value = 1.96
    links.new(xyz.outputs["Z"], scale.inputs["Value"])
    tint = nodes.new("ShaderNodeValToRGB")
    gradient = tint.color_ramp
    gradient.interpolation = "B_SPLINE"
    gradient.elements[0].color = (.017, .035, .056, 1)
    gradient.elements[1].color = (.0007, .0013, .006, 1)
    gradient.elements.new(.12).color = (.029, .045, .074, 1)
    gradient.elements.new(.59).color = (.003, .008, .016, 1)
    links.new(scale.outputs["Result"], tint.inputs[0])
    links.new(tint.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    mesh.materials.append(sweep)
    for p in mesh.polygons:
        p.use_smooth = True
    scene.collection.objects.link(bpy.data.objects.new(mesh.name, mesh))

    bpy.ops.object.camera_add(location=(0, -8, 1.895))
    cam = scene.camera = bpy.context.object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 4.08
    cam.rotation_euler = (Vector((0, 0, .996))-cam.location).to_track_quat("-Z","Y").to_euler()

    def lamp(name, pos, aim, watts, size, tint):
        bpy.ops.object.light_add(type="AREA", location=pos)
        obj = bpy.context.object
        obj.name = name
        obj.rotation_euler = (Vector(aim)-obj.location).to_track_quat("-Z","Y").to_euler()
        obj.data.shape = "DISK"
        obj.data.size = size
        obj.data.energy = watts
        obj.data.color = tint

    lamp("Key", (-3.1, -3.8, 4), (0, 0, 1.2), 442, 2.55, (1, .895, .79))
    lamp("Softbox", (2.8, -2.9, 2.5), (0, 0, 1.12), 215, 3.15, (.72, .84, 1))
    lamp("Silk", (-.56, .99, 2.6), (-1.34, 0, 1.32), 102, 1.22, (1, .66, .31))
    lamp("Rim", (2, 1.05, 2.82), (.6, .1, 1.1), 198, 1.47, (.38, .64, 1))
    lamp("Eye light", (-.54, -2, 1.9), (-1.3, 0, 1.55), 15, .33, (1, .96, .88))


def style(rig, view):
    """Use FK in the bones' local frames. Each finger relaxes independently."""
    angles = {}
    curl = {"Thumb": .15, "Index": .08, "Middle": .12, "Ring": .17, "Pinky": .20}
    if view == "hero":
        angles = {
            "Pelvis": (0, 0, -4.5), "Chest": (1, -9, 7.5), "Head": (2, 17, -3.5),
            "UpperArm.L": (9, 8, 3), "Forearm.L": (-57, 0, 12),
            "UpperArm.R": (10, -13, -13), "Forearm.R": (-18, 3, -2),
            "Hand.L": (0, 0, 4), "Hand.R": (6, 0, 1),
            "Thigh.R": (0, 0, -9), "Shin.R": (1, 0, 0), "Foot.R": (-1, 20, 4.5),
            "Thigh.L": (-16, -5, -7), "Shin.L": (17, 0, 0), "Foot.L": (-1, -4, 2.5),
            "Hair": (2, 0, 6), "HairTip": (-1, 0, -7),
        }
        curl = {"Thumb": .22, "Index": .17, "Middle": .24, "Ring": .31, "Pinky": .39}
    else:
        for side, sign in ((".L", 1), (".R", -1)):
            angles["UpperArm"+side] = (0, 0, 5*sign)
            angles["Foot"+side] = (0, -5*sign, 0)
        if view == "profile":
            angles["UpperArm.L"] = (-14, 0, 6)
            angles["UpperArm.R"] = (17, 0, -6)
        if view == "rear":
            angles["Head"] = (-2, 46, 1)
            angles["Hair"] = (5, 0, 12)
            angles["HairTip"] = (-2, 0, -8)
    for bone in rig.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
        bone.rotation_mode = "QUATERNION"
        if bone.name in angles:
            bone.rotation_quaternion = Euler(tuple(map(radians, angles[bone.name]))).to_quaternion()
        elif "curl" in bone.bone:
            bend = curl[bone.name.split(".")[0]]
            if view == "hero" and bone.name.endswith(".L"):
                bend *= .34
            bone.rotation_quaternion = Quaternion().slerp(Quaternion(bone.bone["curl"]), bend)


def on_hip(rig):
    """Solve the elbow around the two existing arm lengths and the sash."""
    bones = rig.pose.bones
    root = bones["Pelvis"]
    upper, fore, hand = (bones[k + ".L"] for k in ("UpperArm", "Forearm", "Hand"))
    height = bones["Head"].bone.head_local.z - root.bone.head_local.z
    target = root.head + Vector((.168, -.077, .305*height))
    start = upper.head.copy()
    chord = target-start
    direction = chord.normalized()
    pole = Vector((1, .65, 0))
    pole = (pole - direction * direction.dot(pole)).normalized()
    a, b = upper.length, fore.length
    along = (a*a - b*b + chord.length_squared) / (2*chord.length)
    elbow = start + direction*along + pole*(max(0., a*a - along*along)**.5)
    for bone, point in ((upper, elbow), (fore, target),
                        (hand, target+Vector((-.043, -.054, -.107)))):
        rotation = (bone.tail-bone.head).rotation_difference(point-bone.head)
        bone.matrix = Matrix.Translation(bone.head) @ (rotation @ bone.matrix.to_quaternion()).to_matrix().to_4x4()
        bpy.context.view_layer.update()


def lowest(obj):
    deformed = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    points = np.empty((len(deformed.data.vertices), 3), dtype=np.float32)
    deformed.data.vertices.foreach_get("co", points.ravel())
    return float((points @ np.array(deformed.matrix_world[2][:3])).min() + deformed.matrix_world[2][3])


def figure(scene, actor, parts, view, x, y, yaw, size):
    rig = actor.copy()
    rig.animation_data_clear()
    scene.collection.objects.link(rig)
    rig.matrix_world = (Matrix.Translation((x, y, 0)) @ Matrix.Rotation(radians(yaw), 4, "Z")
                        @ Matrix.Scale(size, 4))
    style(rig, view)
    visible = {}
    for key, source in parts.items():
        if key in {"Sword", "Silk"}:
            continue
        if view != "hero" and key not in {"Body", "Portrait", "Hair", "Globe.L", "Globe.R"}:
            continue
        obj = source.copy()
        obj.animation_data_clear()
        obj.parent = rig
        obj.matrix_parent_inverse = Matrix.Identity(4)
        obj.matrix_basis = Matrix.Identity(4)
        for modifier in obj.modifiers:
            if modifier.type == "ARMATURE":
                modifier.object = rig
        scene.collection.objects.link(obj)
        obj.hide_render = False
        visible[key] = obj
    # Each duplicate needs its own source in the posed character's space.
    for child in parts["Hair"].children:
        if child.type != "CURVES":
            continue
        fibers = child.copy()
        fibers.parent = visible["Hair"]
        mod = fibers.modifiers["Individual strands"]
        mod.node_group = mod.node_group.copy()
        guide = next(n for n in mod.node_group.nodes if n.type == "OBJECT_INFO")
        guide.inputs["Object"].default_value = fibers.parent
        # These full-body shots need fewer strands than the portraits.
        density = mod.node_group.interface.items_tree["Strands per guide"].identifier
        mod[density] = min(mod[density], 6)
        scene.collection.objects.link(fibers)
        fibers.hide_render = False
        visible["Strands"] = fibers
    bpy.context.view_layer.update()
    if view == "hero":
        on_hip(rig)
    rig.location.z -= lowest(visible["Boots" if view == "hero" else "Body"])
    return [rig, *visible.values()]


def orbit(scene, out, actors, pieces):
    """Turn both fully dressed rigs on fixed floor marks in studio lighting."""
    scene.render.resolution_x, scene.render.resolution_y = 1080, 1080
    scene.camera.data.ortho_scale = 2.28
    scene.cycles.samples = 16
    scene.render.image_settings.compression = 15
    cast = []
    for i, (actor, parts) in enumerate(zip(actors, pieces)):
        x = (i-.5)*1.06
        rig = figure(scene, actor, parts, "hero", x, 0, 0, 1.)[0]
        cast.append((rig, x, rig.location.z, 1-2*i))
    for f in range(120):
        for rig, x, z, sign in cast:
            angle = sign*(radians(22)+2*pi*f/120)
            rig.matrix_world = Matrix.Translation((x, 0, z)) @ Matrix.Rotation(angle, 4, "Z")
        bpy.context.view_layer.update()
        scene.render.filepath = str(out / f"orbit-{f:03d}.png")
        bpy.ops.render.render(write_still=True)


def workshop(scene, out, actors, pieces):
    """Prepare an editable, unanimated pair with switchable outfit collections."""
    target = out / "figure.blend"
    if target.exists():
        raise FileExistsError(target)
    scene.name = "Twin Moons • Fitting room"
    scene.timeline_markers.clear()
    scene.frame_end = 120
    scene.render.resolution_x = scene.render.resolution_y = 1600
    scene.camera.data.ortho_scale = 2.32
    scene.render.filepath = "//renders/figure"
    scene.cycles.device = "CPU"
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.samples = 32

    def grouping(name, parent):
        child = bpy.data.collections.new(name)
        parent.children.link(child)
        return child

    def move(obj, collection):
        for old in list(obj.users_collection):
            old.objects.unlink(obj)
        collection.objects.link(obj)
        obj.animation_data_clear()
        obj.hide_render = False
        obj.hide_viewport = False

    stage = grouping("Studio", scene.collection)
    keep = set(actors).union(*(group.values() for group in pieces))
    for obj in list(scene.objects):
        if obj not in keep:
            move(obj, stage)
            obj.hide_select = True
    for index, (rig, parts) in enumerate(zip(actors, pieces)):
        prefix = ("A · ", "B · ")[index]
        root = grouping(("Tuyết Lan", "Hồng Liên")[index], scene.collection)
        base = grouping(prefix+"Body and face", root)
        hair = grouping(prefix+"Hair", root)
        costume = grouping(prefix+"Battle dress", root)
        move(rig, root)
        rig.matrix_world = Matrix.Translation(((index-.5)*1.08, 0, .0))
        for bone in rig.pose.bones:
            bone.matrix_basis = Matrix.Identity(4)
        rig.show_in_front = True
        for key, obj in parts.items():
            if key in ("Sword", "Silk"):
                bpy.data.objects.remove(obj, do_unlink=True)
                continue
            layer = base if key in ("Body", "Portrait") else hair if key == "Hair" else costume
            move(obj, layer)
            for child in obj.children:
                if child.type == "CURVES":
                    move(child, layer)
                    child.hide_select = False
            obj.parent = rig
            obj.matrix_parent_inverse = Matrix.Identity(4)
            obj.matrix_basis = Matrix.Identity(4)
            if obj.data.shape_keys:
                keys = obj.data.shape_keys
                keys.animation_data_clear()
                for shape in keys.key_blocks:
                    shape.value = 0
        bpy.context.view_layer.update()
        # Stand the default suit directly on the floor. The wardrobe is
        # excluded at load time so both whole bodies are visible.
        rig.location.z -= lowest(parts["Body"])
        bpy.context.view_layer.layer_collection.children[root.name].children[costume.name].exclude = True
    for group in list(bpy.data.collections):
        if not group.objects and not group.children:
            bpy.data.collections.remove(group)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = pieces[0]["Body"]
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.overlay.show_overlays = False
            space.shading.type = "SOLID"
            space.shading.color_type = "TEXTURE"
            view = space.region_3d
            view.view_perspective = "ORTHO"
            view.view_rotation = Euler((pi/2, 0, 0)).to_quaternion()
            view.view_distance = 3.42
            view.view_location = (0, 0, 1)
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)


def main():
    if not bpy.app.background:
        raise RuntimeError("Use Blender background mode for the figure study")
    out = Path(sys.argv[sys.argv.index("--")+1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    configure(scene)
    actors = [scene.objects["Fighter."+letter] for letter in "AB"]
    pieces = [{o.name.split()[-1]: o for o in scene.objects
               if o.type == "MESH" and o.find_armature() == rig} for rig in actors]
    source = set(actors).union(*(parts.values() for parts in pieces))
    source.update(c for parts in pieces for c in parts["Hair"].children if c.type == "CURVES")
    for obj in list(scene.objects):
        if obj in source:
            obj.hide_render = True
        else:
            bpy.data.objects.remove(obj, do_unlink=True)
    studio(scene)
    if "--workshop" in sys.argv:
        return workshop(scene, out, actors, pieces)
    if "--orbit" in sys.argv:
        return orbit(scene, out, actors, pieces)
    layout = [
        ("hero", -1.355, -.11, 26, 1.0),
        ("front", -.31, .46, 0, .842),
        ("profile", .49, .46, -67, .842),
        ("rear", 1.36, .46, 180, .842),
    ]
    for label, actor, parts in zip(("tuyet-lan", "hong-lien"), actors, pieces):
        cast = [obj for placement in layout for obj in figure(scene, actor, parts, *placement)]
        scene.render.filepath = str(out / (label+".png"))
        bpy.ops.render.render(write_still=True)
        for obj in cast:
            bpy.data.objects.remove(obj, do_unlink=True)


if __name__ == "__main__":
    main()
