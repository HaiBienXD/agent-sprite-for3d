"""Cupped shoulder armor with chased edges and raised enamel inlays."""
from math import cos, pi, sin, tau

from mathutils import Vector

from human_hands import _paint


def _palette(tailor, fire):
    gem = tailor.design["gem"]
    def tint(base, amount):
        return tuple(min(1., a + amount*b) for a,b in zip(base,gem))
    if fire:
        face = tint((.067,.011,.013), .25)
        shadow = tint((.028,.007,.015), .072)
        light = (.98,.585,.225)
    else:
        face = tint((.40,.47,.56), .40)
        shadow = tint((.062,.111,.225), .14)
        light = (.78,.89,.99)
    return (tailor.gold, tailor.trim, _paint("Gilded rim", (1,.72,.32), .72,.22),
            _paint("Recess", (.18,.058,.017), .64,.34),
            _paint("Shoulder enamel", face, .47,.28),
            _paint("Underwing", shadow, .43,.34),
            _paint("Feather edge", light, .63,.23))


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
        self.layer = tailor.armor
        self.scale = (.001*tailor.build*self.sign, .001*tailor.depth, .001*tailor.build)
        if not hasattr(tailor, "_pauldron_palette"):
            tailor._pauldron_palette = _palette(tailor, fire)
        self.gold, self.gem, self.rim, self.etch, self.face, self.dark, self.light = tailor._pauldron_palette

    def shell(self, rings, mat, reverse=False):
        rows = []
        for ring in rings:
            if (self.sign < 0) != reverse:
                ring = reversed(ring)
            rows.append([((self.origin.x+x*self.scale[0], self.origin.y+y*self.scale[1],
                           self.origin.z+z*self.scale[2]), self.weights, (0,0)) for x,y,z in ring])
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

    def cap(self):
        # A domed seat follows the upper deltoid. Its lower edge sweeps
        # from the armpit into a small point on the outside of the arm.
        outer = Vector((-self.axis.z,0,self.axis.x))
        def ring(t, w, depth, scallop=0):
            points = []
            for j in range(48):
                angle = j*tau/48
                x,y = cos(angle),sin(angle)
                length = t+scallop*(.58*x+.42*max(0,x)**12)
                points.append(self.axis*length + outer*(w*x)+Vector((0,depth*y,0)))
            return points
        self.shell([ring(*p) for p in (
            (-71,8,9),(-66,30,32),(-54,47,51),(-38,59,63),(-18,69,72),
            (3,73,76,5),(20,72,74,11),(35,70,72,20),(39,69,70,24),
            (40,68,69,25),(40,62,62,25),(22,54,54))], self.dark, True)
        for t,w,d,mat in ((38,70,2.1,self.gold),(31,71,.82,self.rim)):
            self.shell([ring(t+offset,w+bulge,w+bulge+1,23) for offset,bulge in
                        ((-d,-3),(-d,.6),(0,1.4),(d,.5),(d,-3))], mat, True)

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
            self.wire([point(i,side*.953,.101) for i in range(17)],self.rim,.93,normal)
        self.wire([point(i,0,.37) for i in range(17)],self.light,.9,normal)
        if engraving:
            for side in (-1,1):
                for start in (2,5):
                    vein = []
                    for i in range(8):
                        x = .63*(i/7)**1.62
                        h = .37-.386*min(.5,x)-.16*max(0,x-.5)
                        vein.append(point(i+start,side*x,h))
                    self.wire(vein,self.rim,.68,normal)

    def lotus(self):
        # White jade lotus. The outer tips peel away from the supporting cup.
        self.feather([(7,0,69),(76,0,74),(75,0,19),(91,0,-19)],
                     39,self.face,bridge=True,engraving=True)
        for back in (False,True):
            self.feather([(-39,-77,-21),(-8,-95,-43),(53,-87,-50),(96,-35,-31)],
                         20,self.face,back=back)
            self.feather([(-36,-74,-16),(23,-84,-27),(50,-73,38),(88,-25,53)],
                         25,self.face,back=back,engraving=True)
            self.feather([(-43,-79,-17),(-10,-88,31),(28,-51,53),(33,-11,111)],
                         23,self.face,back=back,engraving=True)
            self.feather([(-50,-83,-20),(-66,-94,15),(-36,-81,48),(-32,-56,78)],
                         15,self.light,back=back)
            self.feather([(-49,-83,-21),(-22,-98,-16),(11,-85,-3),(27,-82,14)],
                         10,self.dark,back=back)
            self.pin(-43,-88,-17,10,16,back)

    def phoenix(self):
        # Vermilion lacquer. Narrow gold flight feathers fold below a tall
        # curling crest, exposing the dark backing between the layers.
        self.feather([(12,0,62),(76,0,86),(89,0,15),(100,0,-39)],
                     36,self.face,bridge=True,engraving=True)
        for back in (False,True):
            self.feather([(-31,-80,-6),(11,-90,-12),(53,-74,-49),(80,-39,-56)],
                         19,self.dark,back=back)
            self.feather([(-18,-81,23),(12,-97,-3),(59,-87,-41),(96,-31,-34)],
                         16,self.gold,back=back)
            self.feather([(-15,-78,21),(18,-93,15),(56,-55,-5),(98,-21,6)],
                         25,self.face,back=back,engraving=True)
            self.feather([(-42,-77,5),(-10,-85,47),(51,-59,30),(32,-30,94)],
                         19,self.face,back=back)
            self.feather([(-29,-83,21),(-2,-98,6),(28,-77,71),(64,-52,63)],
                         13,self.gold,back=back)
            self.feather([(-58,-73,14),(-24,-94,-13),(-5,-95,41),(-27,-72,72)],
                         14,self.gold,back=back)
            self.pin(13,-90,30,14,19,back)


def pauldrons(tailor, side):
    """Add the matching shoulder plate to the shared Armor layer."""
    crown = tailor.design["crown"]
    red, _, blue = tailor.design["gem"]
    fire = crown == "phoenix" or (crown == "none" and red > blue)
    guard = _Guard(tailor, side, fire)
    guard.cap()
    if fire:
        guard.phoenix()
    else:
        guard.lotus()
