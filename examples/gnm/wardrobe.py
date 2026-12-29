"""Portraits of the two outfits, with optional 360° turn or editable studio.

Run in a separate Blender process with the rebuilt duel.blend open.
"""
from math import cos, pi, radians, sin, tau
from pathlib import Path
import argparse
import sys

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from figure import configure, studio
from hair_studio import prepare


def setup(scene, actors, args):
    configure(scene)
    studio(scene)
    scene.render.image_settings.compression = 15
    scene.cycles.samples = 6 if args.draft else 12 if args.orbit else 36
    scene.render.resolution_percentage = 50 if args.draft else 100
    scene.camera.location = (0, -8, 1.42)
    scene.view_settings.exposure = -.17
    # Narrow reflections in the gold, a broader vertical wash on the silk.
    boxes = {
        "Key": ((-1.87,-3.08,3.81), 281, 1.97, 2.76),
        "Softbox": ((2.57,-2.69,1.57), 122, 1.8, 2.83),
        "Silk": ((-1.37,1.08,2.30), 91, .41, 2.13),
        "Rim": ((1.39,1.17,2.42), 133, .54, 1.88),
        "Eye light": ((-.1,-2.45,2.25), 18, .38, .38)
    }
    for obj in scene.objects:
        if obj.type == "LIGHT" and obj.name in boxes:
            pos, watts, width, height = boxes[obj.name]
            obj.location = pos
            obj.data.energy = watts
            obj.data.shape = "RECTANGLE"
            obj.data.size, obj.data.size_y = width, height
            obj.rotation_euler = (Vector((0,0,1.29))-obj.location).to_track_quat("-Z","Y").to_euler()
        if obj.type == "CURVES" and "Individual strands" in obj.modifiers:
            if args.workshop:
                continue
            mod = obj.modifiers["Individual strands"]
            key = mod.node_group.interface.items_tree["Strands per guide"].identifier
            mod[key] = min(mod[key], 2 if args.draft else 4 if args.orbit else 10)
            obj.update_tag()
    for rig in actors:
        for bone in rig.pose.bones:
            bone.matrix_basis = Matrix.Identity(4)
            bone.rotation_mode = "QUATERNION"
            if "curl" in bone.bone:
                bone.rotation_quaternion = Quaternion().slerp(Quaternion(bone.bone["curl"]), .18)


def pose(rig, sign, angle, spacing, phase):
    # The near arm hangs loose and the far elbow opens the silhouette.
    x = rig.data.bones["Pelvis"].head_local.x
    rig.matrix_world = (Matrix.Translation((-sign*spacing,0,0)) @
                        Matrix.Rotation(angle*sign, 4, "Z") @ Matrix.Translation((-x,0,0)))
    def turn(name, a, b=0, c=0):
        bone = rig.pose.bones.get(name)
        if bone:
            bone.rotation_quaternion = Euler(tuple(map(radians, (a,b,c)))).to_quaternion()
    turn("Head", 1., sign*5., -sign*3.4)
    turn("Chest", 0., -sign*4., sign*1.2)
    for s, suffix in ((-1, ".R"), (1, ".L")):
        near = s != sign
        turn("UpperArm"+suffix, 6 if near else 8, 8*s, s*(4 if near else 8))
        turn("Forearm"+suffix, -13 if near else -32, 5*s, 0)
        turn("Hand"+suffix, 3, -7*s, -4*s)
        turn("Robe"+suffix, 7+1.7*sin(phase*2+s), s*2, -s*(1+1.4*cos(phase)))
        turn("RobeTip"+suffix, -3+2*sin(phase*2+s-.5), 0, s*2)
    for suffix, s in (("",0),(".L",1),(".R",-1)):
        turn("Hair"+suffix, 3+1.6*sin(phase*2+.2*s), 0, sign*6+s*.85)
        turn("HairTip"+suffix, 1.7*cos(phase*2+.2*s), 0, sign*2)


def workshop(scene, actors, out):
    """Open a dressed pair, with each outfit divided into editable collections."""
    target = out / "wardrobe.blend"
    if target.exists():
        raise FileExistsError(target)
    scene.name = "Twin Moons • Wardrobe"
    scene.timeline_markers.clear()
    scene.frame_end = 120
    scene.render.filepath = "//portraits/wardrobe"
    scene.cycles.device = "CPU"
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.samples = 24
    scene.render.resolution_percentage = 66

    def folder(title, parent):
        group = bpy.data.collections.new(title)
        parent.children.link(group)
        return group

    def move(obj, group):
        for old in list(obj.users_collection):
            old.objects.unlink(obj)
        group.objects.link(obj)

    studio_group = folder("Studio", scene.collection)
    for index, rig in enumerate(actors):
        root = folder(("Tuyết Lan", "Hồng Liên")[index], scene.collection)
        move(rig, root)
        rig.show_in_front = True
        prefix = ("A", "B")[index]+" · "
        groups = {
            "Silk": ("Tunic", "Collar", "Sleeves", "Skirt", "Train"),
            "Metalwork": ("Armor", "Bracers", "Belt", "Boots"),
            "Base": ("Body", "Trousers", "Portrait", "Globe.L", "Globe.R"),
            "Hair and jewels": ("Hair", "Strands", "Crown", "Earrings")
        }
        for label, parts in groups.items():
            group = folder(prefix+label, root)
            for part in parts:
                obj = scene.objects.get(rig.name+" "+part)
                if obj:
                    move(obj, group)
    for obj in list(scene.objects):
        if not obj.name.startswith("Fighter."):
            move(obj, studio_group)
            obj.hide_select = True
    for group in list(bpy.data.collections):
        if not group.objects and not group.children:
            bpy.data.collections.remove(group)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = scene.objects["Fighter.A Tunic"]
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.overlay.show_overlays = False
                space.shading.type = "SOLID"
                space.shading.color_type = "TEXTURE"
                view = space.region_3d
                view.view_perspective = "ORTHO"
                view.view_distance = 3.24
                view.view_location = (0, 0, 1)
                view.view_rotation = Euler((pi/2, 0, 0)).to_quaternion()
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)


def main():
    if not bpy.app.background:
        raise RuntimeError("Open the duel in a separate Blender background process")
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--optix", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--orbit", action="store_true")
    mode.add_argument("--workshop", action="store_true")
    mode.add_argument("--layers", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    args.out.mkdir(exist_ok=True, parents=True)
    scene = bpy.context.scene
    scene.frame_set(1)
    actors = prepare(scene)
    setup(scene, actors, args)
    shots = [("pair", 1920, 1920, 2.23, 1.002, .518, 12),
             ("silk", 2560, 1440, 1.816, 1.345, .49, 11),
             ("back", 1920, 1920, 2.23, 1.002, .521, 158)]
    if args.orbit:
        shots = [(f"orbit-{i:03d}", 1080, 1080, 2.23, 1.002, .518, 12+i*3) for i in range(120)]
    if args.layers:
        stages = [
            {"Body", "Hair", "Strands", "Portrait", "Globe.L", "Globe.R"},
            {"Trousers", "Boots", "Tunic", "Collar", "Skirt", "Sleeves"},
            {"Train", "Belt", "Bracers"},
            {"Crown", "Armor", "Earrings"},
        ]
        shots = [(f"layer-{i}", 1200, 1200, 2.23, 1.002, .518, 12) for i in range(len(stages))]
        scene.cycles.samples = 18
    for index, (name, w, h, span, target, sep, turn) in enumerate(shots):
        if args.layers:
            show = set.union(*stages[:index+1])
            for obj in scene.objects:
                if obj.type in ("MESH","CURVES") and obj.name.startswith("Fighter."):
                    obj.hide_render = obj.name.split()[-1] not in show
        for actor, sign in zip(actors, (1,-1)):
            pose(actor, sign, radians(turn), sep, tau*index/120 if args.orbit else 0.)
        scene.camera.data.ortho_scale = span
        scene.camera.rotation_euler = (Vector((0,0,target))-scene.camera.location).to_track_quat("-Z","Y").to_euler()
        scene.render.resolution_x, scene.render.resolution_y = w, h
        bpy.context.view_layer.update()
        if args.workshop:
            workshop(scene, actors, args.out)
            return
        scene.render.filepath = str(args.out.resolve()/(name+".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
