"""Construct articulated human anatomy, tailored garments and hard-surface layers.

All meshes start from sections in a bone-local frame. The reference supplies
landmarks, palette and fabric artwork. No silhouette vertices are imported.
"""
from collections import defaultdict
from math import cos, sin, tau, pi

import bpy
import numpy as np
from mathutils import Vector

from human_hands import _paint
import human_surface


def _weight(first, second, q):
    q = min(1., max(0., q))
    t = round(q*q*(3-2*q)*256)/256
    return [(first, 1-t), (second, t)]


def _chain(names, pivots, radii, t):
    for i, (p, r) in enumerate(zip(pivots, radii)):
        if t < p+r:
            return _weight(names[i], names[i+1], (t-p+r)/(2*r))
    return [(names[-1], 1.)]


class Layer:
    def __init__(self, name, rig):
        self.name = name
        self.rig = rig
        self.points, self.faces, self.uv, self.slots, self.palette = [], [], [], [], []
        self.weights = defaultdict(list)

    def shell(self, rings, material, cap=True, seam=None):
        if material not in self.palette:
            self.palette.append(material)
        slot = self.palette.index(material)
        start = len(self.faces)
        grid = [] if seam is None else [seam]
        for ring in rings:
            row = []
            for sample in ring:
                # A missing sample reserves an opening for a connected sleeve.
                if sample is None:
                    row.append(None)
                    continue
                point, weights, uv = sample
                row.append(len(self.points))
                for name, amount in weights:
                    if amount:
                        self.weights[name, amount].append(len(self.points))
                self.points.append(tuple(point))
                self.uv.append(uv)
            grid.append(row)
        for lower, upper in zip(grid, grid[1:]):
            for i in range(len(lower)):
                quad = lower[i-1],lower[i],upper[i],upper[i-1]
                if None not in quad:
                    self.faces.append(quad)
        if cap:
            if seam is None:
                self.faces.append(tuple(reversed(grid[0])))
            self.faces.append(tuple(grid[-1]))
        self.slots.extend([slot]*(len(self.faces)-start))
        return grid

    def finish(self):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.points, [], self.faces)
        for mat in self.palette:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set("material_index", self.slots)
        mesh.polygons.foreach_set("use_smooth", [len(f)==4 for f in self.faces])
        corners = np.empty(len(mesh.loops),np.int32)
        mesh.loops.foreach_get("vertex_index",corners)
        uv = mesh.uv_layers.new(name="Reference")
        uv.data.foreach_set("uv",np.asarray(self.uv,np.float32)[corners].ravel())
        mesh.update()
        obj = bpy.data.objects.new(self.name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        for (name,amount), indices in self.weights.items():
            group = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
            group.add(indices,amount,"REPLACE")
        obj.modifiers.new("Skin","ARMATURE").object = self.rig
        return obj


def _rounded(rows, steps=3):
    # Catmull-Rom interpolation for the organic contours. Hard edges and
    # metal bevels instead use their original tightly spaced control rings.
    a = np.asarray([rows[0], *rows, rows[-1]], float)
    for i in range(1,len(a)-2):
        p,q,r,s = a[i-1:i+3]
        for j in range(steps):
            t = j/steps
            yield q + .5*t*(r-p + t*(2*p-5*q+4*r-s + t*(3*(q-r)+s-p)))
    yield a[-2]


class Tailor:
    def __init__(self, rig, ref, fit, design, depth, *, silk=False, flow=False):
        self.rig, self.ref, self.fit, self.design = rig, ref, fit, design
        bones = rig.data.bones
        self.hip = bones["Pelvis"].head_local
        self.neck = bones["Head"].head_local
        self.height = self.neck.z-self.hip.z
        self.width = (bones["UpperArm.L"].head_local.x-bones["UpperArm.R"].head_local.x)/.38
        self.depth = .85 + .15*depth
        self.build = design["build"]
        self.scale = self.width*self.build
        self.figure = design.get("anatomy")
        if self.figure:
            # The shoulder joints may sit inside a very narrow pair of
            # painted plates. Size the coat from the torso as well.
            self.scale = self.build*(.8+.2*self.width)
        self.surface = design["surface"]
        self.skin = human_surface.skin(_paint("Skin",tuple(fit[4])), self.surface, fit[2])
        self.base = human_surface.cloth(
            _paint("Foundation suit", (.042,.052,.084), roughness=.54), self.surface)
        self.gold = _paint("Warm filigree", (.95,.55,.16), .77,.24)
        self.trim = _paint("Enamel",design["gem"],.38,.28)
        self.leather = _paint("Boot soles",(.023,.016,.027),.17)
        self.body = Layer("Body",rig)
        self.coat = Layer("Tunic",rig)
        self.pants = Layer("Trousers",rig)
        self.boots = Layer("Boots",rig)
        self.belt = Layer("Belt",rig)
        self.armor = Layer("Armor",rig)
        self.cuffs = Layer("Bracers",rig)
        self.attire = design.get("attire")
        self.silk = silk
        self.flow = flow
        self.lapels = Layer("Collar",rig)
        self.sleeves = Layer("Sleeves",rig)
        self.skirt = Layer("Skirt",rig)
        self.train = Layer("Train",rig)

    def trunk(self, layer, rows, mat, cloth=False, n=48, rounded=True):
        rings = []
        for t,w,d,center in (_rounded(rows) if rounded else rows):
            ring = []
            z = self.hip.z+t*self.height
            for j in range(n):
                a = tau*j/n
                u,f = sin(a),cos(a)
                # A rounded sternum, two scapular planes, a defined lumbar
                # hollow and vertical folds hanging from the waist seam.
                y = center-d*f
                if f > 0:
                    y -= 13*f*np.exp(-((abs(u)-.44)/.34)**2-((t-.69)/.115)**2)
                else:
                    y += 5*f*np.exp(-(u/.19)**2-((t-.68)/.21)**2)
                fold = max(0,.32-t)*.118 if cloth else 0.
                flare = 1 + fold*cos(16*a+.16)
                at = z
                if layer==self.coat or (layer==self.body and mat==self.base):
                    # Fold at the collarbones and turn the seam down at the throat.
                    dip = .056 if layer==self.coat else .016
                    at -= dip*max(0,1-abs(u)*1.17)*max(0,f)*max(0,(t-.740)/.18)
                    if layer==self.body:
                        at -= .021*u*u*max(0,min(1.,(t-.73)/.097))
                    if t<.4:
                        at -= .006*(1-f)*max(0,1-t/.40)
                if self.figure and layer == self.coat:
                    # Let the bodice bridge the sternum, then flatten it
                    # across the blades. The embroidery follows these rows.
                    curve = np.exp(-((t-.637)/.146)**2)
                    roundness = .14*curve + .103*np.exp(-((t-.65)/.31)**4)
                    y = center - d*np.sign(f)*abs(f)**(1-roundness)
                    if f > 0:
                        y -= f*(6*curve + 15*np.exp(-((abs(u)-.53)/.36)**2)*curve)
                    else:
                        y -= f*(6*curve + 5*np.exp(-((t-.79)/.12)**2))
                    u = np.sign(u)*abs(u)**(1-roundness)
                point = (self.hip.x+.001*w*u*flare*self.scale,.001*y*flare*self.depth,at)
                weights = _weight("Pelvis","Chest",(t-.09)/.43)
                if layer==self.coat and t<.1:
                    influence = min(.94, max(0, (.1-t)/.19)) * min(1,2.4*abs(u))
                    weights = _weight("Pelvis","Thigh.L" if u>0 else "Thigh.R",influence)
                if t>.9:
                    weights = _weight("Chest","Head",(t-.91)/.16)
                uv = self.ref.uv("body",min(at, self.hip.z+.866*self.height),u) if cloth else (0,0)
                ring.append((point,weights,uv))
            rings.append(ring)
        if layer==self.body and mat==self.base:
            # Eight by eight quads give exactly one 32-point arm loop.
            center = min(range(4,len(rings)-4), key=lambda i: abs(rings[i][0][0][2] -
                         (self.hip.z+.757*self.height)))
            for j in (n//4, 3*n//4):
                for i in range(center-3,center+4):
                    rings[i][j-3:j+4] = [None]*7
            grid = layer.shell(rings,mat)
            self.armholes = {}
            corners = [(-4,0),(-4,-4),(4,-4),(4,4),(-4,4),(-4,0)]
            for side,j,sign in ((".L",n//4,1),(".R",3*n//4,-1)):
                seam = []
                for (x,y),(a,b) in zip(corners,corners[1:]):
                    steps = abs(a-x)+abs(b-y)
                    for k in range(steps):
                        col = j + sign*(x+k*(a-x)//steps)
                        row = center + sign*(y+k*(b-y)//steps)
                        seam.append(grid[row][col])
                self.armholes[side] = seam
        else:
            layer.shell(rings,mat)

    def torso(self):
        # Fractions between pelvis and neck, radii and forward offsets in mm.
        frame = [(-.089,70,54,4),(-.043,136,90,6),(.054,167,104,9),
                 (.14,151,92,6),(.26,118,77,1),(.37,102,69,-4),
                 (.48,108,73,-5),(.60,134,87,-1),(.69,147,98,-4),
                 (.757,152,92,0),(.798,161,84,2),(.829,154,75,2),
                 (.851,123,69,1),(.879,74,59,1),(.893,55,53,0),
                 (.896,54,52,0),(.897,43,41,0)]
        from human_cloth import clasp, collar, panels
        if not self.figure:
            self.trunk(self.body,frame,self.base)
            throat = [(.755,52,50,0),(.83,75,75,-2),(.88,61,60,-2)]
            if self.design.get("neck_fit"):
                # Leave space for the fitted head's own neck above the collar.
                throat.extend([(.906,42,39,0),(.95,33,32,0),(1.03,32,32,0)])
            else:
                throat.extend([(.922,49,46,0),(.986,43,43,0),
                               (1.035,45,46,0),(1.075,45,45,0)])
            self.trunk(self.body, throat, self.skin)
        hem = min(.060,self.design["hem"]+.076)
        coat = [(hem,197,122,3),(hem+.014,195,121,3),(.14,171,106,4),
                (.26,136,94,2),(.37,114,81,-4),(.48,120,85,-4),(.60,147,99,-1),
                (.69,159,111,-4),(.77,166,103,0),(.827,188,90,2),(.859,172,84,1),
                (.88,144,76,1),(.903,87,63,1),(.914,56,54,-1),(.92,51,50,-1)]
        if self.figure:
            frame = self.figure["frame"]
            ease = self.figure["waist"]
            seat = self.figure["hips"]
            coat = [(hem,203*seat,130,-3),(hem+.015,202*seat,128,-3),
                    (.135,181*seat,112,-1),(.245,143,94,-3),
                    (.355,117*ease,83,-3),(.433,121*ease,85,-2),
                    (.488,134,91,-1),(.56,152,98,0),(.624,165,103,1),
                    (.69,168,101,0),(.77,174,94,0),(.83,190,83,3),
                    (.87,179,77,5),(.904,148,68,6),(.928,81,57,4),
                    (.939,56,54,-1)]
            coat = [(t, w*(1+.055*frame), d, c) for t,w,d,c in coat]
        if self.attire:
            from human_attire import dress
            dress(self, coat)
            if self.design["belt"]:
                from human_sash import dress as sash
                sash(self)
            return
        self.trunk(self.coat,coat,self.ref.paint,True)
        collar(self)
        panels(self)
        if self.design["belt"]:
            if self.figure:
                sash = [(.285,143,101,-3),(.312,132,94,-3),(.36,124,90,-4),
                        (.405,126,92,-4),(.443,136,97,-3)]
            else:
                sash = [(.285,137,98,0),(.312,128,92,-3),(.36,122,88,-4),
                        (.405,122,88,-4),(.443,127,90,-4)]
            self.trunk(self.belt, sash, self.brocade if self.design.get("brocade") else self.ref.paint, True)
            edges = [(a,b+2,c+2) for a,b,c,_ in (sash[0],sash[-1])] if self.figure else (
                (.285,138,99), (.443,129,93))
            for t,w,d in edges:
                self.trunk(self.belt,[(t-.006,w,d,-3),(t,w+1,d+1,-3),(t+.006,w,d,-3)],
                           self.gold,rounded=False)
            clasp(self)

    def arm(self, side):
        if self.attire:
            from human_sleeves import dress
            dress(self, side)
            if self.design["armor"]:
                from human_armor import pauldrons
                pauldrons(self, side)
            return
        bones = self.rig.data.bones
        pivot = bones["UpperArm"+side].head_local
        reach = bones["Hand"+side].head_local-pivot
        axis = reach.normalized()
        lateral = Vector((axis.z,0,-axis.x))
        elbow = bones["UpperArm"+side].length/reach.length
        chain = ["Chest","UpperArm"+side,"Forearm"+side,"Hand"+side]
        def sleeve(layer,rows,mat,cloth=False,smooth=True):
            rings = []
            for t,w,d,offset in (_rounded(rows) if smooth else rows):
                ring = []
                center = pivot+reach*t+Vector((0,offset*.001,0))
                weights = _chain(chain,(-.12,elbow,1),(.105,.13,.082),t)
                for j in range(32):
                    a = tau*j/32
                    u,f = sin(a), cos(a)
                    drape = 1.
                    if cloth and layer==self.coat:
                        drape += .061*sin(86*t+.8*u)*np.exp(-((t-elbow)/.133)**2)
                        drape += .034*cos(63*t-2.7*u)*np.exp(-((t-.30)/.19)**2)
                    point = center + .001*float(drape)*(lateral*w*u*self.build - Vector((0,d*f*self.depth,0)))
                    uv = (0,0)
                    if cloth:
                        height = min(pivot.z+.036,point.z)
                        if self.design["armor"]:
                            # Sample unarmored fabric down the sleeve. Carry
                            # the embroidered cuff through unchanged.
                            blend = min(1.,max(0.,(t-.08)/.54))
                            height = min(height, pivot.z-.155-.084*blend)
                        uv = self.ref.uv("arm"+side,height,-u)
                    ring.append((point,weights,uv))
                rings.append(ring)
            if layer==self.body and mat==self.base:
                # Blend the shoulder from the chest loop to the deltoid.
                # The armpit turns tightly, the outer shoulder sweeps higher.
                seam = self.armholes[side]
                bridge = []
                for t in (.18,.36,.54,.72,.88):
                    strip = []
                    for index,(end,_,uv) in zip(seam,rings[0]):
                        start = Vector(layer.points[index])
                        radial = end - pivot - reach*rows[0][0]
                        up = max(0., radial.z/.025)
                        bend = pivot + radial*1.12 - reach*(.055+.05*up)
                        point = start*(1-t)**2 + 2*(1-t)*t*bend + t*t*end
                        weights = _weight("Chest","UpperArm"+side,t)
                        strip.append((point,weights,uv))
                    bridge.append(strip)
                layer.shell(bridge+rings,mat,seam=seam)
            else:
                layer.shell(rings,mat)
        base = [(-.115,15,21,1),(-.078,46,46,1),(.008,58,60,1),(.105,50,54,1),
                (.225,39,45,0),(.32,38,42,-3),(.445,32,34,1),(elbow,29,31,3),
                (.61,33,39,0),(.685,36,41,-2),(.782,29,35,-1),(.92,21,27,0),
                (.996,18,24,0),(1.036,15,21,0)]
        # Carry the underlayer across the deltoid and finish just below its
        # insertion. Match the sleeve axes and skin weights with the tunic.
        if not self.figure:
            sleeve(self.body,[(.14,42,47,0)]+base[4:],self.skin)
            sleeve(self.body,[(.083,56,60,1),(.115,53,57,1),(.18,47,52,0),(.205,46,50,0),
                              (.212,46,50,0),(.212,40,45,0)],self.base)
        margin = 14 if self.figure else 10
        pattern = [(t,w+margin,d+margin,o) for t,w,d,o in base[:-2]]
        if self.figure:
            pattern = pattern[:-2] + [(.719,44,48,0),(.754,38,41,0)]
            guard = [(.695,53,61,-1),(.712,54,60,-1),(.84,42,48,0),
                     (.96,33,39,0),(1.035,26,33,0)]
        else:
            guard = [(.695,45,52,-1),(.712,46,53,-1),(.84,39,45,0),
                     (.96,29,36,0),(1.035,25,32,0)]
        sleeve(self.coat, pattern, self.ref.paint, True)
        sleeve(self.cuffs, guard, self.ref.paint, True)
        for t,w in ((.704,guard[1][1]+1),(1.022,guard[-1][1]+2)):
            sleeve(self.cuffs,[(t-.009,w,w+7,0),(t,w+1,w+8,0),(t+.009,w,w+7,0)],
                   self.gold,smooth=False)
        if self.design["armor"]:
            from human_armor import pauldrons
            pauldrons(self, side)

    def leg(self,side):
        if self.attire:
            from human_legwear import boots
            boots(self, side)
            return
        bone = self.rig.data.bones["Thigh"+side]
        hip, foot = bone.head_local, self.rig.data.bones["Foot"+side].head_local
        chain = ["Pelvis","Thigh"+side,"Shin"+side,"Foot"+side]
        sign = 1 if side==".L" else -1

        def cover(layer, rows, mat, cloth=False, smooth=True):
            rings = []
            for t,w,d,offset,shift in (_rounded(rows) if smooth else rows):
                ring = []
                z = foot.z+(hip.z-foot.z)*t
                weights = _chain(chain,(0,.50,1),(.095,.121,.075),1-t)
                for j in range(36):
                    a = tau*j/36
                    u,f = sin(a), cos(a)
                    toe = max(0,1-z/.104)
                    v = np.sign(u)*abs(u)**(1-.24*toe)
                    q = np.sign(f)*abs(f)**(1-.30*toe)
                    x = hip.x + .001*(w*v*self.build+shift*sign)
                    y = .001*(offset-q*d*self.depth)
                    if cloth:
                        y -= .0029*f*sin(123*t-u*1.54)*np.exp(-((t-.5)/.103)**2)
                    uv = self.ref.uv("leg"+side,min(hip.z*.826,max(.016,z)),v) if cloth else (0,0)
                    if layer==self.boots and t>.30:
                        # Let the upper cuff rise to a point at either side.
                        crest=.039*(abs(u)**.61-.64)*min(1,(t-.3)/.067)
                    else:
                        crest=0.
                    ring.append(((x,y,z+crest),weights,uv))
                rings.append(ring)
            layer.shell(rings,mat)
        shank = [(0,31,37,5,0),(.07,33,40,6,0),(.17,39,51,11,0),
                 (.29,51,61,15,1),(.38,47,53,8,1),(.46,40,44,-1,-4),
                 (.5,45,50,-6,-5),(.54,46,50,-5,-6),(.63,55,64,-9,-5),
                 (.74,66,76,-9,-1),(.85,76,87,-2,1),(.94,79,92,5,-16),
                 (1.01,65,75,5,-29),(1.055,45,55,5,-41),(1.08,24,35,5,-51)]
        def toe(z,w,d,offset):
            return (z-foot.z)/(hip.z-foot.z),w,d,offset,0
        if not self.figure:
            cover(self.body,[toe(.022,39,100,-54),toe(.043,41,104,-56),
                             toe(.063,37,82,-37),toe(.08,32,48,-6)]+shank,self.base)
            cover(self.pants,[(t,w+8,d+8,c,s) for t,w,d,c,s in shank[1:]],self.ref.paint,True)
        upper = [toe(.019,53,127,-67),toe(.046,53,128,-68),toe(.068,49,120,-60),
                 toe(.091,43,75,-21),toe(.13,42,53,1),(.142,49,59,8,0),
                 (.258,61,72,14,0),(.329,64,71,13,0),(.396,60,67,8,0)]
        if self.figure:
            upper = upper[:5]+[(.142,52,62,8,0),(.258,68,80,16,0),
                               (.329,68,78,15,0),(.396,62,71,8,0)]
        cover(self.boots,upper,self.ref.paint,True)
        cover(self.boots,[toe(.001,52,125,-68),toe(.005,56,131,-68),
                          toe(.019,56,131,-68),toe(.025,54,129,-68)],self.leather,smooth=False)
        for z,w,d,c in ((.024,55,130,-68),(foot.z+.396*(hip.z-foot.z),upper[-1][1]+1,upper[-1][2]+1,8)):
            cover(self.boots,[toe(z-.005,w,d,c),toe(z,w+2,d+2,c),toe(z+.006,w,d,c)],
                  self.gold,smooth=False)

    def weave(self):
        """Give tunic and trousers cut from the drawing their own cloth finish.

        The face, boots and bracers keep the original paint material.
        """
        paint, woven = self.ref.paint, None
        for layer in (self.coat, self.pants):
            if paint in layer.palette:
                if woven is None:
                    woven = human_surface.cloth(paint.copy(), self.surface)
                    woven.name = "Character cloth"
                layer.palette[layer.palette.index(paint)] = woven

    def finish(self):
        self.torso()
        for side in (".L",".R"):
            self.arm(side)
            self.leg(side)
        if self.design.get("brocade") and not self.attire:
            from human_brocade import dress, skirt
            dress(self)
            skirt(self)
        if self.design.get("anatomy"):
            from human_figure import fit
            fitted = fit(self)
        else:
            fitted = None
        self.weave()
        for layer in (self.coat, self.pants, self.cuffs, self.boots, self.armor, self.belt,
                      self.lapels, self.sleeves, self.skirt, self.train):
            if layer.points:
                layer.finish()
        return fitted if fitted is not None else self.body.finish()
