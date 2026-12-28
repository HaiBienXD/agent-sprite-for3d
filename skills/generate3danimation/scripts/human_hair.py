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
        curve = _spline(path, 5 if glints else 4)
        p = curve[:,:3]
        p[:,0] *= side
        r = np.maximum(curve[:,3], .006)
        tangent = _unit(np.gradient(p, axis=0))
        across = _unit(np.cross((0,-1,0), tangent))
        normal = np.cross(tangent, across)
        u = np.arange(n)[None,:]*tau/n
        t = np.linspace(0,1,len(p))[:,None]
        lines = np.sin(6*u+side*.86*t) + .55*np.cos(9*u-t)
        fine = np.cos(31*u+1.3*t)+.75*np.cos(41*u-t)
        spread = np.cos(u)[:,:,None]*across[:,None]
        lift = np.sin(u)[:,:,None]*normal[:,None]*flat
        grid = p[:,None] + (r[:,None]*(1+.026*lines+.008*fine))[:,:,None]*(spread+lift)
        # Glints break up along each bend and fade toward the roots.
        shine = np.exp(-((t-.33-.032*np.cos(3*u))/.087)**2)
        value = .38+.32*np.sin(pi*t)+.083*lines+.184*fine+.36*shine
        self.surface(grid, tone*np.clip(value,.14,1.7))
        # Narrow ridges follow the curved front plane. Vary their path
        # along the length so they fork and taper like combed strands.
        for k, offset in enumerate(np.linspace(-.79,.74,glints)):
            f = side*(offset+.109*np.sin(5*t+k*3))
            spread = f*across + np.sqrt(1-f*f)*flat*normal
            streak = p + (r[:,None]*1.002 + .025*np.sin(pi*t))*spread
            w = (.015+.010*np.cos(5*k)**2)*r[:,None] + .002
            angle = np.arange(6)[None,:,None]*tau/6
            cross = np.cos(angle)*across[:,None] + np.sin(angle)*normal[:,None]
            grid = streak[:,None] + w[:,:,None]*cross
            self.surface(grid, tone*(.49+.30*(k%2)+.19*np.sin(pi*t))*np.ones((1,6)))

    def flyaways(self, grid, count, width, lift):
        """Follow a larger lock, with shallow independent arcs at its surface."""
        m, n = grid.shape[:2]
        angular = np.roll(grid,-1,axis=1)-np.roll(grid,1,axis=1)
        normal = _unit(np.cross(angular,np.gradient(grid,axis=0)))
        rows = np.arange(m)
        t = np.linspace(0,1,m)
        for k in range(count):
            # Uneven spacing gives clusters of fine hairs rather than ribs.
            i = (k + .36*np.cos(k*3.7))*n/count
            drift = .012*np.sin(k*3.86+t*pi*1.45)
            cols = np.rint(i+n*drift).astype(int)%n
            p = grid[rows,cols]
            radius = width*(.9+.23*np.cos(k*5.6))
            arc = (lift+radius)*np.sin(t*pi*(1+.14*np.sin(k*2.32)))-.018
            arc += .022*np.sin(k*42.6+t*tau)
            # End each fiber under the surface to avoid floating fragments.
            arc[0] = arc[-1] = -.053
            out = normal[rows,cols]
            p = p + arc[:,None]*out
            p[1:-1] = (p[:-2]+2*p[1:-1]+p[2:])*.25
            across = _unit(np.cross(np.gradient(p,axis=0),out))
            angle = np.arange(5)[None,:,None]*tau/5
            taper = radius*(.18+.82*np.sin(pi*t))
            section = out[:,None]*np.cos(angle)+across[:,None]*np.sin(angle)
            xyz = p[:,None]+section*taper[:,None,None]
            self.surface(xyz, (.81+.18*np.cos(k*1.39)+.09*np.sin(t[:,None]*4))*np.ones((1,5)))

    def scalp(self):
        # The front edge follows the temples down to the nape. Wind the
        # meridians toward the back as the hair rises into the topknot.
        u = np.arange(480)[None,:]*tau/480
        t = np.linspace(0,.996,24)[:,None]
        a = np.minimum(u, tau-u)
        edge = np.interp(a, [0,.21,.52,.89,1.12,1.39,1.67,1.98,pi],
                         [1.76,1.92,1.62,.76,-.12,.035,-.43,-1.25,-1.82])
        phi = (1-t)*np.arccos((edge-1.0)/np.where(edge<1,3.35,2.92))
        theta = u + .62*np.sin(u)*(1-(1-t)**7)
        theta += .022*np.sin(7*u+2*t)*np.sin(t*pi)
        wave = 24*u + 1.42*np.sin(5*u) + .76*np.sin(4*t)
        groove = .66*np.cos(wave) + .34*np.cos(2*wave+1.2)
        fibers = (np.sin(91*u+1.35*np.sin(9*u+2*t))
                  + .8*np.sin(137*u+3.7*np.cos(11*u-t)) + .68*np.sin(213*u+t))
        rad = 1 + .011*groove + .0019*fibers
        x = 2.78*np.sin(theta)*np.sin(phi)*rad
        y = .13 - 3.45*np.cos(theta)*np.sin(phi)*rad
        z = 1.0 + np.where(phi>pi/2,3.35,2.92)*np.cos(phi)*rad
        grid = np.stack((x,y,z),axis=-1)
        # Round the roots under the skull to leave no open rim or bald seam.
        inset = grid[0] * [.8,.8,.88] + [0,0,.19]
        root = grid[0] * [.951,.951,.987] + [0,0,-.033]
        shine = np.exp(-((t-.47-.058*np.sin(4*u))/.12)**2)
        tint = (.64 + .061*groove + .168*fibers)*(.81+.15*np.sin(pi*t)+.20*shine)
        tint = np.clip(tint,.15,1.6)
        self.flyaways(grid[:20], 37, .010, .032)
        self.surface(np.concatenate(([inset,root],grid)), np.vstack((tint[0]*.54,tint[0]*.74,tint)))

    def knot(self):
        # Twist the grooves of the bun over the crown with the tie buried
        # under the shell. Offset the axis to keep the silhouette organic.
        u = np.arange(300)[None,:]*tau/300
        v = np.linspace(-1.56,1.56,22)[:,None]
        angle = u + .47*v + .17*np.sin(3*u+2*v) + .025*np.cos(6*u+2*v)
        line = 19*u + 1.05*np.cos(4*u)
        ridge = np.sin(line) + .31*np.cos(2*line) + .21*np.sin(4*line+.66*v)
        thread = np.cos(67*u+.86*v+np.cos(11*u))+.71*np.sin(114*u-v)
        roll = 1 + .014*ridge + .004*thread
        radius = np.cos(v)*roll
        x = 2.04*radius*np.sin(angle)-.056*np.sin(v)
        y = .20 - 1.78*radius*np.cos(angle)
        z = 4.47 + 1.53*np.sin(v)*(1+.013*ridge*np.cos(v))
        grid = np.stack((x,y,z),axis=-1)
        self.surface(grid, .74+.069*ridge+.207*thread)
        self.flyaways(grid[3:-1], 21, .012, .044)

    def fringe(self, side, cropped, curl):
        # Raised center part, temple lock and finer separated flyaways.
        self.lock(side, [(.025,-3.01,1.78,.106), (.262,-3.14,2.09,.281),
            (.77,-3.15,2.23+.061*side,.431), (1.32,-2.93,1.86+.09*side,.460),
            (1.78,-2.56,.98,.41), (2.15,-2.06,.26,.32),
            (2.48,-1.43,-.06,.18), (2.89,-.98,.14,.009)], n=86, glints=11)
        self.lock(side, [(.015,-2.90,2.10,.18), (.66,-2.87,2.55+.081*side,.31),
            (1.33,-2.73,2.33,.39), (1.89,-2.37,1.58,.36),
            (2.35,-1.79,.64,.29), (2.77,-.93,.23,.13),
            (2.76,-.41,.41,.012)], .91, n=52, glints=5)
        self.lock(side, [(.19,-3.02,1.85,.055), (.62,-3.28,2.05,.102),
            (1.09,-3.29,1.77,.070), (1.24,-3.17,1.11,.028),
            (1.36,-3.04,.57,.008)], 1.08, n=8)
        self.lock(side, [(1.46,-2.93,1.88,.064), (1.72,-2.98,1.35,.078),
            (2.06,-2.53,.51,.061), (2.46,-1.99,.01,.033),
            (2.81,-1.67,-.018,.007)], 1.13, n=8)
        self.lock(side, [(.12,-2.75,2.18,.03), (.66,-2.88,2.89,.033),
            (1.48,-2.58,2.59,.028), (2.24,-1.87,1.59,.011)], .965, n=8)
        self.lock(side, [(2.20,-1.34,.05,.11), (2.38,-.97,-.32,.091),
            (2.39,-.99,-.86,.046),(2.22,-1.01,-1.31,.007)], .74,n=10)
        # Wisps follow the helix and disappear behind the ear. A few lift
        # from the nape and curl back under the bound hair.
        self.lock(side, [(2.46,-1.22,.66,.047),(2.66,-.43,.02,.048),
            (2.48,.12,-.50,.039),(2.24,.51,-1.19,.019),
            (1.67,1.12,-1.74,.004)], .94,n=8)
        self.lock(side, [(2.51,.07,.37,.031),(2.48,.66,-.31,.033),
            (2.17,1.12,-1.13,.03),(1.61,1.32,-1.70,.011),
            (1.18,1.57,-2.26,.006)], .82,n=8)
        self.lock(side, [(2.35,.97,-.08,.024),(2.23,1.47,-.66,.022),
            (1.89,1.66,-1.45,.019),(1.52,1.64,-1.92,.011),
            (1.57,1.36,-2.38+.12*side,.005)], .96,n=7)
        self.lock(side, [(.05,-2.97,1.87,.054),(.32,-3.19,2.39,.065),
            (.84,-3.27,2.71,.04),(1.58,-2.99,2.26,.018),
            (2.03,-2.29,1.67,.006)],.86,n=8)
        # A few offsets in the part prevent a mechanical mirror seam.
        self.lock(side, [(.018,-3.02,1.83,.054),(.15,-3.18,2.24,.11),
            (.53,-3.17,2.62,.122), (1.18,-2.96,2.65+.07*side,.092),
            (1.73,-2.62,2.18,.034), (2.17,-2.12,1.51,.005)],.79,n=14)
        self.lock(side, [(.027,-3.07,1.82,.035),(.23,-3.17,2.10,.062),
            (.53,-3.31,2.23,.056), (1.0,-3.33,2.17,.031),
            (1.59,-3.03,1.55,.009)],.82,n=8)
        self.lock(side, [(.03,-3.06,1.85,.011),(.32,-3.27,2.10,.019),
            (.74,-3.36,1.99,.028), (1.15,-3.32,1.37,.019),
            (1.21,-3.12,.65+.06*side,.006)],.76,n=8)
        self.lock(side, [(.40,-3.22,2.08,.061), (.9,-3.30,1.89,.071),
            (1.24,-3.14,1.36,.048), (1.37,-3.09,.83,.024),
            (1.58,-2.83,.41+.051*side,.005)],.89,n=8)
        self.lock(side, [(1.41,-2.91,1.57,.054), (1.65,-2.88,.97,.046),
            (1.91,-2.73,.31,.027), (2.31,-2.22,-.06,.016),
            (2.71,-1.67,-.31,.006)],.98,n=8)
        if cropped:
            return
        wave = (.265 if curl else .035)+.024*side
        self.lock(side, [(1.64,-2.28,1.30,.12), (1.93,-2.39,.60,.234),
            (2.18,-2.07,-.09,.224), (2.26,-1.80,-.72,.159),
            (2.05-wave,-1.78,-1.51,.112), (1.80-wave,-1.74,-2.22,.055),
            (1.59+1.88*wave,-1.54,-2.59+.06*side,.006)], 1, n=29, glints=4)
        self.lock(side, [(2.24,-1.75,.11,.062), (2.37,-1.64,-.34,.051),
            (2.31+wave,-1.59,-1.07,.040), (2.23+wave,-1.56,-1.62,.029),
            (1.97,-1.58,-2.10,.006)], .92, n=8)

        self.lock(side, [(1.82,-2.43,.80,.051), (2.12,-2.31,.08,.058),
            (2.27,-2.17,-.73,.047), (2.09,-1.87,-1.61,.025),
            (1.84,-1.53,-2.18+.09*side,.006)],.86,n=9)
        self.lock(side, [(2.12,-2.13,.12,.038),(2.31,-2.09,-.34,.029),
            (2.21-wave,-1.96,-1.33,.022),(1.74-wave,-1.91,-2.03,.015),
            (1.60+wave,-1.62,-2.66,.006)],1.03,n=7)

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
    # Preserve the sampled hue and shift the shaded strands slightly
    # toward cool skylight, particularly on silver and platinum hair.
    value = np.asarray(locks.tint)[:,None]
    shade = np.clip(1-value,0,1)*np.array([.32,.225,.032])
    tone[:,:3] = np.clip(value*color*(1-shade),0,1)
    mesh.color_attributes.new(name="Fibers",type="FLOAT_COLOR",domain="POINT").data.foreach_set(
        "color",tone.ravel())
    mat = bpy.data.materials.new("Hair silk")
    mat.use_nodes = True
    mat.diffuse_color = (*color,1)
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = .56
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
