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

    def shell(self, rings, material, cap=True):
        if material not in self.palette:
            self.palette.append(material)
        slot = self.palette.index(material)
        start, n = len(self.points), len(rings[0])
        for ring in rings:
            for point, weights, uv in ring:
                for name, amount in weights:
                    if amount:
                        self.weights[name, amount].append(len(self.points))
                self.points.append(tuple(point))
                self.uv.append(uv)
        for i in range(start,len(self.points)-n,n):
            for k in range(n):
                a,b = i+k,i+(k+1)%n
                self.faces.append((a,b,b+n,a+n))
        end = len(self.points)-n
        if cap:
            self.faces.extend((tuple(reversed(range(start,start+n))), tuple(range(end,end+n))))
        self.slots.extend([slot]*(len(self.faces)-len(self.slots)))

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
    def __init__(self, rig, ref, fit, design, depth):
        self.rig, self.ref, self.fit, self.design = rig, ref, fit, design
        bones = rig.data.bones
        self.hip = bones["Pelvis"].head_local
        self.neck = bones["Head"].head_local
        self.height = self.neck.z-self.hip.z
        self.width = (bones["UpperArm.L"].head_local.x-bones["UpperArm.R"].head_local.x)/.38
        self.depth = .85 + .15*depth
        self.build = design["build"]
        self.scale = self.width*self.build
        self.skin = _paint("Skin",tuple(fit[4]))
        self.base = _paint("Foundation suit", (.042,.052,.084), .05,.54)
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
                point = (self.hip.x+.001*w*u*flare*self.scale,.001*y*flare*self.depth,z)
                weights = _weight("Pelvis","Chest",(t-.09)/.43)
                if layer==self.coat and t<.1:
                    influence = min(.94, max(0, (.1-t)/.19)) * min(1,2.4*abs(u))
                    weights = _weight("Pelvis","Thigh.L" if u>0 else "Thigh.R",influence)
                if t>.9:
                    weights = _weight("Chest","Head",(t-.91)/.16)
                uv = self.ref.uv("body",z,u) if cloth else (0,0)
                ring.append((point,weights,uv))
            rings.append(ring)
        layer.shell(rings,mat)

    def torso(self):
        # Fractions between pelvis and neck, radii and forward offsets in mm.
        frame = [(-.089,70,54,4),(-.043,136,90,6),(.054,167,104,9),
                 (.14,151,92,6),(.26,118,77,1),(.37,102,69,-4),
                 (.48,108,73,-5),(.60,134,87,-1),(.69,147,98,-4),
                 (.77,153,90,0),(.823,178,78,2),(.859,161,69,1),
                 (.88,125,63,1),(.91,74,54,1),(.937,48,47,0)]
        self.trunk(self.body,frame,self.base)
        self.trunk(self.body,[(.89,66,51,0),(.94,46,43,0),(.986,43,43,0),
                              (1.035,45,46,0),(1.075,45,45,0)],self.skin)
        hem = self.design["hem"]
        coat = [(hem,203,137,3),(hem+.014,202,136,3),(.14,176,111,4),
                (.26,136,94,2),(.37,114,81,-4),(.48,120,85,-4),(.60,147,99,-1),
                (.69,159,111,-4),(.77,166,103,0),(.827,188,90,2),(.859,172,84,1),
                (.88,144,76,1),(.911,95,68,1),(.923,65,60,-1),(.950,59,55,-1)]
        self.trunk(self.coat,coat,self.ref.paint,True)
        self.trunk(self.coat,[(hem-.002,205,139,3),(hem+.003,206,140,3),
                              (hem+.011,205,139,3)],self.gold,rounded=False)
        self.trunk(self.coat,[(.944,60,56,-1),(.950,61,56,-1),(.953,60,55,-1)],self.gold,
                   rounded=False)
        if self.design["belt"]:
            self.trunk(self.belt,[(.285,134,94,0),(.312,128,92,-3),(.36,122,88,-4),
                                  (.405,122,88,-4),(.443,127,90,-4)],self.ref.paint,True)
            for t,w,d in ((.285,135,95),(.443,128,92)):
                self.trunk(self.belt,[(t-.006,w,d,-3),(t,w+1,d+1,-3),(t+.006,w,d,-3)],
                           self.gold,rounded=False)
            self.jewel(self.belt,Vector((self.hip.x,-.102*self.depth,self.hip.z+.357*self.height)),
                       .042, _weight("Pelvis","Chest",(.357-.09)/.43))

    def jewel(self, layer, center, radius, weights):
        for mat,scale,y in ((self.gold,1.,0),(self.trim,.77,-.006)):
            rings = []
            for v,r in ((-.35,.12),(-.14,.95),(-.03,1.),(.1,.89)):
                rows = []
                for j in range(4):
                    a = j*pi/2
                    rows.append((center+Vector((radius*r*scale*sin(a), y+v*radius,
                                 -radius*r*scale*1.18*cos(a))), weights, (0,0)))
                rings.append(rows)
            layer.shell(rings,mat)

    def arm(self, side):
        bones = self.rig.data.bones
        pivot = bones["UpperArm"+side].head_local
        reach = bones["Hand"+side].head_local-pivot
        axis = reach.normalized()
        lateral = Vector((axis.z,0,-axis.x))
        elbow = bones["UpperArm"+side].length/reach.length
        chain = ["Chest","UpperArm"+side,"Forearm"+side,"Hand"+side]
        across = 1 if side==".L" else -1
        def sleeve(layer,rows,mat,cloth=False,smooth=True):
            rings = []
            for t,w,d,offset in (_rounded(rows) if smooth else rows):
                ring = []
                center = pivot+reach*t+Vector((0,offset*.001,0))
                weights = _chain(chain,(-.12,elbow,1),(.105,.13,.082),t)
                for j in range(32):
                    a = tau*j/32
                    u,f = sin(a), cos(a)
                    drape = 1+.057*sin(86*t+.8*u)*np.exp(-((t-elbow)/.133)**2) if cloth else 1
                    point = center + .001*float(drape)*(lateral*w*u*self.build - Vector((0,d*f*self.depth,0)))
                    uv = self.ref.uv("arm"+side,min(pivot.z+.036,point.z),-u) if cloth else (0,0)
                    ring.append((point,weights,uv))
                rings.append(ring)
            layer.shell(rings,mat)
        base = [(-.115,15,21,1),(-.078,46,46,1),(.008,58,60,1),(.105,50,54,1),
                (.225,39,45,0),(.32,38,42,-3),(.445,32,34,1),(elbow,29,31,3),
                (.61,33,39,0),(.685,36,41,-2),(.782,29,35,-1),(.92,21,27,0),
                (.996,18,24,0),(1.036,15,21,0)]
        sleeve(self.body,base,self.skin)
        sleeve(self.coat,[(t,w+10,d+10,o) for t,w,d,o in base[:-2]],self.ref.paint,True)
        sleeve(self.cuffs,[(.695,45,52,-1),(.712,46,53,-1),(.84,39,45,0),
                           (.96,29,36,0),(1.035,25,32,0)],self.ref.paint,True)
        for t,w in ((.704,47),(1.022,27)):
            sleeve(self.cuffs,[(t-.009,w,w+7,0),(t,w+1,w+8,0),(t+.009,w,w+7,0)],
                   self.gold,smooth=False)
        if self.design["armor"]:
            # Overlapping independently beveled pauldrons. The outer edge
            # flares above the arm so the shoulder can rotate under it.
            for start,rad in ((.10,66),(.018,73),(-.08,80)):
                for mat,steps in ((self.ref.paint,[(0,.79),(.05,1),(.122,1.06)]),
                                  (self.gold,[(.11,1.07),(.124,1.09),(.134,1.04)])):
                    rings = []
                    for k,ratio in steps:
                        ring = []
                        for j in range(32):
                            a = tau*j/32
                            u,f = sin(a),cos(a)
                            spike = max(0,-across*u)**5
                            t = start+k-spike*.05
                            pt = pivot + reach*t + (lateral*u-Vector((0,f,0)))*(.001*rad*ratio*(1+.22*spike))
                            ring.append((pt, [("UpperArm"+side,1.)],
                                         self.ref.uv("arm"+side, min(pivot.z+.035,max(pivot.z-.1,pt.z)),-u*.87)))
                        rings.append(ring)
                    self.armor.shell(rings,mat)

    def leg(self,side):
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
                    ring.append(((x,y,z),weights,uv))
                rings.append(ring)
            layer.shell(rings,mat)
        shank = [(0,31,37,5,0),(.07,33,40,6,0),(.17,39,51,11,0),
                 (.29,51,61,15,1),(.38,47,54,8,0),(.46,40,44,-1,-3),
                 (.5,45,50,-6,-5),(.54,46,50,-5,-6),(.63,55,64,-9,-5),
                 (.74,67,78,-10,-3),(.85,75,87,-2,-4),(.94,79,92,5,-16),
                 (1.01,65,75,5,-29),(1.055,45,55,5,-41),(1.08,24,35,5,-51)]
        def toe(z,w,d,offset):
            return (z-foot.z)/(hip.z-foot.z),w,d,offset,0
        cover(self.body,[toe(.022,39,100,-54),toe(.043,41,104,-56),
                         toe(.063,37,82,-37),toe(.08,32,48,-6)]+shank,self.base)
        cover(self.pants,[(t,w+8,d+8,c,s) for t,w,d,c,s in shank[1:]],self.ref.paint,True)
        upper = [toe(.019,53,127,-67),toe(.046,53,128,-68),toe(.068,49,120,-60),
                 toe(.091,43,75,-21),toe(.13,42,53,1),(.142,49,59,8,0),
                 (.258,61,72,14,0),(.329,64,71,13,0),(.381,60,67,8,0)]
        cover(self.boots,upper,self.ref.paint,True)
        cover(self.boots,[toe(.001,52,125,-68),toe(.005,56,131,-68),
                          toe(.019,56,131,-68),toe(.025,54,129,-68)],self.leather,smooth=False)
        for z,w,d,c in ((.024,55,130,-68),(foot.z+.38*(hip.z-foot.z),61,68,8)):
            cover(self.boots,[toe(z-.005,w,d,c),toe(z,w+2,d+2,c),toe(z+.006,w,d,c)],
                  self.gold,smooth=False)

    def finish(self):
        self.torso()
        for side in (".L",".R"):
            self.arm(side)
            self.leg(side)
        for layer in (self.coat,self.pants,self.cuffs,self.boots,self.armor,self.belt):
            if layer.points:
                layer.finish()
        return self.body.finish()
