"""Layer folded fabric and trim on top of the anatomical figure."""
from math import pi, sin, cos, tau

from mathutils import Vector

from human_body import _weight
from human_hands import _paint
from human_jewelry import _Ornament, _lotus
from human_surface import cloth as _woven, floss


def _cord(layer, path, radius, mat):
    # Each sample carries the same skin weights as the adjacent fabric.
    rings = []
    for i,(p,weights,_) in enumerate(path):
        tangent = (Vector(path[min(i+1,len(path)-1)][0])-Vector(path[max(i-1,0)][0])).normalized()
        u = tangent.cross(Vector((0,0,1)))
        if u.length < .15:
            u = tangent.cross(Vector((0,1,0)))
        u.normalize()
        v = tangent.cross(u).normalized()
        rings.append([(Vector(p)+radius*(u*cos(j*tau/8)+v*sin(j*tau/8)),weights,(0,0))
                      for j in range(8)])
    layer.shell(rings, mat)


def _cloth(layer, grid, mat, thickness=.002):
    # The cut edge and the lining close each successive row, including
    # those that split apart near the thigh.
    rings = []
    for row in grid:
        inside = []
        for p,w,uv in reversed(row):
            direction = Vector((p[0],p[1],0)).normalized()
            inside.append((Vector(p)-direction*thickness,w,uv))
        rings.append(row+inside)
    layer.shell(rings,mat)


def _silk(tailor):
    if not hasattr(tailor, "brocade"):
        red = tailor.design["gem"][0] > tailor.design["gem"][2]
        base = (.215,.013,.028) if red else (.025,.069,.225)
        tailor.brocade = _woven(_paint("Woven silk",base,roughness=.44), tailor.surface)
        tailor.seam = floss(_paint("Thread",(.81,.488,.157),.62))
        tailor.lining = _woven(_paint("Inner satin",(.04,.007,.013) if red else (.009,.019,.071),
                                      roughness=.54), tailor.surface)
    return tailor.brocade


def collar(tailor):
    """Stand at the sides of the neck and taper to a crossover in front."""
    cloth = _silk(tailor)
    for sign in (-1,1):
        grid = []
        # Sweep the two folded leaves from the nape to the collarbone.
        for i in range(41):
            a = (pi+.025)*(1-i/40)
            v = max(0,cos(a))
            t = .968-.126*max(0,1-a/1.52)
            row = []
            for j in range(8):
                h=j/7
                # Roll the lapel out beyond the underlying tunic at the
                # clavicles, then close its inner edge against the neck.
                radius = .060 + .030*h + .016*h*v**2 + .022*v
                x = sign*((.065+.036*h)*sin(a)*tailor.scale - .009*v**4)
                y = -cos(a)*radius*tailor.depth - .0028*sign*v**4
                z = tailor.hip.z+tailor.height*(t-.040*h)
                if tailor.figure:
                    # Clear the taller, fitted shoulder seam under the fold.
                    z += .012 + .007*(1-v)
                    y -= .006*cos(a)*h
                weights = _weight("Chest","Head",(t-.038*h-.91)/.16)
                row.append(((x,y,z),weights,(0,0)))
            grid.append(row if sign>0 else row[::-1])
        _cloth(tailor.coat,grid,cloth)
        for k in (0,-1):
            _cord(tailor.coat,[r[k] for r in grid],.0017,tailor.seam)
        _cord(tailor.coat,[r[-2 if sign>0 else 1] for r in grid],.0007,tailor.seam)


def panels(tailor):
    """Overlapping split front and side panels, anchored under the sash."""
    _silk(tailor)
    layer = tailor.coat
    hem = tailor.design["hem"]
    red = tailor.design["gem"][0] > tailor.design["gem"][2]
    for panel in (-1,0,1):
        grid = []
        for i in range(29):
            h = i/28
            row = []
            for j in range(29):
                u = j/28
                if not panel:
                    a = (2*u-1)*(.32+.107*h)
                    fall = (.017-.06*abs(u-.5)) if not red else (.06-.108*abs(u-.5))
                else:
                    outer = u if panel>0 else 1-u
                    a = panel*(.27+.224*h+outer*(pi-.252-.224*h))
                    fall = .068 - .119*sin(outer*pi) + .067*outer**3
                fold = 1 + (.013+.037*h)*cos(16*a-.2*h) + .009*sin(23*a+.6)
                t = .298 + (hem-.298)*h - h*h*fall
                w = .132+.091*h**.83
                d = .095+.047*sin(h*pi*.68)+.013*h + (.005 if panel==0 else 0)
                if tailor.figure:
                    # Leave clearance behind the hip in the high knee pose.
                    flare = h*h*(3-2*h)
                    w += .012*flare
                    d += (.012+.028*max(0, -cos(a)))*flare
                x = tailor.hip.x+sin(a)*w*fold*tailor.scale
                y = -cos(a)*d*fold*tailor.depth
                z = tailor.hip.z+t*tailor.height
                lift = min(1,max(0,(.156-t)/.28)) * min(1,2.75*abs(sin(a)))
                weights = _weight("Pelvis","Thigh.L" if a>0 else "Thigh.R",lift)
                if tailor.figure:
                    lift = max(lift, min(.93, max(0., (.192-t)/.23)) * min(1., 4*abs(sin(a))))
                    weights = _weight("Pelvis","Thigh.L" if a>0 else "Thigh.R",lift)
                tex_z = tailor.hip.z+(.275-(.26-hem)*h)*tailor.height
                uv = tailor.ref.uv("body",max(tex_z,tailor.ref.bounds["body"][2]+.035),sin(a))
                row.append(((x,y,z),weights,uv))
            grid.append(row)
        _cloth(layer,grid[::-1],tailor.ref.paint)
        for k in (0,-1):
            if panel and panel*k>0:
                continue
            _cord(layer,[r[k] for r in grid],.0021,tailor.seam)
        _cord(layer,grid[-1],.0024,tailor.seam)
        _cord(layer,grid[-2],.00093,tailor.seam)


def clasp(tailor):
    """A relief clasp over the woven waist wrap and hanging bead chains."""
    _silk(tailor)
    layer=tailor.belt
    red=tailor.design["gem"][0]>tailor.design["gem"][2]
    enamel = (.64,.018,.035) if red else (.16,.59,.88)
    palette = [_paint("Lotus petal",enamel,.32,.26),tailor.gold,tailor.lining,tailor.trim]
    blossom = _Ornament()
    _lotus(blossom,red)
    # Reuse the radial cuts of the diadem at the appropriate belt scale.
    origin = Vector((tailor.hip.x,-.098*tailor.depth,tailor.hip.z+.355*tailor.height))
    start = len(layer.points)
    for p in blossom.points:
        pos = origin+Vector((p.x*.037,(p.y+1.68)*.032,(p.z-4.51)*.036))
        layer.points.append(tuple(pos))
        layer.uv.append((0,0))
        for name,amount in _weight("Pelvis","Chest",(.355-.09)/.43):
            layer.weights[name,amount].append(len(layer.points)-1)
    for face,slot in zip(blossom.faces,blossom.slots):
        if palette[slot] not in layer.palette:
            layer.palette.append(palette[slot])
        layer.slots.append(layer.palette.index(palette[slot]))
        layer.faces.append(tuple(start+i for i in face))
    for side in (-1,1):
        for j in range(2):
            cord=[]
            for k in range(29):
                t=k/28
                a=side*(.26+1.07*t)
                b=.365+.012*j+.04*t-(.061+.023*j)*sin(pi*t)
                p=(tailor.hip.x+(.135-.027*t**5)*tailor.scale*sin(a),-(.108-.024*t**5)*tailor.depth*cos(a),
                   tailor.hip.z+b*tailor.height)
                cord.append((p,_weight("Pelvis","Chest",(b-.09)/.43),(0,0)))
            _cord(layer,cord,.00124,tailor.gold)
