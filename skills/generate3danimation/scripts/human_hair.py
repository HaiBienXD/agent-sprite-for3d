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


    def silk(self, path, tone=1., depth=.34, twist=0., wisps=0, sides=24, axis=(1,0,0)):
        """A broad lock with rolled edges and a rotating, tapered section."""
        curve = _spline(path)
        p = curve[:,:3]
        width = np.maximum(.003,curve[:,3])
        tangent = _unit(np.gradient(p,axis=0))
        u = np.linspace(0,1,len(curve))
        # Transport the cross section over the rising crest of a ponytail,
        # even where the guide points straight back at the camera.
        frame = np.empty_like(p)
        along = np.asarray(axis,dtype=float)
        for i,v in enumerate(tangent):
            across = along - v*np.dot(v,along)
            if np.dot(across,across)<1e-9:
                across = np.cross(v,(0.,1.,0.))
            along = _unit(across)
            angle = twist*(u[i]-.23*np.sin(2*pi*u[i]))
            frame[i] = along*np.cos(angle)+np.cross(v,along)*np.sin(angle)
        normal = np.cross(tangent,frame)
        t = u[:,None]
        theta = np.arange(sides)[None,:]*tau/sides
        x, y = np.cos(theta), np.sin(theta)
        line = 8*theta + .93*np.sin(3*theta+4*t)
        rib = np.sin(line)+.51*np.cos(1.68*line-2*t)
        fiber = np.cos(17*theta+1.4*t)+.56*np.sin(23*theta-2.3*t)
        roundness = depth*(1+.115*np.sin(7*t))
        plane = x[:,:,None]*frame[:,None]
        plane += (y*roundness+.085*(1-x*x))[:,:,None]*normal[:,None]
        grid = p[:,None]+plane*(width[:,None]*(1+.033*rib+.008*fiber))[:,:,None]
        shine = np.exp(-((t-.34-.056*x)/.075)**2)+.57*np.exp(-((t-.72+.04*x)/.054)**2)
        tint = .49+.24*np.sin(pi*t)+.066*rib+.113*fiber+.34*shine
        self.surface(grid,tone*np.clip(tint,.24,1.48))

        # Narrow, independently tapered threads peel away from either edge.
        for k in range(wisps):
            s = 1 if k%2 else -1
            f = s*(.88+.24*np.cos(3.7*k+5*u))
            fly = np.sin(pi*u)
            w = width*f + s*fly*(.09+.064*np.cos(6*u+3*k))
            h = width*(depth*(.4+.53*np.sin(k*4.5+4*u))+.07)
            strand = p + w[:,None]*frame + (h+.056*fly)[:,None]*normal
            size = (.003+.012*fly)*(.74+.34*np.sin(8*u+k)**2)
            size[[0,-1]] = .001
            a = np.arange(5)[None,:,None]*tau/5
            halo = strand[:,None]+size[:,None,None]*(np.cos(a)*frame[:,None]+np.sin(a)*normal[:,None])
            self.surface(halo, (.77+.22*fly[:,None]+.14*np.cos(k*5))*np.ones((1,5)))

    def part(self, high):
        # Sweep away from the brow on the short side. Let the opposite
        # side settle lower, then lift the tips over the ear ornaments.
        shift = .78 if high else -.37
        for side in (-1,1):
            wide = side*shift < 0
            part = side*shift
            low = (.66 if high else .29) if wide else 0.
            def sweep(path,*args,**kwargs):
                self.silk([(side*x,y,z,r) for x,y,z,r in path],*args,**kwargs)
            sweep([(part,-2.77,1.87,.16),(part+.39,-3.15,2.30,.37),
                   (1.10+part*.5,-3.12,2.26-low*.61,.52),
                   (1.55+part*.33,-3.04,1.74-low,.487),
                   (1.97,-2.58,1.01-low*.72,.38),
                   (2.38,-1.97,.44-low*.48,.25),(2.68,-1.15,.24,.16),
                   (2.65,-.49,.51,.005)],1.04,.52,.23*side,3,58,(0,0,1))
            sweep([(part,-2.68,2.03,.09),(part+.34,-2.91,2.55,.26),
                   (1.06+part*.57,-2.81,2.76-low*.45,.355),
                   (1.85,-2.47,2.19-low*.65,.333),
                   (2.34,-1.84,1.38-low*.49,.35),(2.73,-.96,.72,.24),
                   (2.81,-.14,.48,.035),(2.56,.34,.48,.004)],
                   .92,.6,.36*side,2,36,(0,0,1))
            # Discrete slivers of fringe break up the broad front arcs.
            for i in range(4):
                k = i/3
                sweep([(part+.02,-3.01,1.97,.047),(.50+part*.7,-3.33,2.03+.31*k,.13-.058*k),
                       (.80+part*.57+.30*k,-3.39,1.88-low*.85+.46*k,.082),
                       (1.36+part*.44+.18*k,-3.24,1.37-low*.77+.45*k,.053-.013*k),
                       (1.70+part*.39+.41*k,-2.93,1.03-low*.93+.18*k,.027),
                       (1.70+part*.33+.64*k,-2.54,.36-low*.17+.11*k,.003)],
                      .86+.19*k,.54,.19*i,sides=9,axis=(0,0,1))
            # A temple lock passes between cheek and earring. Stagger its
            # length and bend to give the two profiles different contours.
            curl = .34 if high else -.16
            end = (-3.67 if wide else -2.33) if high else (-3.24 if wide else -4.16)
            sweep([(1.63,-2.56,1.19,.12),(1.91,-2.51,.63,.216),
                   (2.09,-2.22,-.15,.196),(1.98,-2.04,-.86,.15),
                   (1.72+curl*.22,-1.95,-1.62,.108),
                   (1.72+curl,-1.82,end*.84,.051),
                   (2.05+curl,-1.94,end,.004)],1.03,.48,-.6*side,4,34)
            sweep([(1.74,-2.46,1.01,.05),(2.14,-2.34,.21,.096),
                   (2.24,-2.07,-.48,.067),(2.01,-1.99,-1.14,.047),
                   (1.52,-2.13,-1.85,.017),(1.61,-2.21,-2.52,.002)],
                  .78,.54,.51,1,10)
            sweep([(2.47,-1.27,.66,.074),(2.78,-.65,.18,.091),
                   (2.69,.31,-.61,.078),(2.46,.49,-1.48,.041),
                   (2.75,.33,-2.14,.017),(2.58,.09,-2.62,.004)],.83,.58,.42,1,11)

    def cascade(self):
        # Wide interleaved sheets start behind the ears, fan over the back,
        # and trail in a gentle S. Keep shoulder-height lengths behind silk.
        for i in range(9):
            f = (i-4)/4
            wave = np.sin(4.3*i)
            side = f*f
            self.silk([(1.61*f,1.59,2.61,.46),(2.42*f,2.73-side*1.38,1.12,.76),
                       (2.84*f,3.38-side*1.56,-.85,.79),
                       (3.09*f+.28*wave,4.01-side*.50,-3.44,.73),
                       (3.67*f+.62+.33*wave,4.58+.34*wave,-5.97,.89),
                       (3.86*f+.78+.54*wave,5.66+.67*wave,-8.35,.82),
                       (3.37*f+.13*wave,6.57+.78*wave,-11.38+.84*side,.68),
                       (3.06*f-.24+.51*wave,7.25+wave,-14.27+2.9*side,.53),
                       (3.36*f+.46*wave,8.55+.79*wave,-16.26+3.35*side+wave,.31),
                       (4.16*f+1.61+.77*wave,9.23+wave,-18.54+4.71*side+1.29*wave,.005)],
                      .86+.14*np.sin(5.3*i),.41,.84*wave,3,29)
        for s in (-1,1):
            # Two loose outer locks are visible from the front and frame
            # the neck without passing through the dangling earrings.
            for i in range(2):
                shift = i*.58
                self.silk([(2.02*s,.91,2.09,.27),(2.46*s,.76,1.14,.47),
                           ((2.66+shift*.33)*s,.67+shift,.12,.42),
                           ((2.8+shift*.42)*s,.66+shift,-1.13,.38),
                           ((2.71+shift+.11*s)*s,1.46+shift,-2.43,.38),
                           ((2.97+shift+.23*s)*s,3.13+shift,-3.62,.43),
                           ((3.47+shift)*s,4.29+shift,-5.12,.40),
                           ((3.29+shift)*s,5.32,-7.46+.32*s,.31),
                           ((2.62+shift)*s,6.13,-9.44+i,.145),
                           ((3.41+shift)*s,6.82,-12.21+1.79*i+.61*s,.003)],
                          .96-.17*i,.51,s*(.72+.28*i),4,28)

    def ponytail(self):
        # Root inside the knot. Stagger the crest and twist the terminal
        # fan away from the spine so the high tail reads from the front.
        for i in range(8):
            f = (i-3.5)/3.5
            arc = np.sin(3.9*i)
            self.silk([(.71*f,1.27,4.62,.24),
                       (1.02*f-.21,2.38,4.76+.18*arc,.41),
                       (1.27*f-.89,3.65,4.59+.27*arc,.52),
                       (1.57*f-1.94,4.68,4.26+.35*arc,.64),
                       (1.76*f-2.88,5.18+arc*.55,2.14+.33*arc,.64),
                       (1.47*f-3.47,5.46+.7*arc,-.32+.66*arc,.59),
                       (1.75*f-4.03,5.99+.67*arc,-3.26+arc,.69),
                       (2.08*f-4.19,6.31+.73*arc,-5.91+arc,.66),
                       (2.21*f-3.39,7.12+arc,-8.65+.62*arc,.52),
                       (1.87*f-2.82+.52*arc,7.94+arc,-11.83+.83*f+.92*arc,.41),
                       (2.14*f-3.14+.89*arc,9.14+.67*arc,-13.59+1.61*f+arc,.27),
                       (2.27*f-4.79+1.14*arc,10.87+.57*arc,-15.63+2.47*f+1.61*arc,.004)],
                      .94+.22*np.sin(i*5.1),.48,.94*arc,4,31)
        for i in range(3):
            self.silk([(-.83,1.15,4.58,.14),(-1.51,2.91,5.39+.22*i,.23),
                       (-2.95,4.07,4.93+.17*i,.21),(-4.08-.24*i,4.45,3.24,.19),
                       (-4.86-.28*i,4.31,1.13,.215),(-5.64-.31*i,4.81,-1.24,.19),
                       (-5.99-.25*i,5.62,-3.04,.13),(-5.71,5.82+i*.41,-4.93,.071),
                       (-4.81+.27*i,6.12,-6.57-.72*i,.003)],1.08,.32,1.51-i*.64,3,18)


def _weights(hair, xyz, rig, fixed, eye):
    # Downstream silk controls share the ribbon pivots. Bind by rest height
    # so the fine flyaways follow the larger locks at every bend.
    bones = rig.data.bones
    crown = bones["Head"].tail_local.z
    waist = bones["Pelvis"].head_local.z
    neck = bones["Head"].head_local.z
    base = crown-.24*(crown-neck)
    span = max(.1,(crown-waist)*.87)
    def smooth(z):
        v = np.clip(z,0.,1.)
        return np.rint(v*v*(3-2*v)*64).astype(int)
    height = xyz[fixed:,2]
    flow = smooth((eye+.01-height)/(.23*span))
    tips = smooth((base-.34*span-height)/(.26*span))
    tip = np.minimum(tips,flow)
    for name, levels in (("Head",64-flow),("Hair",flow-tip),("HairTip",tip)):
        group = hair.vertex_groups.new(name=name)
        if name=="Head":
            group.add(list(range(fixed)),1.,"REPLACE")
        for level in np.unique(levels[levels>0]):
            ids = np.flatnonzero(levels==level)+fixed
            group.add(ids.tolist(),float(level)/64,"REPLACE")


def build(rig, fit, color, style, drape=None, animate=False, groom=None):
    """Fit a closed coiffure, optionally skinning the lengths to a silk rig."""
    if style not in ("bun","loose","short"):
        raise ValueError("Hair style must be bun, loose or short")
    if drape not in (None,"cascade","ponytail") or (drape and style!="bun"):
        raise ValueError("Use cascade or ponytail with bun hair")
    if groom is not None:
        from human_groom import build as brush
        return brush(rig, fit, color, style, drape, animate, groom)
    cx, eye, r = fit[:3]
    locks = _Locks()
    locks.scalp()
    if drape:
        locks.part(drape=="ponytail")
    else:
        for side in (-1,1):
            locks.fringe(side, style == "short", np.mean(color) < .15)
    if style == "bun":
        locks.knot()
    elif style == "loose":
        locks.fall()
    fixed = len(locks.points)
    if drape=="cascade":
        locks.cascade()
    elif drape=="ponytail":
        locks.ponytail()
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
    shader.inputs["Roughness"].default_value = .42 if drape else .56
    tint = mat.node_tree.nodes.new("ShaderNodeVertexColor")
    tint.layer_name = "Fibers"
    tint.location = (-460,240)
    mat.node_tree.links.new(tint.outputs["Color"],shader.inputs["Base Color"])
    mesh.materials.append(mat)
    hair = bpy.data.objects.new("Hair",mesh)
    bpy.context.scene.collection.objects.link(hair)
    if drape and animate:
        _weights(hair,xyz,rig,fixed,eye)
    else:
        hair.vertex_groups.new(name="Head").add(list(range(len(xyz))), 1, "REPLACE")
    hair.modifiers.new("Skin","ARMATURE").object = rig
    return hair
