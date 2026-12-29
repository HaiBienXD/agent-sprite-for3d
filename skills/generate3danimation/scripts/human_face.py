"""Fit a stylized facial profile to the original front texture of an upright biped."""
from math import cos, sin, tau

import bmesh
import bpy
import numpy as np
from mathutils import Vector


def _smooth(v):
    v = np.clip(v, 0, 1)
    return v*v*(3-2*v)


def _linear(rgb):
    return np.where(rgb <= .04045, rgb/12.92, ((rgb+.055)/1.055)**2.4)


def features(ref):
    """Measure mirrored eye contrast and the lip line within the isolated head."""
    w, h = ref.image.size
    pixels = ref.pixels
    lo, hi, base, top = ref.bounds["head"]
    scale, cx, cy = ref.scale, ref.cx, ref.cy
    width = (hi-lo)*scale
    chin = cy - scale*base
    r = width*.17
    if width < 30 or top-base < .10 or width > (top-base)*scale*1.46:
        raise ValueError("Human detail needs a clear front-facing human head at least 30 pixels wide.")
    rgb = pixels[::-1, :, :3]
    gray = rgb @ np.array([.27,.56,.17], np.float32)

    def at(a, x, y):
        return a[np.rint(y).astype(int).clip(0,h-1), np.rint(x).astype(int).clip(0,w-1)]

    center = cx + scale*(lo+hi)*.5
    ys = np.linspace(max(cy-scale*top+.23*(top-base)*scale, chin-3.6*r), chin-1.75*r, 100)
    xx = np.linspace(.57, 1.37, 24)*r
    best = None
    for mid in np.linspace(center-.22*r, center+.22*r, 15):
        x = mid + np.array([-1, 1])[:, None]*xx
        y = ys[:, None, None]
        strip = at(gray,x,y)
        score = ((at(gray,x,y+.59*r)*.58+at(gray,x,y-.26*r)*.42-strip).mean(axis=2))
        contrast = score.mean(axis=1) - .4*np.abs(score[:,0]-score[:,1])
        contrast -= .04*((chin-ys)/r - 2.85)**2
        contrast -= .045*((mid-center)/r)**2
        i = contrast.argmax()
        if best is None or contrast[i] > best[0]:
            best = contrast[i], mid, ys[i]
    _, mid, lash = best
    eye = lash+.16*r
    # The lower face is more useful for scale than hair or a tall headdress.
    r = float(np.clip((chin-eye)/2.64, .86*r, 1.12*r))
    ys = np.linspace(eye+1.34*r, eye+2.04*r, 60)
    line = at(gray, mid+np.linspace(-.41,.41,16)*r,ys[:,None]).mean(axis=1)
    mouth = float((ys[(line+.15*((ys-eye)/r-1.72)**2).argmin()]-eye)/r)
    cheeks = at(rgb, mid+r*np.r_[-1.15:-.61:10j,.61:1.15:10j], eye+np.linspace(.43,.86,10)[:,None]*r)
    skin = np.clip(np.percentile(cheeks, 65, axis=(0,1)), .06, 1)
    return (mid-cx)/scale, (cy-eye)/scale, r/scale, mouth, _linear(skin), (mid,eye,r,w,h)


def portrait(ref, fit, marks, reference):
    """Map a high-resolution portrait to an existing full-body fit."""
    from pathlib import Path
    from zlib import crc32
    from image_mesh import _material
    path = Path(marks["image"])
    data = path.read_bytes()
    name = f"Face {crc32(data):08x}"
    image = bpy.data.images.get(name)
    if not image or not image.packed_file or image.packed_file.data != data:
        image = bpy.data.images.load(str(path), check_existing=False)
        image.name = name
        image.filepath_raw = " "*len(image.filepath_raw.encode())
        image.filepath_raw = "//"+reference+"-portrait"+path.suffix.lower()
        image.pack(data=data,data_len=len(data))
    w,h = image.size
    if not isinstance(marks["eyes"],list) or len(marks["eyes"])!=3:
        raise ValueError("Use eyes [left pupil x, right pupil x, shared y]")
    left,right,row = marks["eyes"]
    nose,lips,chin = marks["nose"], marks["lips"], marks["chin"]
    if (not all(type(k) in (float,int) for k in (left,right,row,nose,lips,chin))
            or not (0<left<right<w and 0<row<nose<lips<chin<=h)):
        raise ValueError("Portrait landmarks must be ordered and inside the source image")
    mid, unit = (left+right)*.5, (right-left)*.5
    ref.face_pixels = np.empty((h,w,4),np.float32)
    image.pixels.foreach_get(ref.face_pixels.ravel())
    ref.face_paint = _material(image)
    ref.face_paint.name = "Complexion"
    ref.landmarks = (nose, lips, chin)
    x = np.rint(mid+unit*np.r_[-1.07:-.5:20j,.5:1.07:20j]).astype(int).clip(0,w-1)
    y = np.rint(row+unit*np.linspace(.46,.92,30)).astype(int).clip(0,h-1)
    color = np.median(ref.face_pixels[::-1][y[:,None],x,:3],axis=(0,1))
    return (fit[0],fit[1]+.004,fit[2]*.937, 1.77, _linear(color), (mid,row,unit,w,h))


def _profile(x, t, mouth):
    """Front depth in half eye separations. t increases from brow to chin."""
    a = np.abs(x)
    def bell(center, width, level, height):
        return np.exp(-((a-center)/width)**2 - ((t-level)/height)**2)
    d = 2.93 - .156*a*a - .017*a**4
    d += .16*bell(0,1.9,-1.3,1.0) + .13*bell(1.06,.75,-.47,.235)
    d -= .186*bell(.98,.65,.04,.43)
    lid = t + (a-.99)*.12
    d += .154*bell(.98,.49,.035,.223) + .108*bell(1.12,.68,.58,.47)
    d += .039*np.exp(-((lid+.125)/.079)**2 - ((a-.98)/.48)**4)
    d -= .019*np.exp(-((lid+.245)/.052)**2 - ((a-.98)/.56)**4)
    d += .028*np.exp(-((lid-.202)/.093)**2 - ((a-.98)/.53)**4)
    # Glabella, nasal bridge, tip, wings and subnasal fold.
    nose = mouth*.645
    d += .075*bell(0,.41,-.22,.62) + .37*bell(0,.258,nose*.58,.70)
    d += .396*bell(0,.298,nose-.12,.247) + .116*bell(.26,.14,nose,.135)
    d -= .05*bell(.18,.07,nose+.06,.052)
    # Philtrum, lip volumes, labiomental fold and chin.
    d += .095*bell(0,.66,mouth,.42) - .028*bell(0,.07,mouth-.25,.16)
    d += .079*bell(.14,.29,mouth-.084,.093) + .106*bell(0,.435,mouth+.107,.11)
    d -= .031*bell(0,.55,mouth,.036) + .05*bell(0,.49,mouth+.36,.138)
    d += .076*bell(0,.60,mouth+.62,.27)
    d -= .23*_smooth((t-mouth-.12)/.9)
    return d


def _sculpt(ref, rig, fit):
    """Build a fresh skull from cross sections and measured landmarks."""
    cx, eye, r, mouth, skin, projection = fit
    # Each section gives height below the eyes, half width, front and back.
    # The displaced center line curls under the mandible and into the neck.
    levels = np.array([
        (-3.52,.18,.05,-.33), (-3.26,1.19,1.42,-1.63), (-2.65,1.92,2.36,-2.43),
        (-1.95,2.33,2.85,-2.84), (-1.28,2.46,3.02,-3.04), (-.64,2.40,3,-3.08),
        (0,2.30,2.93,-3), (.52,2.21,2.94,-2.78), (.94,2.06,2.94,-2.50),
        (1.28,1.85,2.95,-2.06), (1.55,1.72,2.94,-1.42), (1.82,1.53,2.9,-.60),
        (2.09,1.275,2.8,.14), (2.28,1.04,2.77,.70), (2.45,.77,2.71,1.32),
        (2.57,.562,2.63,1.72), (2.65,.33,2.5,2.03), (2.69,.055,2.35,2.26)])
    levels[-7:,0] += np.clip(mouth-1.72,-.13,.19)
    n, m = 200, 156
    rows = np.linspace(levels[0,0], levels[-1,0], m)
    def sample(v):
        y = np.interp(rows, levels[:,0], v)
        return np.convolve(np.pad(y,2,mode="edge"),[.06,.25,.38,.25,.06],mode="valid")
    width,front,back = map(sample,levels.T[1:])
    u = np.arange(n)*tau/n
    theta = u - .41*np.sin(u)
    t = np.repeat(rows, n)
    x = np.outer(width, np.sin(theta)).ravel()
    a = np.tile(np.cos(theta), m)
    d = (np.repeat(front+back,n) + np.repeat(front-back,n)*a)*.5
    blend = _smooth((t+2.65)/1.45)*_smooth((mouth+.95-t)/.68)
    blend *= _smooth((a-.08)/.83)*_smooth((2.15-abs(x))/.93)
    d += blend*(_profile(x, t, mouth)-d)
    # The same landmarks can describe distinct bone structure. Keep UVs
    # in the measured coordinate system when adjusting face breadth.
    jaw, bridge = getattr(ref, "structure", (1.,1.))
    shape = 1+(jaw-1)*_smooth((t-.35)/1.3)
    d += (bridge-1)*.77*np.exp(-((t-.81)/.59)**2-(x/.31)**2)
    design = getattr(ref, "design", {})
    sockets = None
    if getattr(ref,"eye_rig",False):
        import human_eyes
        sockets = human_eyes.open_lids(n, m, x, t, d, design.get("tilt",0.))
    # Keep the painted landmarks stationary in UV space while sculpting the
    # malar plane, mandible and lips. A gradual taper avoids a flat jaw hinge.
    cheek = design.get("cheeks",1.)-1
    fullness = _smooth((t-.24)/.52)*_smooth((1.92-t)/.97)
    shape += cheek*fullness
    height = t+(design.get("chin",1.)-1)*np.maximum(0.,t-.65)
    corners = np.exp(-((abs(x)-.56)/.29)**2-((t-mouth)/.35)**2)*_smooth(a)
    height -= design.get("smile",0.)*corners
    if sockets is not None:
        shape -= .057*_smooth((t-1.11)/.93)
        d += .056*fullness*np.exp(-((abs(x)-1.20)/.60)**2)*_smooth(a)
        d -= .074*_smooth((t-1.74)/.85)*_smooth(a)
        d -= .066*np.exp(-(x/.34)**2-((t-mouth*.645+.13)/.25)**2)
        d += .031*np.exp(-(x/.53)**2-((t-mouth-.065)/.10)**2)
    xyz = np.column_stack((cx+r*x*shape, -r*d, eye-r*height))
    i = np.arange(n*(m-1))
    j = i + 1 - n*(i%n == n-1)
    faces = np.column_stack((i, i+n, j+n, j)).tolist()
    faces.extend([list(range(n)), list(reversed(range(n*(m-1),n*m)))])
    surface = bpy.data.meshes.new("Portrait")
    surface.from_pydata(xyz.tolist(), [], faces)
    surface.update()
    surface.polygons.foreach_set("use_smooth", [True]*len(faces))
    skin_mat = getattr(ref,"face_paint",ref.paint).copy()
    skin_mat.name = "Portrait skin"
    shader = skin_mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = .49 if sockets is not None else .56
    sss = shader.inputs.get("Subsurface Weight") or shader.inputs.get("Subsurface")
    if sss is not None and "Subsurface Scale" in shader.inputs:
        sss.default_value = .145 if sockets is not None else .07
        shader.inputs["Subsurface Scale"].default_value = .0025 if sockets is not None else .0014
    surface.materials.append(skin_mat)
    surface.materials.append(ref.rear)
    eyes = skin_mat.copy()
    eyes.name = "Tear film"
    inputs = eyes.node_tree.nodes.get("Principled BSDF").inputs
    inputs["Roughness"].default_value = .235
    if "Subsurface Weight" in inputs:
        inputs["Subsurface Weight"].default_value = 0
    surface.materials.append(eyes)
    lips = skin_mat.copy()
    lips.name = "Lip satin"
    lips.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value = .366
    surface.materials.append(lips)
    # Sample original brow, eyes, nose and lips at the measured landmarks.
    # Limit lateral UVs at the jaw to stay inside the painted cheek.
    mid, row, unit, w, h = projection
    cap = np.interp(t, [-.40,.14,.72,1.06,1.4,1.7,2.15,2.46,2.7],
                       [2.17,2.12,1.80,1.54,1.23,.99,.75,.43,.23])
    edge = _smooth((abs(x)/cap-.76)/.35)
    tx = x + edge*(np.sign(x)*cap*.92-x)
    ty = t - .11*_smooth((t-2.14)/.46)
    if hasattr(ref, "landmarks"):
        nose,lips,chin = ref.landmarks
        # Register four horizontal landmarks independently. Perspective
        # foreshortens the chin more than the center of the face.
        y = np.interp(t,[-2.,0,.38,mouth*.645,mouth,2.42,2.74],
                     [row-2*unit,row,row+.38*unit,nose,lips,chin-.29*unit,chin-.06*unit])
        edge = np.interp(t,[-1.8,-1.1,-.38,0,.7,1.44,1.96,2.29,2.68],
                         [1.23,1.36,1.54,1.68,1.75,1.53,1.32,.98,.38])
        tx = np.sign(x)*np.minimum(abs(x),edge)
        uv = np.column_stack(((mid+unit*tx)/w, 1-y/h))
    else:
        uv = np.column_stack(((mid+unit*tx)/w, 1-(row+unit*ty)/h))
    if sockets is not None:
        # Keep the source sclera and its painted glints out of the new lids.
        # The color sampling follows the original lash line while the mesh
        # follows its own socket. Moving one should not expose a second iris.
        for top, bottom in sockets["rims"]:
            u = np.linspace(-1, 1, len(top))
            fade = (1-u*u).clip(0,1)**.55
            for rim, direction, amount in ((top,-1,.093),(bottom,1,.039)):
                for step in range(7):
                    ids = rim + direction*n*step
                    uv[ids,1] -= direction*amount*unit/h*fade*(1-step/7)**1.7
    corners = np.empty(len(surface.loops), np.int32)
    surface.loops.foreach_get("vertex_index", corners)
    surface.uv_layers.new(name="Reference").data.foreach_set("uv", uv[corners].astype('f').ravel())
    # Fade the edge of the portrait into sampled skin. The scalp under
    # the separate coiffure stays skin-colored when hair is hidden.
    pixels = getattr(ref,"face_pixels",ref.pixels)
    colors = _linear(pixels[np.clip((uv[:,1]*h).astype(int),0,h-1),
                                np.clip((uv[:,0]*w).astype(int),0,w-1),:3])
    def visibility(a, t):
        return _smooth((a-.48)/.27)*_smooth((t+1.72)/.86)*_smooth(
            (1.95-abs(x)-.41*_smooth(-t/.91))/.44)
    visible = visibility(a,t)
    if hasattr(ref,"landmarks"):
        visible = np.maximum(visible, _smooth((.94-abs(x))/.38)*_smooth((t+1.66)/.31)*_smooth(a/.7))
        visible *= _smooth((edge+.13-abs(x))/.30)
    color = skin + visible[:,None]*(colors-skin)
    back_faces = np.r_[np.minimum(visible[i],visible[j+n]) < .999, True, True]
    indices = back_faces.astype(np.int32)
    if hasattr(ref,"landmarks"):
        u = abs(x[i])-1
        v = t[i]+.14*u-.04
        if sockets is None:
            indices[:-2][((u/.457)**2+(v/.147)**2<1) & (a[i]>.55)] = 2
        indices[:-2][((x[i]/.582)**2+((t[i]-mouth)/.16)**2<1) & (a[i]>.7)] = 3
    surface.polygons.foreach_set("material_index", indices)
    rgba = np.ones((len(corners),4), np.float32)
    use = np.repeat(back_faces, [4]*len(i)+[n,n])
    rgba[use,:3] = color[corners[use]]
    surface.color_attributes.new(name="Rear",type="FLOAT_COLOR",domain="CORNER").data.foreach_set(
        "color", rgba.ravel())
    obj = bpy.data.objects.new("Portrait", surface)
    bpy.context.scene.collection.objects.link(obj)
    obj.vertex_groups.new(name="Head").add(list(range(n*m)),1,"REPLACE")
    obj.modifiers.new("Skin", "ARMATURE").object = rig
    if sockets is not None:
        ref.sockets = sockets
    return obj, (np.arange(n*m), x, t, d)


def _ears(body, fit):
    cx, eye, r, _, skin, _ = fit
    mesh = body.data
    slot = len(mesh.materials)
    for name, color in (("Auricle",skin), ("Concha",skin*np.array([.76,.50,.48]))):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        mat.diffuse_color = (*color, 1)
        shader = mat.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = mat.diffuse_color
        shader.inputs["Roughness"].default_value = .59
        mesh.materials.append(mat)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    deform = bm.verts.layers.deform.verify()
    index = body.vertex_groups["Head"].index
    for sign in (1,-1):
        rings = []
        # A recessed concha, raised helix and lobe. Turn slightly outward.
        for size, lateral in ((.05,.14),(.29,.12),(.48,.18),(.6,.27),(.71,.22),
                              (.8,.255),(.89,.32),(.97,.26),(1,.16),(.95,.045),
                              (.67,-.10),(.33,-.135),(.05,-.14)):
            ring = []
            for j in range(32):
                phase = tau*j/32
                u,v = size*cos(phase), size*sin(phase)
                depth = u*(.34+.08*v) - .08*v
                spread = lateral + .15*v + .055*u
                vert = bm.verts.new((cx+sign*r*(2.13+spread+.28*depth),
                                     r*(-.52+depth-.35*spread),
                                     eye+r*(.69*v-.53)))
                vert[deform][index] = 1
                ring.append(vert)
            if rings:
                for i in range(32):
                    face = bm.faces.new((rings[-1][i-1], ring[i-1], ring[i], rings[-1][i]))
                    face.material_index = slot+int(len(rings)<4)
                    face.smooth = True
            rings.append(ring)
        for ring in (rings[0], rings[-1]):
            bm.faces.new(ring).material_index = slot
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if f.material_index >= slot])
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def _controls(body, rig, fit, sculpt, sockets=None):
    cx, eye, r, mouth, *_ = fit
    ids, x, t, d = sculpt
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        bones = rig.data.edit_bones
        def add(name, point, length):
            b = bones.new(name)
            b.head = point
            b.tail = Vector(point) + Vector((0,0,r*length))
            b.parent = bones["Head"]
            b.use_connect = False
            b.align_roll(Vector((0,-1,0)))
        add("Jaw", (cx, -.40*r, eye-.45*r), -.98)
        for side, sign in ((".L",1), (".R",-1)):
            for label, offset in (("Brow",.58), ("UpperLid",.20), ("LowerLid",-.22)):
                add(label+side, (cx+r*sign,-2.73*r,eye+r*offset), .18)
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    # Baked skeletal channels survive a GLB round trip without shape keys.
    # Use a partition of unity so each vertex has at most three influences.
    frontal = _smooth((d-1.33)/.74)
    weights = {"Jaw": _smooth((t-mouth+.05)/.28)*_smooth((d-.15)/1.5)}
    for side, sign in ((".L",1),(".R",-1)):
        u = sign*x - 1
        zone = frontal*_smooth((.86-abs(u))/.25)
        lash = t + u*.105
        weights["UpperLid"+side] = zone*np.clip((.09-lash)/.36,0,1)*_smooth((lash+.64)/.37)
        weights["LowerLid"+side] = zone*np.clip((lash-.09)/.18,0,1)*_smooth((.59-lash)/.32)
        weights["Brow"+side] = zone*_smooth((-lash-.31)/.22)*_smooth((1.02+lash)/.36)
    if sockets is not None:
        weights.update(sockets["weights"])
    remainder = np.full(len(ids), 256, np.int32)
    for name, weight in weights.items():
        group = body.vertex_groups.new(name=name)
        values = np.minimum(np.rint(weight*256).astype(int), remainder)
        for level in np.unique(values[values>0]):
            group.add(ids[values==level].tolist(), level/256, "REPLACE")
        remainder -= values
    base = body.vertex_groups["Head"]
    for level in np.unique(remainder):
        if level == 0:
            base.remove(ids[remainder==level].tolist())
        elif level < 256:
            base.add(ids[remainder==level].tolist(), level/256, "REPLACE")
    rig["eye_unit"] = float(r)
    bpy.context.view_layer.update()


def build(ref, rig, fit):
    portrait, sculpt = _sculpt(ref, rig, fit)
    sockets = getattr(ref,"sockets",None)
    _controls(portrait, rig, fit, sculpt, sockets)
    if sockets is not None:
        import human_eyes
        human_eyes.finish(ref, rig, fit, portrait, sockets)
    _ears(portrait, fit)
    return portrait


def pose(rig, frame):
    offset = 2 if rig.name.endswith(".B") else 0
    r = rig["eye_unit"]
    def pulse(center, half_width):
        u = max(0, 1-abs(frame-center)/half_width)
        return u*u*(3-2*u)
    closed = max(pulse(k+offset, 2.8) for k in (23, 72, 99, 161))
    effort = max(pulse(k, 9) for k in (17, 32, 82, 143, 154))
    if rig.get("fitted_expressions"):
        # Both characters have their own Key datablock, even if parts were
        # renamed during pairing. Avoid moving the eyelids twice.
        keys = next(o.data.shape_keys.key_blocks for o in bpy.context.scene.objects
                    if o.type == "MESH" and o.data.shape_keys and o.find_armature() == rig)
        values = {"jaw_drop": .022 + .11*effort}
        for side in ("_l", "_r"):
            values["eyes_closed"+side] = closed
            values["upper_lid_raiser"+side] = .18*(1-closed)*(1-effort)
            values["lid_tightener"+side] = .16*effort*(1-closed)
            values["brow_lowerer"+side] = .08 + .38*effort
            values["lip_corner_puller"+side] = .085*(1-effort)
        for name, value in values.items():
            if name in keys:
                keys[name].value = value
                keys[name].keyframe_insert("value", frame=frame)
        return
    upper, lower = (-.161,.067) if rig.get("sculpted_lids") else (-.348,.173)
    for side in (".L", ".R"):
        for name, amount in (("UpperLid", upper*closed-.019*effort*(1-closed)),
                             ("LowerLid", lower*closed+.012*effort*(1-closed)),
                             ("Brow", -.088*effort+.028*sin(.16*frame))):
            bone = rig.pose.bones[name+side]
            bone.location.y = amount*r
            bone.keyframe_insert("location", frame=frame)
    jaw = rig.pose.bones["Jaw"]
    jaw.rotation_mode = "XYZ"
    jaw.rotation_euler.x = .034*effort+.005*(1+sin(frame*.19))
    jaw.keyframe_insert("rotation_euler", frame=frame)
