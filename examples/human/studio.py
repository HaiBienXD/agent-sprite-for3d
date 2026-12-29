"""Render a layer breakdown from duel.blend in a disposable Blender process.

blender -b --factory-startup --disable-autoexec duel.blend -P studio.py -- proof
"""
import math
from pathlib import Path
import sys

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector


def standing_pose(sc,rig):
    """Set the fourth study in a quiet stance, keeping the animated rig untouched."""
    stand=rig.copy()
    stand.data=rig.data.copy()
    stand.animation_data_clear()
    sc.collection.objects.link(stand)
    stand.matrix_world=Matrix.Translation((1.515,0,0)) @ Matrix.Rotation(math.radians(-27),4,"Z")
    angles={"Chest":(1,6,-2), "Head":(2,15,4),
            "UpperArm.L":(3,-6,14), "Forearm.L":(-16,0,-2),
            "UpperArm.R":(5,2,-10), "Forearm.R":(-28,-9,2),
            "Thigh.L":(-6,2,0), "Shin.L":(9,0,0), "Foot.L":(-3,0,0)}
    fingers={"Thumb":.22,"Index":.17,"Middle":.24,"Ring":.33,"Pinky":.39}
    for bone in stand.pose.bones:
        bone.matrix_basis=Matrix.Identity(4)
        bone.rotation_mode="QUATERNION"
        if bone.name in angles:
            bone.rotation_quaternion=Euler(tuple(map(math.radians,angles[bone.name]))).to_quaternion()
        elif "curl" in bone.bone:
            amount=fingers[bone.name.split(".")[0]]
            bone.rotation_quaternion=Quaternion().slerp(Quaternion(bone.bone["curl"]),amount)
    return stand


def glance(rigs, parts, render, sc):
    """Stage both faces at the same scale in a single fixed-camera take."""
    sc.cycles.samples = 16
    if sc.cycles.device == "GPU":
        sc.cycles.denoiser = "OPTIX"
    sc.render.image_settings.compression = 12
    origins = []
    for i,rig in enumerate(rigs):
        rig.animation_data_clear()
        for bone in rig.pose.bones:
            bone.matrix_basis = Matrix.Identity(4)
        for key,obj in parts[rig].items():
            if key in ("Portrait","Globe.L","Globe.R","Hair","Earrings","Crown"):
                obj.hide_render=False
        left,right = (rig.data.bones["Eye"+side].head_local for side in (".L",".R"))
        center = (left+right)*.5
        sign = 1-2*i
        goal = Vector((-.124*sign,0,1.64))
        origins.append((rig,center,goal,sign))

    def ease(f,start,stop):
        t = min(1.,max(0.,(f-start)/(stop-start)))
        return t*t*(3-2*t)

    for frame in range(54):
        for rig,center,goal,sign in origins:
            f = frame-(2 if sign<0 else 0)
            gaze = ease(f,3,6) - 1.65*ease(f,21,25) + .65*ease(f,38,42)
            turn = ease(f,6,14) - 1.44*ease(f,25,33) + .44*ease(f,41,51)
            blink = ease(f,20,22)-ease(f,22,25)
            rig.matrix_world = (Matrix.Translation(goal) @ Matrix.Rotation(sign*(.063+.082*turn),4,"Z")
                                @ Matrix.Translation(-center))
            for side in (".L",".R"):
                eye = rig.pose.bones["Eye"+side]
                eye.rotation_mode = "XYZ"
                eye.rotation_euler = (.046*gaze,0,sign*(.23*gaze-.065*turn))
                for name,delta in (("UpperLid",-.161*blink),("LowerLid",.067*blink),
                                   ("Brow",.031*gaze)):
                    rig.pose.bones[name+side].location.y = delta*rig["eye_unit"]
        bpy.context.view_layer.update()
        render("gaze-%03d"%frame,1280,320,.496,Vector((0,0,1.638)),(0,-1,.017))


def studio():
    if not bpy.app.background:
        raise RuntimeError("Use a background Blender process for studio renders")
    out = Path(sys.argv[sys.argv.index("--")+1]).resolve()
    out.mkdir(exist_ok=True,parents=True)
    sc = bpy.context.scene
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
    light((-.95,.97,2.7),119,(1,.66,.4),1.45)
    light((1.5,1.1,1.1),85,(.26,.56,1),1.6)
    def render(name,width,height,span,goal,view):
        sc.render.resolution_x,sc.render.resolution_y=width,height
        cam.data.ortho_scale=span
        cam.location=goal+Vector(view).normalized()*5
        cam.rotation_euler=(goal-cam.location).to_track_quat("-Z","Y").to_euler()
        sc.render.filepath=str(out/(name+".png"))
        bpy.ops.render.render(write_still=True)
    if "--gaze" in sys.argv:
        return glance(rigs,parts,render,sc)
    # Each study links to the same surfaces. The final one uses a posed armature.
    levels = [("Body","Portrait","Globe.L","Globe.R"), ("Hair","Trousers","Boots"), ("Tunic","Bracers"),
              ("Belt","Armor","Crown","Earrings")]
    for label,rig in zip(("tuyet-lan","hong-lien"),rigs):
        stand = standing_pose(sc,rig)
        visible = []
        for i,group in enumerate(levels):
            for key in sum(levels[:i+1],()):
                if key not in parts[rig]:
                    continue
                obj=bpy.data.objects.new(key+" study",parts[rig][key].data)
                sc.collection.objects.link(obj)
                if i==3:
                    obj.parent=stand
                    obj.modifiers.new("Skin","ARMATURE").object=stand
                else:
                    obj.location.x=(i-1.5)*1.01
                    obj.rotation_euler.z=math.radians((28,-16,12)[i])
                visible.append(obj)
        render(label+"-layers",1920,1024,4.18,Vector((0,0,1)),(0,-1,.042))
        for obj in visible:
            obj.hide_render=True
        close=[]
        for key in sum(levels,()):
            if key not in parts[rig]:
                continue
            obj=bpy.data.objects.new(key+" close",parts[rig][key].data)
            sc.collection.objects.link(obj)
            close.append(obj)
        eye=rig.data.bones["UpperLid.R"].head_local.z
        render(label+"-portrait",760,920,.54,Vector((0,-.012,eye+.026)),
               ((-.32 if label=="tuyet-lan" else .32),-1,.072))
        for obj in close:
            obj.hide_render=True
    # Sample fingers and hilt directly from the animated armatures.
    for rig,frame,side,offset,name in ((rigs[0],17,".R",(.26,-.27,.11),"grip"),
                                      (rigs[1],130,".L",(.25,-.065,.015),"seal")):
        sc.frame_set(frame)
        for obj in parts[rig].values():
            obj.hide_render=False
        bone=rig.pose.bones["Hand"+side]
        basis=rig.matrix_world @ bone.matrix @ bone.bone.matrix_local.inverted()
        goal=rig.matrix_world @ bone.head.lerp(bone.tail,.69)
        if name=="seal":
            # Face the back of the raised hand from outside the shoulder.
            tip=rig.pose.bones["Middle.03.L"].tail
            goal=rig.matrix_world @ bone.head.lerp(tip,.49)
            view=Vector(offset)
        else:
            view=basis.to_quaternion() @ Vector(offset)
        render(name,760,460,.36 if name=="seal" else .34,goal,view)
        for obj in parts[rig].values():
            obj.hide_render=True


if __name__=="__main__":
    studio()
