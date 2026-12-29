"""Twin Moons hair portraits, rendered in a disposable Blender session.

blender -b --factory-startup --disable-autoexec duel.blend --python-exit-code 1 \
    -P hair_studio.py -- portraits [--optix] [--orbit | --draft | --sculpt]
"""
import argparse
from math import cos, pi, radians, sin, tau
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector


def configure(scene, args):
    scene.frame_set(1)
    scene.render.engine = "CYCLES"
    width = 1600 if args.draft else 1408 if args.orbit else 2560
    scene.render.resolution_x = width
    scene.render.resolution_y = width * 9 // 16
    scene.render.resolution_percentage = 50 if args.draft else 100
    scene.render.use_compositing = False
    scene.render.use_persistent_data = True
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 15
    scene.view_settings.exposure = 0
    scene.cycles.max_bounces = 3
    scene.cycles.samples = 6 if args.draft else (12 if args.orbit else 48)
    scene.cycles.use_denoising = True
    scene.cycles.device = "CPU"
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    if args.optix:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for device in prefs.devices:
            device.use = device.type == "OPTIX"
        if any(device.use for device in prefs.devices):
            scene.cycles.device = "GPU"
            scene.cycles.denoiser = "OPTIX"
    scene.world = bpy.data.worlds.new("Midnight")
    scene.world.color = (.014, .018, .042)


def studio(scene):
    center = Vector((0, 0, 1.766))
    bpy.ops.object.camera_add(location=(0, -5, 1.93))
    camera = scene.camera = bpy.context.object
    camera.rotation_euler = (center-camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = .98

    # Keep the background stationary through both rotations. The cool
    # pool of light separates the dark ponytail from the edges of frame.
    bpy.ops.mesh.primitive_plane_add(size=4, location=(0, 1.1, 1.71),
                                     rotation=(pi/2, 0, 0))
    plane = bpy.context.object
    plane.visible_shadow = plane.visible_diffuse = plane.visible_glossy = False
    mat = bpy.data.materials.new("Blue dusk")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    tex = nodes.new("ShaderNodeTexCoord")
    dist = nodes.new("ShaderNodeVectorMath")
    dist.operation = "DISTANCE"
    dist.inputs[1].default_value = (.61, .40, 0)
    links.new(tex.outputs["Window"], dist.inputs[0])
    ramp = nodes.new("ShaderNodeValToRGB")
    colors = ramp.color_ramp
    colors.interpolation = "B_SPLINE"
    colors.elements[0].color = (.095, .157, .212, 1)
    colors.elements.new(.35).color = (.013, .026, .066, 1)
    colors.elements.new(.7).color = (.003, .006, .022, 1)
    colors.elements[3].color = (.001, .002, .005, 1)
    links.new(dist.outputs["Value"], ramp.inputs[0])
    emission = nodes.new("ShaderNodeEmission")
    links.new(ramp.outputs[0], emission.inputs["Color"])
    links.new(emission.outputs[0], nodes["Material Output"].inputs["Surface"])
    plane.data.materials.append(mat)

    def softbox(name, location, power, color, width, height):
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.object
        light.name = name
        light.data.shape = "RECTANGLE"
        light.data.size, light.data.size_y = width, height
        light.data.energy = power
        light.data.color = color
        light.rotation_euler = (center-light.location).to_track_quat("-Z", "Y").to_euler()

    softbox("Peach key", (2.0, -3.3, 3.85), 367, (1, .85, .76), 1.94, 2.3)
    softbox("Pearl fill", (-1.6, -2.4, 1.65), 45, (.59, .74, 1.), 1.7, 2.25)
    softbox("Catchlight", (-.44, -2.12, 2.36), 18, (1, .97, .94), .32, .24)
    softbox("Amber edge", (-1.3, 1.22, 2.76), 127, (1, .51, .21), .39, 1.96)
    softbox("Ice edge", (1.45, .93, 2.1), 118, (.24, .52, 1), .3, 1.75)


def prepare(scene):
    actors = [scene.objects["Fighter."+tag] for tag in "AB"]
    keep = set(actors)
    for obj in list(scene.objects):
        if obj.type != "MESH" or obj.find_armature() not in actors:
            continue
        if obj.name.split()[-1] in {"Sword", "Silk"}:
            continue
        obj.animation_data_clear()
        obj.hide_render = False
        keep.add(obj)
        keep.update(child for child in obj.children if child.type == "CURVES")
        if obj.data.shape_keys:
            obj.data.shape_keys.animation_data_clear()
            for key in obj.data.shape_keys.key_blocks:
                key.value = 0
    for obj in list(scene.objects):
        if obj not in keep:
            bpy.data.objects.remove(obj, do_unlink=True)
    for rig in actors:
        rig.animation_data_clear()
        for bone in rig.pose.bones:
            bone.matrix_basis = Matrix.Identity(4)
            bone.rotation_mode = "XYZ"
    return actors


def pose(scene, rig, sign, frame):
    """Sample a periodic studio turn. Hair tips trail the heavier locks."""
    phase = tau*frame/120
    turn = phase + .11*sin(2*phase)
    facing = turn + radians(21)
    eye = rig.data.bones["Eye.L"].head_local.z
    center = rig.data.bones["Head"].head_local.x
    spacing = .272 - .053*max(0., sin(facing))**2 + .032*max(0., -sin(facing))**2
    origin = Vector((-spacing*sign, 0., 1.74-eye-.014*max(.0,-cos(facing))**2))
    rig.matrix_world = (Matrix.Translation(origin) @ Matrix.Rotation(sign*facing, 4, "Z")
                        @ Matrix.Translation((-center, 0., 0.)))
    bones = rig.pose.bones
    bones["Head"].rotation_euler = (.02*cos(2*phase), -.035*sign*cos(phase), .016*sign)
    keys = scene.objects[rig.name+" Portrait"].data.shape_keys.key_blocks
    blink = max(0., 1.-abs(frame-(95 if sign>0 else 101))/3.2)
    for suffix in (".L", ".R"):
        bones["Eye"+suffix].rotation_euler = (-.014, 0., sign*(-.15+.12*sin(phase+.3)))
        side = "_"+suffix[-1].lower()
        for name, value in (("eyes_closed", blink*blink*(3-2*blink)),
                            ("upper_lid_raiser", .17*(1-blink)), ("lip_corner_puller", .09)):
            if name+side in keys:
                keys[name+side].value = value
    for i, suffix in enumerate(("", ".L", ".R")):
        side = (0., 1., -1.)[i]
        delay = .3*side + .18*sign
        for tip, segment in enumerate(("Hair", "HairTip")):
            bone = bones.get(segment+suffix)
            if bone is None:
                continue
            sway = 2*phase - delay - .48*tip
            bone.rotation_euler = (radians(3+1.5*sin(sway)),
                                   radians(1.8*sin(sway-.8)),
                                   radians(sign*(4.4+2.1*cos(sway)) + 1.2*side))


def freeze(scene, destination, actors):
    """Bake a studio pose into editable curves, independent of the live rig."""
    import numpy as np

    target = destination / "hair.blend"
    if target.exists():
        raise FileExistsError(target)
    scene.name = "Twin Moons • Strand study"
    scene.timeline_markers.clear()
    scene.render.filepath = "//portraits/hair"
    scene.cycles.device = "CPU"
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.render.resolution_percentage = 60
    scene.cycles.samples = 24
    studio_group = bpy.data.collections.new("Studio")
    scene.collection.children.link(studio_group)

    def move(obj, dest):
        for old in list(obj.users_collection):
            old.objects.unlink(obj)
        dest.objects.link(obj)

    # A frozen pose allows combing in Sculpt Mode without changing the
    # skinned guides in the animated project. Remove the viewport budget
    # before reading the curve points from the dependency graph.
    for obj in list(scene.objects):
        if obj.type == "CURVES":
            tree = obj.modifiers["Individual strands"].node_group
            tree.nodes.remove(next(n for n in tree.nodes if n.type == "IS_VIEWPORT"))
            obj.update_tag()
        elif obj.type != "ARMATURE" and obj.find_armature() is None:
            move(obj, studio_group)
            obj.hide_select = True
    bpy.context.view_layer.update()
    editable = []
    for rig, name in zip(actors, ("Tuyết Lan", "Hồng Liên")):
        collection = bpy.data.collections.new(name)
        scene.collection.children.link(collection)
        strands = scene.objects[rig.name+" Strands"]
        dg = bpy.context.evaluated_depsgraph_get()
        src = strands.evaluated_get(dg).data
        count = len(src.curves)
        if not count:
            raise ValueError("Need a groom with strands to make the sculpt study")
        offsets = np.empty(count+1, np.int32)
        src.curve_offset_data.foreach_get("value", offsets)
        coords = np.empty(len(src.points)*3, np.float32)
        radius = np.empty(len(src.points), np.float32)
        src.attributes["position"].data.foreach_get("vector", coords)
        src.attributes["radius"].data.foreach_get("value", radius)
        material = src.materials[0].original
        world = strands.matrix_world.copy()
        # Copy only native positions, radii and curve resolution. Guide
        # indices and bone weights no longer have a role in this snapshot.
        data = bpy.data.hair_curves.new(name+" • Strands")
        data.add_curves(np.diff(offsets).tolist())
        data.attributes["position"].data.foreach_set("vector", coords)
        data.attributes.new("radius", "FLOAT", "POINT").data.foreach_set("value", radius)
        data.attributes.new("resolution", "INT", "CURVE").data.foreach_set(
            "value", np.full(count, 2, np.int32))
        data.materials.append(material)
        strands.modifiers.clear()
        strands.parent = None
        strands.matrix_world = world
        strands.data = data
        strands.name = name+" • Strands"
        move(strands, collection)
        editable.append(strands)
        print(name, count, "editable curves")
        # Freeze the surfaces under the hair in exactly the same pose.
        for part in list(rig.children):
            if part.type != "MESH":
                continue
            world = part.matrix_world.copy()
            evaluated = part.evaluated_get(bpy.context.evaluated_depsgraph_get())
            surface = bpy.data.meshes.new_from_object(evaluated)
            part.modifiers.clear()
            part.parent = None
            part.matrix_world = world
            part.data = surface
            part.name = name+" • "+part.name.split()[-1]
            part.hide_select = True
            move(part, collection)
        bpy.data.objects.remove(rig, do_unlink=True)
    for group in list(bpy.data.collections):
        if not group.objects and not group.children:
            bpy.data.collections.remove(group)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = editable[0]
    editable[0].select_set(True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                view = area.spaces.active
                view.shading.type = "SOLID"
                view.shading.color_type = "TEXTURE"
                view.overlay.show_overlays = False
                view.region_3d.view_perspective = "CAMERA"
                view.region_3d.view_camera_zoom = 15
                view.region_3d.view_location = (0.,0.,1.74)
                view.region_3d.view_distance = 1.3
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)


def main():
    if not bpy.app.background:
        raise RuntimeError("Use Blender in background mode for this studio")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--optix", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    for flag in ("draft", "orbit", "sculpt"):
        mode.add_argument("--"+flag, action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    args.out.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    configure(scene, args)
    actors = prepare(scene)
    studio(scene)
    # The moving shot needs a lighter groom than the high-resolution still.
    if args.orbit or args.draft:
        for obj in scene.objects:
            if obj.type == "CURVES" and "Individual strands" in obj.modifiers:
                mod = obj.modifiers["Individual strands"]
                key = mod.node_group.interface.items_tree["Strands per guide"].identifier
                mod[key] = min(mod[key], 12 if args.orbit else 6)
                obj.update_tag()
    shots = [("hero", 0)]
    if args.draft:
        shots += [("quarter", 9), ("back", 55), ("reverse", 88)]
    if args.orbit:
        shots = [(f"hair-{i:03d}", i) for i in range(120)]
    for name, frame in shots:
        for rig, sign in zip(actors, (1, -1)):
            pose(scene, rig, sign, frame)
        bpy.context.view_layer.update()
        if args.sculpt:
            return freeze(scene, args.out, actors)
        scene.render.filepath = str(args.out.resolve()/(name+".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
