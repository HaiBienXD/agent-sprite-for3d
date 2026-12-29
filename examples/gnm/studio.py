"""Render portraits from the GNM duel in a disposable Blender session.

blender -b --factory-startup --disable-autoexec duel.blend -P studio.py -- proof
Use --turn for the moving camera or --angles for five stills per character.
Add --optix for a compatible NVIDIA GPU.
"""
from math import cos, sin, tau
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector


def turntable(rigs, parts, render, scene):
    """Orbit each head while sampling expression keys from the actual duel."""
    scene.cycles.samples = 16
    if scene.cycles.device == "GPU":
        scene.cycles.denoiser = "OPTIX"
    scene.render.image_settings.compression = 15
    for label, rig, sign in zip(("tuyet-lan", "hong-lien"), rigs, (1, -1)):
        rig.animation_data_clear()
        rig.matrix_world = Matrix.Identity(4)
        for bone in rig.pose.bones:
            bone.matrix_basis = Matrix.Identity(4)
        group = [obj for name, obj in parts[rig].items() if name not in ("Sword", "Silk")]
        for obj in group:
            obj.hide_render = False
        eye = rig.data.bones["Eye.R"].head_local.z
        for f in range(72):
            # Hold neutral before the next blink so the studio loop closes.
            scene.frame_set(min(f + 1, 67))
            phase = tau*f/72
            angle = sign*(.28 - .76*sin(phase))
            gaze = sign*.16*sin(phase+.5)
            for side in (".L", ".R"):
                bone = rig.pose.bones["Eye"+side]
                bone.rotation_mode = "XYZ"
                bone.rotation_euler = (-.04*cos(phase), 0, gaze)
            bpy.context.view_layer.update()
            render(f"{label}-{f:03d}", 720, 864, .445,
                   Vector((0, -.024, eye+.005)), (-sin(angle), -cos(angle), .045))
        for obj in group:
            obj.hide_render = True


def studio():
    if not bpy.app.background:
        raise RuntimeError("Use a background Blender process for studio renders")
    out = Path(sys.argv[sys.argv.index("--")+1]).resolve()
    out.mkdir(exist_ok=True,parents=True)
    sc = bpy.context.scene
    sc.frame_set(1)
    rigs = [sc.objects["Fighter."+tag] for tag in "AB"]
    parts = {rig:{obj.name.split()[-1]:obj for obj in sc.objects
                  if obj.type=="MESH" and obj.find_armature()==rig} for rig in rigs}
    # The original effects have animated render visibility. Keep those
    # tracks out of the studio, including at the three impact frames.
    keep = set(rigs).union(*(group.values() for group in parts.values()))
    for o in list(sc.objects):
        if o in keep:
            o.hide_render = True
        else:
            bpy.data.objects.remove(o, do_unlink=True)
    sc.view_settings.exposure = 0
    sc.render.use_compositing = False
    sc.render.use_persistent_data = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.resolution_percentage = 100
    sc.cycles.samples = 18
    if "--optix" in sys.argv:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type=="OPTIX"
        sc.cycles.device = "GPU"
    sc.cycles.max_bounces = 3
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.use_denoising = True
    sc.world = bpy.data.worlds.new("Studio")
    sc.world.color = (.022,.033,.068)
    bpy.ops.object.camera_add()
    cam = sc.camera = bpy.context.object
    cam.data.type = "ORTHO"
    def light(loc,energy,color,size):
        bpy.ops.object.light_add(type="AREA",location=loc)
        a=bpy.context.object
        a.data.energy=energy
        a.data.shape="DISK"
        a.data.size=size
        a.data.color=color
        a.rotation_euler=(Vector((0,0,1.3))-a.location).to_track_quat("-Z","Y").to_euler()
    light((1.8,-3.2,3.4),295,(1,.843,.773),2.9)
    light((-2.5,-2.1,1.7),70,(.52,.74,1),2.4)
    light((-.55,-2.1,2.3),23,(1,.96,.92),.30)
    light((-.95,.97,2.7),119,(1,.66,.4),1.45)
    light((1.5,1.1,1.1),85,(.26,.56,1),1.6)
    def render(name,width,height,span,goal,view):
        sc.render.resolution_x,sc.render.resolution_y=width,height
        cam.data.ortho_scale=span
        cam.location=goal+Vector(view).normalized()*5
        cam.rotation_euler=(goal-cam.location).to_track_quat("-Z","Y").to_euler()
        sc.render.filepath=str(out/(name+".png"))
        bpy.ops.render.render(write_still=True)
    if "--angles" in sys.argv and sc.cycles.device == "GPU":
        sc.cycles.denoiser = "OPTIX"
    if "--turn" in sys.argv:
        return turntable(rigs, parts, render, sc)
    # The stills use rest meshes with the first frame of facial expression.
    levels = [("Body","Portrait","Globe.L","Globe.R"), ("Hair","Trousers","Boots"), ("Tunic","Collar","Sleeves","Bracers"),
              ("Belt","Armor","Crown","Earrings")]
    for label,rig in zip(("tuyet-lan","hong-lien"),rigs):
        close=[]
        for key in sum(levels,()):
            if key not in parts[rig]:
                continue
            obj=bpy.data.objects.new(key+" close",parts[rig][key].data)
            sc.collection.objects.link(obj)
            close.append(obj)
        eye=rig.data.bones["UpperLid.R"].head_local.z
        if "--angles" in sys.argv:
            for index, angle in enumerate((2, 1, 0, -1, -2)):
                yaw = tau*angle/8
                render(f"{label}-view-{index}", 512, 576, .518,
                       Vector((0, -.006, eye+.028)), (sin(yaw), -cos(yaw), .026))
        else:
            render(label+"-portrait",760,920,.54,Vector((0,-.012,eye+.026)),
                   ((-.32 if label=="tuyet-lan" else .32),-1,.072))
        for obj in close:
            obj.hide_render=True


if __name__=="__main__":
    studio()
