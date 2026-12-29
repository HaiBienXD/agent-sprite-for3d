"""Articulated eyes for portrait sculpts and fitted heads. Units use half eye spacing."""
from math import pi, sin, cos
import bpy
import bmesh
import numpy as np
from mathutils import Vector


SIDES = ((".L", 1), (".R", -1))
PIVOT, DEPTH, RADIUS = .88, 2.075, .695


def bind(rig, pivots):
    """Use forward-pointing local Y, world up Z, and horizontal X."""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        bones = rig.data.edit_bones
        for side, center in pivots.items():
            bone = bones.new("Eye"+side)
            bone.head = center
            bone.tail = Vector(center) + Vector((0, -.57*rig["eye_unit"], 0))
            bone.parent = bones["Head"]
            bone.align_roll(Vector((0,0,1)))
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def open_lids(n, m, x, t, d, tilt=0.):
    """Reshape rings around two almond apertures, with extra clearance for blinks."""
    from human_face import _smooth
    grid = np.arange(n*m).reshape(m,n)
    rows = t[::n].copy()
    mid = int(np.argmin(abs(rows-.035)))
    top, bottom = mid-4, mid+4
    remove, weights, rims = [], {}, []
    for side, sign in SIDES:
        # The face grid wraps around the back. Use only the anterior arc.
        section = grid[mid, :n//4] if sign>0 else grid[mid, :-n//4:-1]
        left, right = [int(np.argmin(abs(x[section]*sign-k))) for k in (.53,1.47)]
        indices = grid[:, (np.arange(left-5, right+6)*sign) % n]
        begin = 5
        end = begin+right-left
        u = np.linspace(-1,1,right-left+1)
        fullness = (1-u*u).clip(0,1)**.72
        # A continuous lash line with a narrow opening at each canthus.
        middle = .051-(.076+tilt)*u+.014*u*u
        lid = .122*fullness + .004
        for col in range(begin,end+1):
            k = col-begin
            a, b = middle[k]-lid[k], middle[k]+lid[k]
            ids = indices[:,col]
            t[ids] = np.interp(rows, [rows[0],-.53,rows[top],rows[bottom],.55,rows[-1]],
                               [rows[0],-.53,a,b,.55,rows[-1]])
            center = .99+.46*u[k]
            factor = _smooth((.565-np.abs(rows-.035))/.31)
            x[ids] += factor*(sign*center-x[ids])
        # Continue the corner slope into the skin. The two central rings
        # are removed after assigning UVs, color and deformation weights.
        for edge, direction in ((begin,-1),(end,1)):
            for step in range(1,5):
                ids = indices[:,edge+direction*step]
                t[ids] += (t[indices[:,edge]]-rows)*(.81,.51,.26,.085)[step-1]
        opening = indices[top:bottom,begin:end+1]
        rims.append((indices[top,begin:end+1],indices[bottom,begin:end+1]))
        remove.extend(np.minimum(opening[:,:-1],opening[:,1:]).ravel().tolist())
        local = sign*x
        u = (local-.99)/.46
        line = t - (.051-(.076+tilt)*u+.014*u*u)
        rad = RADIUS**2-(local-PIVOT)**2-t**2
        front = (d>1.5) & (rad>0)
        depth = DEPTH+np.sqrt(np.maximum(0,rad))
        clearance = .029 + .016*_smooth((np.abs(line)-.14)/.085)
        zone = _smooth((.75-abs(local-1))/.32)*_smooth((.48-abs(line))/.30)
        d[front] = np.maximum((depth+clearance)[front],
                              (d+(depth+clearance-d)*zone*.82)[front])
        for label, edge, sense in (("UpperLid",top,-1),("LowerLid",bottom,1)):
            influence = np.zeros_like(t)
            for step, f in enumerate((1.,1.,.92,.81,.65,.48,.30,.14,.05)):
                influence[indices[edge+sense*step,begin:end+1]] = fullness*f
            weights[label+side] = influence
    return {"faces":remove, "weights":weights, "rims":rims}


def _iris_color(ref, fit, sign):
    """Estimate iris color from pigment below the pupil, avoiding the upper lashes."""
    from human_face import _linear
    mid, eye, unit, width, height = fit[-1]
    pixels = getattr(ref,"face_pixels",ref.pixels)
    x = np.clip(np.rint(mid+unit*(sign+np.linspace(-.105,.105,13))).astype(int),0,width-1)
    y = np.clip(np.rint(eye+unit*np.linspace(.081,.15,7)).astype(int),0,height-1)
    color = _linear(np.median(pixels[::-1][y[:,None],x,:3],axis=(0,1)))
    return np.clip(color*.70 + .008, .011, .28)


def _globe(rig, ref, fit, side, sign, center):
    """Color the globe in local space, with a pupil, radial fibers and limbal ring."""
    from image_mesh import _back_material
    from human_face import _smooth
    unit = fit[2]
    pigment = _iris_color(ref,fit,sign)
    label = "Globe"+side
    azimuths = 96
    phase = np.arange(azimuths)*(2*pi/azimuths)
    # Extra radial rings give the pupil and outer iris a crisp outline.
    rings = np.r_[np.linspace(.018,.345,28), np.linspace(.369,pi-.06,30)]
    angle = np.repeat(rings, azimuths)
    phi = np.tile(phase,len(rings))
    radius = RADIUS*np.sin(angle)
    x,y,z = radius*np.cos(phi), -RADIUS*np.cos(angle), radius*np.sin(phi)
    # Offset the visual axis relative to the globe center, retaining parallel gaze.
    yaw = sign*np.arcsin((1-PIVOT)/RADIUS)
    points = np.column_stack((x*cos(yaw)-y*sin(yaw), x*sin(yaw)+y*cos(yaw), z))
    points = np.vstack((points, [RADIUS*sin(yaw),-RADIUS*cos(yaw),0],
                        [-RADIUS*sin(yaw),RADIUS*cos(yaw),0]))
    points = np.asarray(center) + points*unit
    a = np.arange(len(phi)-azimuths)
    b = a+1-azimuths*((a+1)%azimuths==0)
    faces = np.column_stack((a,a+azimuths,b+azimuths,b)).tolist()
    base = len(phi)-azimuths
    for i in range(azimuths):
        j = (i+1)%azimuths
        faces.extend(((len(phi),i,j),(len(phi)+1,base+j,base+i)))
    mesh = bpy.data.meshes.new(label)
    mesh.from_pydata(points.tolist(),[],faces)
    mesh.update()
    mesh.polygons.foreach_set("use_smooth", [True]*len(faces))
    obj = bpy.data.objects.new(label,mesh)
    bpy.context.scene.collection.objects.link(obj)
    mat = _back_material()
    mat.name = "Iris"+side
    inputs = mat.node_tree.nodes.get("Principled BSDF").inputs
    inputs["Roughness"].default_value = .207
    mesh.materials.append(mat)
    radial = angle/.337
    fiber = 1+.17*np.sin(39*phi+radial)+.12*np.cos(23*phi-2*radial)+.08*np.cos(71*phi)
    iris = pigment[None,:] * (fiber*(1.1-.35*np.sin(phi)))[:,None]
    iris *= (1-.92*_smooth((radial-.66)/.30))[:,None]
    pupil = np.array((.006,.004,.007))
    iris = pupil+_smooth((radial-.355)/.09)[:,None]*(iris-pupil)
    white = np.array((.41,.338,.319))
    iris += _smooth((radial-.95)/.085)[:,None]*(white-iris)
    # A falloff toward the limbus and upper lid gives the eye a wet edge
    # even under the flat ambient lighting common to game previews.
    shade = .20+.80*_smooth((.067-z-.14*abs(x)+sign*.085*x)/.196)
    iris *= (shade*(1-.46*_smooth((abs(x)-.15)/.31)))[:,None]
    for dx,dz,strength,size in ((-.059,.021,1.24,.017),(-.018,.025,.46,.010)):
        glint = np.exp(-((x-dx)**2+(z-dz)**2)/size**2)*(angle<.2)
        iris += (strength*glint)[:,None]
    colors = np.ones((len(points),4),np.float32)
    colors[:,:3] = np.vstack((iris,pupil*.58,white))
    mesh.color_attributes.new(name="Rear",type="FLOAT_COLOR",domain="POINT").data.foreach_set(
        "color",colors.ravel())
    obj.vertex_groups.new(name="Eye"+side).add(list(range(len(points))),1.,"REPLACE")
    obj.modifiers.new("Skin","ARMATURE").object = rig


def finish(ref, rig, fit, portrait, sockets):
    mesh = portrait.data
    slots = len(mesh.materials)
    for name,color in (("Lash line",(.017,.007,.009)),("Waterline",(.31,.14,.117))):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        mat.diffuse_color = (*color,1)
        shader = mat.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = mat.diffuse_color
        shader.inputs["Roughness"].default_value = .45
        mesh.materials.append(mat)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    rims = [[ [bm.verts[i] for i in row] for row in pair ] for pair in sockets["rims"]]
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm,geom=[bm.faces[i] for i in sockets["faces"]],context="FACES")
    # Turn the rim inward to close the gap between moving lids and globe.
    # The upper edge projects slightly and tapers at both corners.
    groups = bm.verts.layers.deform.active
    for pair in rims:
        for edge,row in enumerate(pair):
            prev = row
            for back,height in ((-.017,-.023),(.026,-.026),(.09,-.013)):
                current = []
                for i,v in enumerate(row):
                    falloff = sin(pi*i/(len(row)-1))**.56
                    shift = height*falloff*(1 if edge==0 else -.42)
                    w = bm.verts.new(v.co+Vector((0,back,shift))*fit[2],v)
                    for group,weight in v[groups].items():
                        w[groups][group] = weight
                    current.append(w)
                for i in range(len(row)-1):
                    a,b = prev[i:i+2]
                    loop = next(iter(bm.edges.get((a,b)).link_loops))
                    verts = (a,b,current[i+1],current[i])
                    face = bm.faces.new(verts[::-1] if loop.vert==a else verts)
                    face.material_index = slots+edge
                    face.smooth = True
                prev = current
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    cx, eye, unit = fit[:3]
    pivots = {side:Vector((cx+sign*PIVOT*unit,-DEPTH*unit,eye)) for side,sign in SIDES}
    bind(rig,pivots)
    for side,sign in SIDES:
        _globe(rig,ref,fit,side,sign,pivots[side])
    rig["sculpted_lids"] = True


def follow(rig, target, frame, previous):
    """Keep both eyes on the opposing fighter within a comfortable angular range."""
    from math import atan2, hypot
    bones = rig.pose.bones
    if "Eye.L" not in bones:
        return
    head = bones["Head"]
    basis = rig.matrix_world @ head.matrix @ head.bone.matrix_local.inverted()
    goal = basis.inverted() @ target
    center = (bones["Eye.L"].bone.head_local+bones["Eye.R"].bone.head_local)*.5
    x,y,z = goal-center
    # Settle back to neutral when the opponent crosses behind the performer.
    front = np.clip(-y/max(.01,hypot(x,y))+.26,0,1)
    h = float(np.clip(atan2(x,-y),-.19,.19)*front)
    v = float(np.clip(-atan2(z,hypot(x,y)),-.105,.118)*front)
    if previous is not None:
        h, v = .58*h+.42*previous[0], .58*v+.42*previous[1]
    convergence = min(.019,rig["eye_unit"]/max(1.,(goal-center).length))
    for side,sign in SIDES:
        bone = bones["Eye"+side]
        bone.rotation_mode = "XYZ"
        bone.rotation_euler = (v,0,h-sign*convergence)
        bone.keyframe_insert("rotation_euler",frame=frame)
    return h,v
