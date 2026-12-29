"""Cupped shoulder armor with chased edges and raised enamel inlays."""
from math import cos, pi, sin, tau

from mathutils import Vector

from human_body import _weight
from human_hands import _paint
from human_surface import crystal


def _palette(tailor, fire):
    gem = tuple(tailor.design["gem"])
    peak = max(.05, max(gem))
    hue = tuple(c/peak for c in gem)
    def tint(base, amount):
        return tuple(min(1., a + amount*b) for a,b in zip(base,gem))
    if fire:
        face = tint((.115,.008,.011), .36)
        shadow = tint((.028,.007,.015), .072)
        petal = _paint("Lacquer petal", face, .35,.24)
    else:
        # Frosted near the root, the gem's own color toward the tip.
        face = tuple(.63+.10*c for c in hue)
        shadow = tint((.062,.111,.225), .14)
        root, tip = [.60+.34*c**.4 for c in hue], [.055+.50*c for c in hue]
        petal = _paint("Crystal petal", tuple(.7*a+.3*b for a, b in zip(root, tip)), .10,.2)
        if tailor.design.get("brocade") or tailor.design.get("attire"):
            # The plain costume packs no maps of its own, so it keeps one tint.
            petal = crystal(petal, root, tip)
    return (tailor.gold, tailor.trim, _paint("Gilded rim", (1,.72,.32), .72,.22),
            _paint("Recess", (.18,.058,.017), .64,.34),
            _paint("Shoulder enamel", face, .22,.30),
            _paint("Underwing", shadow, .43,.34), petal)


class _Guard:
    """Build in millimetres relative to the shoulder, then reflect into the rig."""
    def __init__(self, tailor, side, fire):
        joint = "UpperArm"+side
        bone = tailor.rig.data.bones[joint]
        self.origin = bone.head_local
        self.sign = 1 if side == ".L" else -1
        self.axis = (bone.tail_local-self.origin).normalized()
        self.axis.x *= self.sign
        self.weights = [(joint,1.)]
        self.reach = tailor.rig.data.bones["Hand"+side].head_local-self.origin
        self.supple = False
        # Room behind and in front of a moving shoulder, where the sleeve gathers.
        self.room = (1.085, 1.02) if tailor.flow else (1, 1)
        self.layer = tailor.armor
        self.scale = (.001*tailor.build*self.sign, .001*tailor.depth, .001*tailor.build)
        if not hasattr(tailor, "_pauldron_palette"):
            tailor._pauldron_palette = _palette(tailor, fire)
        self.gold, self.gem, self.rim_metal, self.etch, self.face, self.dark, self.petals = tailor._pauldron_palette

    def shell(self, rings, mat, reverse=False, across=None):
        rows = []
        for i, ring in enumerate(rings):
            uv = [(u, i/(len(rings)-1)) for u in across] if across else [(0,0)]*len(ring)
            ring = list(zip(ring, uv))
            if (self.sign < 0) != reverse:
                ring = reversed(ring)
            row = []
            for p, at in ring:
                offset = Vector([a*b for a, b in zip(p, self.scale)])
                weights = self.weights
                if self.supple:
                    # Bend with the sleeve below, so its cloth stays covered.
                    weights = _weight("Chest", weights[0][0],
                                      (offset.dot(self.reach)/self.reach.length_squared+.19)/.2)
                row.append((tuple(self.origin+offset), weights, at))
            rows.append(row)
        self.layer.shell(rows, mat)

    def wire(self, path, mat, radius, normal):
        rings = []
        for i,p in enumerate(path):
            t = i/(len(path)-1)
            r = radius*(.10+.90*sin(pi*t)**.57)
            tangent = path[min(i+1,len(path)-1)] - path[max(0,i-1)]
            u = tangent.cross(normal).normalized()
            v = tangent.normalized().cross(u)
            rings.append([p + r*(cos(j*tau/6)*u+sin(j*tau/6)*v) for j in range(6)])
        self.shell(rings, mat)

    def ring(self, t, w, depth, scallop=0):
        # The lower edge sweeps from the armpit to a point outside the arm.
        outer = Vector((-self.axis.z,0,self.axis.x))
        points = []
        for j in range(48):
            angle = j*tau/48
            x,y = cos(angle),sin(angle)
            length = t+scallop*(.58*x+.42*max(0,x)**12)
            points.append(self.axis*length + outer*(w*x)+Vector((0,depth*y*self.room[y <= 0],0)))
        return points

    def rim(self, t, w, scallop, width, mat):
        self.shell([self.ring(t+offset,w+bulge,w+bulge+1,scallop) for offset,bulge in
                    ((-width,-3),(-width,.6),(0,1.4),(width,.5),(width,-3))], mat, True)

    def cap(self):
        # A domed seat follows the upper deltoid, over two articulated lames.
        for t,w,scallop in ((82,66,31),(61,69.5,28)):
            self.shell([self.ring(*p) for p in (
                (t-46,w-3,w-2,scallop*.55),(t-24,w+1,w+2,scallop*.8),(t-3,w,w+1,scallop),
                (t,w-1,w,scallop),(t,w-6,w-5,scallop),(t-30,w-8,w-7,scallop*.7))], self.face, True)
            self.rim(t-1.5,w-.6,scallop,2.3,self.gold)
        self.shell([self.ring(*p) for p in (
            (-71,8,9),(-66,30,32),(-54,47,51),(-38,59,63),(-18,69,72),
            (3,73,76,5),(20,72,74,11),(35,70,72,20),(39,69,70,24),
            (40,68,69,25),(40,62,62,25),(22,54,54))], self.dark, True)
        self.rim(38,70,23,2.3,self.gold)
        self.rim(31,71,23,.82,self.rim_metal)

    def pin(self, x,y,z,w,h,back=False):
        # Marquise-cut stone with its own bezel and a dark setting.
        for mat, size, lift in ((self.gold,1,0),(self.etch,.84,2.6),(self.gem,.72,4.4)):
            rows = []
            for depth,r in ((-24 if mat == self.gold else -3,.78), (0,1), (2,.94), (4,.64), (5,.46)):
                ring = []
                for j in range(8):
                    a = j*tau/8
                    sy = y-lift-depth
                    ring.append((x+w*size*r*sin(a), -sy if back else sy, z+h*size*r*cos(a)))
                rows.append(ring)
            self.shell(rows,mat,not back)

    def feather(self, points, radius, enamel, *, back=False, engraving=False, bridge=False):
        """Sweep a ridged blade, an inset field and a raised gold rim along a cubic."""
        if back:
            # A second, smaller tier tucks underneath the front silhouette.
            points = [(x*(1-.042*i),-y,z*(1-.076*i)) for i,(x,y,z) in enumerate(points)]
        a,b,c,d = map(Vector,points)
        normal = Vector((1,0,0) if bridge else (0,-1,0))
        frame = []
        for i in range(17):
            t = i/16
            u = 1-t
            p = a*u**3 + b*(3*u*u*t) + c*(3*u*t*t) + d*t**3
            tangent = ((b-a)*u*u + (c-b)*(2*u*t) + (d-c)*t*t).normalized()
            cross = tangent.cross(normal).normalized()
            out = cross.cross(tangent)*(-1 if back else 1)
            w = radius*(.035+.965*sin(pi*t)**.81)*(1.21-.42*t)
            frame.append((p,cross*w,out*w))

        def point(i,x,h):
            p,cross,out = frame[i]
            return p+cross*x+out*h

        def plate(section, mat):
            self.shell([[point(i,x,h) for x,h in section] for i in range(17)],mat,back)

        plate([(-1,-.04),(-.97,.065),(-.92,.107),(-.81,.105),(0,.27),
               (.81,.105),(.92,.107),(.97,.065),(1,-.04),(.91,-.12),
               (0,-.17),(-.91,-.12)], self.gold)
        plate([(-.872,.094),(-.835,.132),(-.77,.125),(-.50,.166),
               (-.09,.342),(0,.368),(.09,.342),(.50,.166),(.77,.125),
               (.835,.132),(.872,.094),(0,.21)], enamel)
        # A hairline of oxidized metal runs just inside the polished lip.
        for side in (-1,1):
            self.wire([point(i,side*.872,.116) for i in range(17)],self.etch,.68,normal)
            self.wire([point(i,side*.953,.101) for i in range(17)],self.rim_metal,.93,normal)
        self.wire([point(i,0,.37) for i in range(17)],self.rim_metal,.9,normal)
        if engraving:
            for side in (-1,1):
                for start in (2,5):
                    vein = []
                    for i in range(8):
                        x = .63*(i/7)**1.62
                        # Stay proud of the inset across the whole blade.
                        h = .455-.40*min(.5,x)-.10*max(0,x-.5)
                        vein.append(point(i+start,side*x,h))
                    self.wire(vein,self.rim_metal,.95,normal)

    def petal(self, points, radius, *, back=False, edged=False):
        """A cupped lotus petal with a pointed tip and a thin polished edge."""
        if back:
            points = [(x*(1-.03*i),-y,z*(1-.05*i)) for i,(x,y,z) in enumerate(points)]
        a,b,c,d = map(Vector,points)
        face = Vector((.34,-1,0)).normalized()
        if back:
            face.y = -face.y
        frame, count = [], 21
        for i in range(count):
            t = i/(count-1)
            u = 1-t
            p = a*u**3 + b*(3*u*u*t) + c*(3*u*t*t) + d*t**3
            tangent = ((b-a)*u*u + (c-b)*(2*u*t) + (d-c)*t*t).normalized()
            cross = tangent.cross(face).normalized()
            if back:
                cross = -cross
            out = tangent.cross(cross).normalized()
            if out.dot(face) < 0:
                out = -out
            w = radius*max(.012, 1.93*(t+.012)**.62*(1-t)**.70)
            frame.append((p,cross*w,out*w))
        xs = [1-k/5 for k in range(11)]
        # Raised sides around a shallow bowl, folded along the midrib.
        top = [(x, .30*abs(x)**2.2+.09*max(0.,1-abs(x)/.16)-.10) for x in xs]
        section = top+[(x, h-.075) for x,h in reversed(top)]
        rows = [[p+cross*x+out*h for x,h in section] for p,cross,out in frame]
        self.shell(rows, self.petals, back, across=[.5+.5*x for x,_ in section])
        if edged:
            for side in (-1,1):
                self.wire([p+side*cross+out*.18 for p,cross,out in frame], self.gold, 1.5, face)

    def lotus(self):
        # An open crystal lotus. Its petals fan from the armpit past the shoulder.
        for back in (False,True):
            for edged, radius, points in (
                    (True, 28, [(-34,-66,-6),(-14,-78,42),(6,-58,84),(28,-30,142)]),
                    (False,27, [(-30,-72,-10),(12,-92,24),(48,-70,62),(98,-34,104)]),
                    (True, 26, [(-32,-74,-22),(14,-94,-28),(62,-74,-22),(118,-34,-34)]),
                    (False,27, [(-30,-78,-16),(14,-102,2),(62,-84,18),(122,-40,32)]),
                    (False,21, [(-40,-80,-14),(-40,-98,18),(-28,-88,46),(-16,-66,84)]),
                    (False,16, [(-36,-86,-18),(-10,-106,2),(12,-102,24),(34,-88,46)])):
                self.petal(points,radius,back=back,edged=edged)
            self.pin(-37,-92,-20,11,17,back)

    def phoenix(self):
        # A sculpted gold saddle. The crest flares over the shoulder and
        # two long flames sweep around inlaid lacquer and cabochons.
        self.feather([(-26,0,64),(34,0,96),(78,0,60),(116,0,104)],
                     44,self.face,bridge=True,engraving=True)
        for back in (False,True):
            self.feather([(-46,-64,34),(6,-104,34),(58,-86,4),(112,-32,-46)],
                         31,self.face,back=back,engraving=True)
            self.feather([(-50,-66,44),(-14,-92,66),(36,-74,70),(84,-30,98)],
                         15,self.gold,back=back)
            self.feather([(-56,-68,38),(-32,-100,-4),(24,-104,-34),(84,-52,-62)],
                         14,self.gold,back=back)
            self.feather([(-52,-72,30),(-56,-88,2),(-46,-90,-24),(-22,-88,-44)],
                         10,self.gold,back=back)
            self.pin(2,-101,28,13,19,back)
            self.pin(52,-92,2,8,12,back)


def pauldrons(tailor, side):
    """Add the matching shoulder plate to the shared Armor layer."""
    crown = tailor.design["crown"]
    red, _, blue = tailor.design["gem"]
    fire = crown == "phoenix" or (crown == "none" and red > blue)
    guard = _Guard(tailor, side, fire)
    guard.supple = tailor.flow
    guard.cap()
    if tailor.flow:
        # The petals ride their own joint, the lames below stay on the arm.
        guard.supple = False
        guard.weights = [("Pauldron"+side, 1.)]
    if fire:
        guard.phoenix()
    else:
        guard.lotus()
