"""Measure a front-view human. No silhouette geometry is used by this path."""
from math import atan2, degrees

import bpy
import numpy as np
from mathutils import Euler, Vector

from image_mesh import _back_material, _material
from image_rig import _adapt_arms, _skeleton
from motions import biped_spec
from silhouette import biped, extract


class Reference:
    def __init__(self, path, reference):
        self.image = image = bpy.data.images.load(str(path), check_existing=False)
        w, h = image.size
        if not w or not h:
            raise ValueError("Use an image Blender can read, such as PNG or JPEG.")
        self.pixels = np.empty((h,w,4), np.float32)
        image.pixels.foreach_get(self.pixels.ravel())
        mask, self.method = extract(self.pixels[::-1])
        y, x = np.nonzero(mask)
        self.scale = (np.ptp(y)+1)*.5
        self.cx, self.cy = (x.min()+x.max()+1)*.5, y.max()+1
        step = self.scale/180
        sx = np.arange(x.min()+step*.5, x.max()+1, step).astype(int)
        sy = np.arange(y.min()+step*.5, y.max()+1, step).astype(int)
        parts = biped(mask[np.ix_(sy,sx)])
        if not parts:
            raise ValueError("Cannot separate limbs. Use a full-body front A-pose with clear gaps.")
        self.bounds, self.bands = {}, {}
        for name, part in parts.items():
            yi, xi = np.nonzero(part)
            x = (sx[xi]-self.cx)/self.scale
            z = (self.cy-sy[yi])/self.scale
            self.bounds[name] = (x.min(),x.max(),z.min(),z.max())
            rows = np.unique(z)
            self.bands[name] = np.array([(q,x[z==q].min(),x[z==q].max()) for q in rows]).T
        image.filepath_raw = " " * len(image.filepath_raw.encode())
        image.filepath_raw = "//" + reference + path.suffix.lower()
        data = path.read_bytes()
        image.pack(data=data, data_len=len(data))
        self.paint = _material(image)
        self.rear = _back_material()
        # The compact GLB uses the original paint. In Cycles the fabric
        # also catches grazing light along the woven surface.
        inputs = self.paint.node_tree.nodes.get("Principled BSDF").inputs
        inputs["Roughness"].default_value = .68
        sheen = inputs.get("Sheen Weight") or inputs.get("Sheen")
        if sheen is not None:
            sheen.default_value = .12
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type == "FILE_BROWSER" and area.spaces.active.params:
                    params = area.spaces.active.params
                    params.directory = b" "*len(params.directory)
                    params.directory = b"//"
                if area.type == "VIEW_3D":
                    space = area.spaces.active
                    space.shading.color_type = "TEXTURE"
                    space.overlay.show_overlays = False
                    view = space.region_3d
                    view.view_perspective = "ORTHO"
                    view.view_location = (0, 0, 1)
                    view.view_rotation = Euler((1.49, 0, .26)).to_quaternion()
                    view.view_distance = 2.45

    def span(self, name, z):
        rows, a, b = self.bands[name]
        return np.interp(z,rows,a), np.interp(z,rows,b)

    def uv(self, name, z, across):
        lo, hi = self.span(name,z)
        x = (lo+hi)*.5 + (hi-lo)*.485*across
        w,h = self.image.size
        return (self.cx+x*self.scale)/w, 1-(self.cy-z*self.scale)/h

    def skeleton(self, fit):
        # Fit arms and splay independently. Protect the shoulder and hip
        # sockets from flared armor and split skirts in the drawing.
        from image_rig import _fit_arm
        bounds = self.bounds
        neck = (bounds["head"][2]+bounds["body"][3])*.5
        shoulder = (bounds["arm.L"][3]+bounds["arm.R"][3])*.5
        hip = float(np.clip(min(bounds[name][3] for name in ("leg.L","leg.R"))-.011,
                            neck*.573, neck*.65))
        fitted = self.design.get("anatomy")
        if fitted:
            # The split between trouser legs reads high on short tunics.
            # Limit the offset using the head fit as an independent scale.
            hip = .35*hip + .65*(fit[1]+3.1*fit[2])*.524
        ankle = hip*.092
        center = float(np.mean(self.span("body", (neck+hip)*.5)))
        arms, legs = {}, {}
        for side, sign in ((".L",1),(".R",-1)):
            name = "arm"+side
            z, a, b = self.bands[name]
            pts = [Vector((x,0,q)) for q,l,h in zip(z,a,b) for x in (l,h)]
            pivot, _, length = _fit_arm(pts, bounds[name])
            pivot.z = min(neck-.09, shoulder-.101)
            pivot.x = center + sign*float(np.clip((pivot.x-center)*sign,.15,.24))
            if fitted:
                pivot.z = .52*pivot.z+.48*(neck-.134)
            distal = z.min()+.175*(pivot.z-z.min())
            axis = (Vector((np.mean(self.span(name,distal)),0,distal))-pivot).normalized()
            length = float(np.clip(max(axis.dot(p-pivot) for p in pts), .53,.84))
            if fitted:
                # The drawn hands are often clenched. Infer wrist reach
                # separately, retaining the arm direction from the image.
                length = .36*length + .64*neck*.454
            arms[side] = pivot, axis, length
            leg = np.mean(self.span("leg"+side,hip*.75))
            legs[side] = center + sign*float(np.clip((leg-center)*sign,.088,.102))
        rig = _skeleton(center,hip,neck,bounds["head"][3],ankle,legs,arms)
        spec = biped_spec(hip-ankle,min(14,degrees(atan2(.16*(hip-ankle),.2))))
        _adapt_arms(spec,arms,bounds)
        bpy.context.view_layer.update()
        return rig, spec
