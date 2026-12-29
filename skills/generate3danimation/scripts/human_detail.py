"""Build an editable layered human character from measurements and a design."""
import re

import bpy
import numpy as np

import human_body
import human_face
import human_hair
import human_hands
import human_jewelry
import human_surface
from human_reference import Reference


def _design(ref, fit, options):
    """Let a vision agent override guesses made from a single front view."""
    mid,row,unit,w,h = fit[-1]
    rgb = ref.pixels[::-1,:,:3]
    def sample(x,y,radius):
        size = max(2,int(radius))
        block = rgb[max(0,int(y)-size):min(h,int(y)+size),
                    max(0,int(x)-size):min(w,int(x)+size)]
        return np.median(block,axis=(0,1))
    hair = sample(mid,row-unit*2.29,unit*.63)
    jacket = sample(ref.cx,ref.cy-ref.scale*1.34,unit*1.4)
    raised = (ref.bounds["head"][3]-fit[1])/fit[2] > 5.2
    warm = jacket[0] > jacket[2]*1.12
    design = {"hair": "bun" if raised else "short",
              "hair_color": "".join(f"{round(c*255):02x}" for c in hair),
              "gem": "bc203e" if warm else "479df8",
              "crown": "none", "earrings": False, "armor": False,
              "brocade": False, "anatomy": None, "groom": None, "attire": None,
              "belt": True, "hem": -.05, "build": 1.0, "gloves": False,
              "jaw": 1., "bridge": 1., "eye_rig": False, "drape": None, "surface": {},
              "chin": 1., "cheeks": 1., "smile": 0., "tilt": 0.}
    if options:
        unknown = options.keys() - design.keys()
        if unknown:
            raise ValueError("Unknown design fields " + ", ".join(sorted(unknown)))
        design.update(options)
    for key, allowed in (("hair", ("short","loose","bun","none")),
                         ("crown", ("lotus","phoenix","none"))):
        if design[key] not in allowed:
            raise ValueError(f"Choose {key} from {allowed}")
    if design["drape"] not in (None, "cascade", "ponytail") or (design["drape"] and design["hair"]!="bun"):
        raise ValueError("Use cascade or ponytail with the bun hairstyle")
    if design["crown"] != "none" and design["hair"] != "bun":
        raise ValueError("These crown mounts require the bun hairstyle")
    if design["groom"] is not None:
        from human_groom import controls
        if design["hair"] == "none":
            raise ValueError("Select short, bun or loose hair to use a groom")
        design["groom"] = controls(design["groom"])
    design["surface"] = human_surface.controls(design["surface"])
    for key in ("gem","hair_color"):
        if not isinstance(design[key],str) or not re.fullmatch("#?[A-Fa-f0-9]{6}",design[key]):
            raise ValueError(f"Use a six-digit sRGB hex code for {key}")
    for key in ("earrings","armor","belt","gloves","eye_rig","brocade"):
        if type(design[key]) is not bool:
            raise ValueError(f"Use a boolean for {key}")
    if design["attire"] is not None:
        from human_attire import controls
        design["attire"] = controls(design["attire"], design)
        if design["anatomy"] is None:
            design["anatomy"] = {}
        design["brocade"] = True
    if design["anatomy"] is not None:
        from human_figure import controls
        design["anatomy"] = controls(design["anatomy"])
    for key,lo,hi in (("hem",-.18,.08),("build",.85,1.18),("jaw",.89,1.12),("bridge",.85,1.15),
                      ("chin",.87,1.13),("cheeks",.92,1.08),("smile",-.10,.14),("tilt",-.06,.06)):
        if type(design[key]) not in (int,float) or not lo <= design[key] <= hi:
            raise ValueError(f"Use a value between {lo} and {hi} for {key}")
    return design


def make(path, depth, reference="reference", design=None, animate_hair=False, flow=False):
    ref = Reference(path,reference)
    fit = human_face.features(ref)
    options = dict(design or {})
    fitted = options.pop("face",None)
    closeup = options.pop("portrait",None)
    design = _design(ref,fit,options)
    if closeup:
        from pathlib import Path
        fit = human_face.portrait(ref, fit, closeup, reference)
        design["portrait"] = {**closeup,"image":Path(closeup["image"]).name}
    ref.structure = design["jaw"],design["bridge"]
    ref.design = design
    palette = dict(design)
    for key in ("gem","hair_color"):
        rgb = bytes.fromhex(design[key].lstrip("#"))
        palette[key] = human_face._linear(np.array(list(rgb))/255)
    rig,spec = ref.skeleton(fit)
    palette["neck_fit"] = bool(fitted and fitted.get("neck_fit"))
    tailor = human_body.Tailor(rig,ref,fit,palette,depth, silk=animate_hair, flow=flow)
    body = tailor.finish()
    # Bare arms share the neck material. Separate hands keep their own.
    palm = tailor.skin if design["anatomy"] else human_surface.skin(
        human_hands._paint("Hands", fit[4]), design["surface"], fit[2], rough=.59)
    grip = human_hands.build(body, rig, fit[4], palette["gem"] if design["gloves"] else None,
                             complexion=palm)
    if fitted:
        from fitted_head import build as attach_head
        # Do not leak a private work path into project receipts.
        for key in ("jaw","bridge","eye_rig","chin","cheeks","smile","tilt"):
            design.pop(key)
        design["face"] = attach_head(rig,fit,fitted,reference,tailor.skin,design["surface"])
    else:
        ref.eye_rig = design["eye_rig"]
        human_face.build(ref,rig,fit)
    if design["hair"] != "none":
        human_hair.build(rig,fit,palette["hair_color"],design["hair"],
                         drape=design["drape"], animate=animate_hair, groom=design["groom"])
    human_jewelry.build(rig,fit,tuple(palette["gem"]),design["crown"],design["earrings"])
    bpy.context.view_layer.update()
    layers = [o for o in bpy.context.scene.objects if o.type=="MESH" and o.find_armature()==rig]
    for obj in layers:
        human_surface.metric(obj.data)
    info = {"image_size":list(ref.image.size), "separation":ref.method,
            "parts":[obj.name for obj in layers], "design":design, "depth":depth,
            "human":True, "vertices":sum(len(o.data.vertices) for o in layers)}
    return body,rig,spec,ref.bounds,info,grip


def pose(rig, frame):
    human_hands.pose(rig, frame)
    human_face.pose(rig, frame)


def blink(rig, end, *starts):
    """Lid keys for a clip that closes its eyes briefly at each given frame."""
    upper, lower = (-.161,.067) if rig.get("sculpted_lids") else (-.348,.173)
    bones = {}
    for side in (".L", ".R"):
        for part, delta in (("UpperLid", upper), ("LowerLid", lower)):
            rows = [[0, 0, 0, 0]]
            for start in starts:
                rows += [[start-2, 0, 0, 0], [start, 0, rig["eye_unit"]*delta, 0], [start+3, 0, 0, 0]]
            bones[part+side] = {"location": rows+[[end, 0, 0, 0]]}
    return bones


def gestures(rig, spec):
    """Add blinks and hand motion to the three built-in biped clips."""
    from math import degrees
    from mathutils import Quaternion

    for clip in spec["clips"]:
        end = clip["frames"]
        bones = clip["bones"]
        if clip["name"] != "Walk":
            bones.update(blink(rig, end, 8 if clip["name"] == "Wave" else 30))
        if "Eye.L" in rig.data.bones:
            for side in (".L", ".R"):
                glance = 1.7 if clip["name"] == "Walk" else 6.
                bones["Eye"+side] = {"rotation": [
                    [0, 0, 0, 0], [end//5, 0, 0, 0], [end//5+2, -1, 0, glance],
                    [end//2, -1, 0, glance], [end//2+3, 0, 0, 0], [end, 0, 0, 0]]}
        for bone in rig.data.bones:
            if "curl" not in bone:
                continue
            target = Quaternion(bone["curl"])
            strength = .22 if bone.name.startswith(("Thumb", "Index")) else .32
            if clip["name"] == "Wave" and bone.name.endswith(".L"):
                keys = [(0, strength), (8, strength+.12), (14, .04), (34, .04), (end, strength)]
            else:
                keys = [(0, strength), (end//2, strength+.10), (end, strength)]
            bones[bone.name] = {"rotation": [
                [f, *[round(degrees(x), 5) for x in Quaternion().slerp(target, value).to_euler()]]
                for f, value in keys]}
