"""Separate skinned coiffures in the portrait's measured eye units."""
from math import pi, tau

import bpy
import numpy as np


def _unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-8)


def _spline(knots, steps=4):
    # Sample position and width together for a continuous taper.
    p = np.array([knots[0], *knots, knots[-1]], float)
    a, b, c, d = (p[k:k+len(knots)-1, None, :] for k in range(4))
    t = np.arange(steps)[None,:,None]/steps
    values = b + .5*t*((c-a) + t*((2*a-5*b+4*c-d) + t*(3*(b-c)+d-a)))
    return np.vstack((values.reshape(-1, p.shape[1]), p[-1]))


class _Locks:
    def __init__(self):
        self.points = []
        self.faces = []
        self.tint = []

    def surface(self, grid, value):
        """Close the two ends of a periodic loft with triangle fans."""
        m, n = grid.shape[:2]
        offset = len(self.points)
        self.points.extend(grid.reshape(-1, 3).tolist())
        self.tint.extend(value.ravel().tolist())
        i = np.arange(n*(m-1))
        j = i+1-n*(i%n == n-1)
        self.faces.extend((offset+np.column_stack((i, j, j+n, i+n))).tolist())
        for row in (0, m-1):
            pole = len(self.points)
            self.points.append(grid[row].mean(axis=0).tolist())
            self.tint.append(float(value[row].mean()))
            for k in range(n):
                a, b = offset+row*n+k, offset+row*n+(k+1)%n
                self.faces.append([pole,a,b] if row else [pole,b,a])

    def lock(self, side, path, tone=1, flat=.56, n=16, glints=0):
        """Sweep a ridged elliptical section along a cubic guide."""
        curve = _spline(path)
        p = curve[:,:3]
        p[:,0] *= side
        r = np.maximum(curve[:,3], .006)
        tangent = _unit(np.gradient(p, axis=0))
        across = _unit(np.cross((0,-1,0), tangent))
        normal = np.cross(tangent, across)
        u = np.arange(n)[None,:]*tau/n
        t = np.linspace(0,1,len(p))[:,None]
        lines = np.sin(5*u+side*.86*t) + .55*np.cos(7*u-t)
        spread = np.cos(u)[:,:,None]*across[:,None]
        lift = np.sin(u)[:,:,None]*normal[:,None]*flat
        grid = p[:,None] + (r[:,None]*(1+.041*lines))[:,:,None]*(spread+lift)
        self.surface(grid, tone*(.62+.37*np.sin(pi*t)+.163*lines))
        # Narrow ridges follow the curved front plane. Vary their path
        # along the length so they fork and taper like combed strands.
        for k, offset in enumerate(np.linspace(-.79,.74,glints)):
            f = side*(offset+.109*np.sin(5*t+k*3))
            spread = f*across + np.sqrt(1-f*f)*flat*normal
            streak = p + (r[:,None]*.988 + .013*np.sin(pi*t))*spread
            w = .047*r[:,None] + .002
            angle = np.arange(6)[None,:,None]*tau/6
            cross = np.cos(angle)*across[:,None] + np.sin(angle)*normal[:,None]
            grid = streak[:,None] + w[:,:,None]*cross
            self.surface(grid, tone*(.66+.39*(k%2)+.24*np.sin(pi*t))*np.ones((1,6)))

    def scalp(self):
        # The front edge follows the temples down to the nape. Wind the
        # meridians toward the back as the hair rises into the topknot.
        u = np.arange(224)[None,:]*tau/224
        t = np.linspace(0,.996,33)[:,None]
        a = np.minimum(u, tau-u)
        edge = np.interp(a, [0,.21,.52,.89,1.12,1.39,1.67,1.98,pi],
                         [1.76,1.92,1.62,.76,-.12,.035,-.43,-1.25,-1.82])
        phi = (1-t)*np.arccos((edge-1.0)/np.where(edge<1,3.35,2.92))
        theta = u + .68*np.sin(u)*(1-(1-t)**5)
        wave = 21*u + .77*np.sin(5*u) + .34*np.sin(4*t)
        groove = .66*np.cos(wave) + .34*np.cos(2*wave+1.2)
        fibers = np.sin(69*u+.74*np.cos(3*t))
        rad = 1 + .026*groove + .006*fibers
        x = 2.78*np.sin(theta)*np.sin(phi)*rad
        y = .13 - 3.45*np.cos(theta)*np.sin(phi)*rad
        z = 1.0 + np.where(phi>pi/2,3.35,2.92)*np.cos(phi)*rad
        grid = np.stack((x,y,z),axis=-1)
        # Round the roots under the skull to leave no open rim or bald seam.
        inset = grid[0] * [.8,.8,.88] + [0,0,.19]
        root = grid[0] * [.951,.951,.987] + [0,0,-.033]
        tint = .78 + .19*groove + .098*fibers
        self.surface(np.concatenate(([inset,root],grid)), np.vstack((tint[0]*.54,tint[0]*.74,tint)))

    def knot(self):
        # Twist the grooves of the bun over the crown with the tie buried
        # under the shell. Offset the axis to keep the silhouette organic.
        u = np.arange(144)[None,:]*tau/144
        v = np.linspace(-1.56,1.56,33)[:,None]
        angle = u + .57*v
        line = 13*u + .68*np.cos(4*u)
        ridge = np.sin(line) + .31*np.cos(2*line) + .21*np.sin(4*line+.66*v)
        roll = 1 + .026*ridge
        radius = np.cos(v)*roll
        x = 2.04*radius*np.sin(angle)-.056*np.sin(v)
        y = .20 - 1.78*radius*np.cos(angle)
        z = 4.47 + 1.53*np.sin(v)*(1+.027*ridge*np.cos(v))
        self.surface(np.stack((x,y,z),axis=-1), .85+.135*ridge+.137*np.cos(58*u+v))

    def fringe(self, side, cropped, curl):
        # Raised center part, temple lock and finer separated flyaways.
        self.lock(side, [(.055,-2.96,1.83,.17), (.31,-3.15,2.18,.33),
            (.81,-3.15,2.32,.47), (1.32,-2.95,1.89,.48),
            (1.78,-2.56,.98,.41), (2.15,-2.06,.26,.32),
            (2.48,-1.43,-.06,.18), (2.89,-.98,.14,.009)], n=28, glints=5)
        self.lock(side, [(.08,-2.82,2.22,.21), (.68,-2.87,2.60,.31),
            (1.33,-2.73,2.33,.39), (1.89,-2.37,1.58,.36),
            (2.35,-1.79,.64,.29), (2.77,-.93,.23,.13),
            (2.76,-.41,.41,.012)], .90, glints=2)
        self.lock(side, [(.19,-3.02,1.85,.055), (.62,-3.28,2.05,.102),
            (1.09,-3.29,1.77,.070), (1.24,-3.17,1.11,.028),
            (1.36,-3.04,.57,.008)], 1.08, n=8)
        self.lock(side, [(1.46,-2.93,1.88,.064), (1.72,-2.98,1.35,.078),
            (2.06,-2.53,.51,.061), (2.46,-1.99,.01,.033),
            (2.81,-1.67,-.018,.007)], 1.13, n=8)
        self.lock(side, [(.12,-2.75,2.18,.03), (.66,-2.88,2.89,.045),
            (1.48,-2.58,2.59,.028), (2.24,-1.87,1.59,.011)], .965, n=8)
        self.lock(side, [(2.20,-1.34,.05,.11), (2.38,-.97,-.32,.091),
            (2.39,-.99,-.86,.046),(2.22,-1.01,-1.31,.007)], .74,n=10)
        if cropped:
            return
        wave = .265 if curl else .035
        self.lock(side, [(1.64,-2.28,1.30,.12), (1.93,-2.39,.60,.234),
            (2.18,-2.07,-.09,.224), (2.26,-1.80,-.72,.159),
            (2.05-wave,-1.78,-1.51,.112), (1.80-wave,-1.74,-2.22,.065),
            (1.59+1.88*wave,-1.54,-2.72,.008)], 1.03, n=18, glints=2)
        self.lock(side, [(2.24,-1.75,.11,.072), (2.37,-1.64,-.34,.073),
            (2.31+wave,-1.59,-1.07,.052), (2.23+wave,-1.56,-1.62,.029),
            (1.97,-1.58,-2.10,.006)], .92, n=8)

    def fall(self):
        for k in range(-5,6):
            f = k/5
            turn = .53*np.sin(k*4)
            self.lock(1, [(f*1.8,1.4,2.58,.39), (f*2.32,2.36-f*f,1.27,.68),
                (f*2.40,2.95-f*f*1.35,-.93,.59),
                (f*2.16+turn*.23,3.36-f*f,-3.23,.49),
                (f*2.64+turn,3.95-f*f,-5.28,.42),
                (f*2.62+turn,4.3-f*f,-7.16+turn,.26),
                (f*1.89,5.14-f*f,-9.8+2*f*f+turn,.018)], .85+.14*np.cos(k*5))


def build(rig, fit, color, style):
    """Create an editable, closed mesh with one skinned head influence."""
    if style not in ("bun","loose","short"):
        raise ValueError("Hair style must be bun, loose or short")
    cx, eye, r = fit[:3]
    locks = _Locks()
    locks.scalp()
    for side in (-1,1):
        locks.fringe(side, style == "short", np.mean(color) < .15)
    if style == "bun":
        locks.knot()
    elif style == "loose":
        locks.fall()
    mesh = bpy.data.meshes.new("Hair")
    xyz = np.asarray(locks.points)*r + (cx,0,eye)
    mesh.from_pydata(xyz.tolist(), [], locks.faces)
    mesh.update()
    mesh.polygons.foreach_set("use_smooth", [True]*len(locks.faces))
    tone = np.ones((len(xyz),4),np.float32)
    tone[:,:3] = np.clip(np.asarray(locks.tint)[:,None]*color,0,1)
    mesh.color_attributes.new(name="Fibers",type="FLOAT_COLOR",domain="POINT").data.foreach_set(
        "color",tone.ravel())
    mat = bpy.data.materials.new("Hair silk")
    mat.use_nodes = True
    mat.diffuse_color = (*color,1)
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = .48
    tint = mat.node_tree.nodes.new("ShaderNodeVertexColor")
    tint.layer_name = "Fibers"
    tint.location = (-460,240)
    mat.node_tree.links.new(tint.outputs["Color"],shader.inputs["Base Color"])
    mesh.materials.append(mat)
    hair = bpy.data.objects.new("Hair",mesh)
    bpy.context.scene.collection.objects.link(hair)
    hair.vertex_groups.new(name="Head").add(list(range(len(xyz))), 1, "REPLACE")
    hair.modifiers.new("Skin","ARMATURE").object = rig
    return hair
