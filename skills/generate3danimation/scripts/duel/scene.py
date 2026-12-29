"""Build the editable short for the forge3d duel command."""
from math import cos, sin, radians, exp
from pathlib import Path
import sys

import bpy
from mathutils import Vector, Quaternion

HERE = Path(__file__).resolve().parent
MODEL = HERE.parents[2] / "generate3dmodel" / "scripts"
if not (MODEL / "cultivator.py").is_file():
    raise FileNotFoundError("Install generate3dmodel beside generate3danimation to build the duel.")
sys.path.insert(0, str(MODEL))
import cultivator
from . import arena, spirits
from .choreography import between, pose, HITS
from .hair_motion import FollowThrough


def camera(scene, sources):
    data = bpy.data.cameras.new("Moon gate")
    cam = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    data.clip_end = 500
    data.lens = 45
    cam.rotation_mode = "QUATERNION"
    human = bool(sources and all(s.get("human") for s in sources))
    if human:
        data.dof.use_dof = True
        data.dof.aperture_blades = 8
    # Frame, yaw, camera distance, lens height, subject X, subject Z, roll.
    track = [
        (1, -16, 8.6, 1.35, 0, 1.08, 0), (11, -3, 7.15, 1.29, 0, 1.21, 0),
        (17, -6, 6.15, 1.00, 0, 1.09, -2), (21, -2, 6.13, 1.12, 0, 1.07, -2),
        (31, 17, 6.83, 2.19, 0, .95, 4), (37, 14, 6.65, 1.86, 0, .94, 4),
        (47, 0, 8.65, .88, 0, 1.1, 0),
        (55, -6, 8.90, 1.76, 0, 2.1, -3), (66, -15, 8.58, 2.12, 0, 2.62, -4),
        (75, -9, 7.85, 3.06, 0, 3.05, 0), (83, 7, 6.72, 2.72, 0, 2.93, 2),
        (90, 21, 6.9, 3.43, 0, 2.57, 1), (101, 16, 8.92, 2.82, 0, .95, 0),
        (107, 18, 8.00, 2.44, 0, 1.01, 0),
        (108, -52, 3.44, 1.4, 1.77, 1.38, -6), (119, -45, 6.95, 1.55, 1.95, 1.72, -4),
        (133, -37, 9.24, 1.75, 1.98, 1.88, 0),
        (134, 13, 9.75, 2.49, .37, 1.86, 2), (145, 6, 8.45, 1.15, -.1, 1.46, 4),
        (155, -7, 7.98, 1.93, -.32, 1.26, -3), (166, -14, 9.0, 2.9, -.46, 1.07, 0),
        (180, -7, 8.39, 1.59, -.48, .99, 0)]
    for f in range(1, scene.frame_end + 1):
        yaw, dist, h, x, z, tilt = between(f, track)
        # Let the defender lead the cut before revealing the whole stage.
        if sources and f <= 9 and sources[1]["rig"] == "biped":
            yaw, dist, h, x, z, tilt = between(f, [
                (1, -39, 2.84, 1.42, 1.77, 1.46, 3), (6, -28, 3.93, 1.02, 1.54, 1.13, 4),
                (9, -20, 5.40, 1.52, 1.23, 1.36, 1)])
        if sources and sources[0]["rig"] == "spine" and 108 <= f < 119:
            h, z = between(f, [(108, 1.16, .94), (119, 1.55, 1.72)])
        if human:
            # Let the camera take its focus from the live eye controls for
            # each opening gesture, then pull back to show the blade contact.
            close = (1 if f<=9 else 0 if 108<=f<119 else None)
            mix = 0.
            if close is not None:
                scene.frame_set(f)
                rig = scene.objects[sources[close]["fighter"]]
                eyes = [rig.pose.bones["UpperLid"+side].head for side in (".L",".R")]
                gaze = rig.matrix_world @ eyes[0].lerp(eyes[1],.5)
                seconds = (f-1)/8 if close else (f-108)/11
                mix = 1-seconds*seconds*(3-2*seconds)
                x += mix*(gaze.x-.085-x)
                z += mix*(gaze.z-.033-z)
                h += mix*(gaze.z-.02-h)
                yaw += mix*((-57 if close else -39)-yaw)
                dist += mix*((1.24 if close else 1.36)-dist)
            if 118<=f<=133:
                x -= .28*exp(-((f-129)/6)**2)
            data.dof.aperture_fstop = 2.35 - .53*mix
        shock = sum(exp(-.44*(f-k)) for k in (17, 32, 82, 144, 155) if f >= k)
        cam.location = (x + dist*sin(radians(yaw)), -dist*cos(radians(yaw)), h+.091*shock*cos(3*f))
        direction = Vector((x+.068*shock*sin(4*f), 0, z)) - cam.location
        if human:
            target = gaze-cam.location if mix else direction
            data.dof.focus_distance = direction.length*(1-mix)+target.dot(direction.normalized())*mix
            data.dof.keyframe_insert("focus_distance",frame=f)
            data.dof.keyframe_insert("aperture_fstop",frame=f)
        cam.rotation_quaternion = direction.to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), radians(tilt))
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)


def render_setup(scene):
    scene.render.engine = "CYCLES"
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.cycles.samples = 24
    scene.cycles.max_bounces = 3
    scene.cycles.use_denoising = True
    scene.render.use_persistent_data = True
    scene.render.filepath = "//frames/duel_"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    if scene.view_settings.view_transform == "AgX":
        scene.view_settings.look = "AgX - Medium High Contrast"
    if hasattr(scene, "compositing_node_group"):
        group = bpy.data.node_groups.new("Moonlight", "CompositorNodeTree")
        group.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        scene.compositing_node_group = group
        out = group.nodes.new("NodeGroupOutput")
    else:
        scene.use_nodes = True
        group = scene.node_tree
        group.nodes.clear()
        out = group.nodes.new("CompositorNodeComposite")
    image = group.nodes.new("CompositorNodeRLayers")
    halo = group.nodes.new("CompositorNodeGlare")
    if halo.inputs.get("Type"):
        halo.inputs["Type"].default_value = "Fog Glow"
        halo.inputs["Quality"].default_value = "Medium"
    else:
        halo.glare_type = "FOG_GLOW"
        halo.quality = "MEDIUM"
    if halo.inputs.get("Threshold"):
        halo.inputs["Threshold"].default_value = 1.25
        halo.inputs["Size"].default_value = .54
    else:
        halo.threshold = 1.25
        halo.size = 7
    image.location = (-350, 100)
    out.location = (290, 100)
    group.links.new(image.outputs["Image"], halo.inputs["Image"])
    group.links.new(halo.outputs["Image"], out.inputs[0])


def make(job, dest):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, 180
    render_setup(scene)
    sources = []
    if job.get("first"):
        from .fighters import fit
        fighters = []
        settings = scene.view_settings
        color = settings.view_transform, settings.look, settings.exposure
        designs = job.get("design") or (None, None)
        for i, key in enumerate(("first", "second")):
            fighter, info = fit(job[key], job["shape"][i], job["depth"], job["silk"], i, dest,
                                human=job.get("human", False), design=designs[i])
            fighters.append(fighter)
            sources.append(info)
        settings.view_transform, settings.look, settings.exposure = color
    else:
        fighters = [cultivator.make("jade"), cultivator.make("ember")]
    # Travel and heading are keyed on the armature objects. Keep each rest
    # mesh in its own character's space as they cross the stage.
    for obj in scene.objects:
        if obj.type == "MESH" and obj.find_armature() in fighters:
            obj.parent = obj.find_armature()
    tracks = [{}, {}]
    last_gaze = [None, None]
    hair = [FollowThrough(rig, scene.render.fps / scene.render.fps_base)
            for rig in fighters if rig.get("groom_motion") and "Hair" in rig.pose.bones]
    for f in range(1, 181):
        scene.frame_set(f)
        for i, fighter in enumerate(fighters):
            tracks[i][f] = pose(fighter, f, 1-2*i)
        # Sword locks may move the entire character. Sample the corrected
        # head path once, before the separate camera and contact passes.
        for follower in hair:
            follower.step(f)
        if job.get("human"):
            from human_eyes import follow
            bpy.context.view_layer.update()
            for i, fighter in enumerate(fighters):
                rival = fighters[1-i]
                target = rival.matrix_world @ rival.pose.bones["Head"].head
                target.z += .09
                last_gaze[i] = follow(fighter, target, f, last_gaze[i])
    # Re-evaluate the keyed rig throughout each sword lock. Check that the
    # contact point lies on both actual blades, not just within their reach.
    for start, end, hit in HITS:
        for f in range(start, end+1):
            scene.frame_set(f)
            for fighter, samples in zip(fighters, tracks):
                grip, tip = samples[f]
                blade = fighter.matrix_world @ fighter.pose.bones["Sword"].matrix
                actual = blade @ Vector((0, 0, -1.12))
                target = Vector(hit) - blade.translation
                axis = (actual-blade.translation).normalized()
                if ((actual-tip).length > .005 or (blade.translation-grip).length > .005
                        or target.cross(axis).length > .005 or not 0 <= target.dot(axis) <= 1.12):
                    raise RuntimeError(f"Check blade alignment at frame {f} for {fighter.name}")
    arena.build()
    if job.get("human"):
        # Gently cool the fill and hold the highlights on satin and hair.
        scene.world.color = (.031,.045,.096)
        for obj in scene.objects:
            if obj.type != "LIGHT":
                continue
            if obj.name.startswith("Lantern glow"):
                obj.data.energy *= .55
            elif obj.name == "Apricot fill":
                obj.data.energy = 221
            elif obj.name == "Cool key":
                obj.data.energy = 447
                obj.data.size = 3.15
            elif obj.name == "Moon rim":
                obj.data.energy = 618
        scene.view_settings.exposure = -.3
    spirits.build(tracks, frost=bool(sources))
    camera(scene, sources)
    if sources:
        from . import blossom
        blossom.build()
    for name, frame in (("Crossing blades", 1), ("Sword flight", 48), ("Thirteen swords", 108)):
        scene.timeline_markers.new(name, frame=frame)
    scene.frame_set(17)
    bpy.ops.object.select_all(action="DESELECT")
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "FILE_BROWSER" and area.spaces.active.params:
                params = area.spaces.active.params
                params.directory = b" "*len(params.directory)
                params.directory = b"//"
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.overlay.show_overlays = False
                space.region_3d.view_perspective = "CAMERA"
                space.shading.color_type = "TEXTURE" if sources else "MATERIAL"
    return scene, sources


def build(dest, job):
    from .export_pair import export
    scene, sources = make(job, dest)
    bpy.ops.wm.save_as_mainfile(filepath=str(dest / "duel.blend"), compress=True)
    export(dest / "duel.glb")
    return {
        "blender": bpy.app.version_string,
        "fps": scene.render.fps,
        "frames": scene.frame_end - scene.frame_start + 1,
        "shots": {m.name: m.frame for m in sorted(scene.timeline_markers, key=lambda m: m.frame)},
        "fighters": {o.name: len(o.data.bones) for o in scene.objects if o.type == "ARMATURE"},
        "clashes": [f for f, _, _ in HITS],
        **({"sources": sources} if sources else {}),
    }
