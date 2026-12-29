"""Arm a fitted human with a sword and solve its solo move set.

Poses are written the way they read on stage: where the feet stand, where
each hand travels and which way the blade points. A two-link solve turns them
into joint keys, so soles stay planted and the hilt stays in the closed fist.
Distances are meters on a figure with .914 m legs and .52 m arms, and scale
with the rig. Sideways is positive toward the character's left, headings are
positive when turning left. Angles are in degrees.
"""
from bisect import bisect_right
from math import acos, atan2, cos, degrees, exp, pi, radians, sin, tau
from pathlib import Path
import sys

from mathutils import Matrix, Quaternion, Vector
import numpy as np


FPS = 30
_SEAL = {"Thumb": .83, "Index": .01, "Middle": .05, "Ring": .95, "Pinky": 1.}
_NEXT = {"UpperArm": "Forearm", "Forearm": "Hand"}
_EASY = {"Thumb": .18, "Index": .20, "Middle": .28, "Ring": .35, "Pinky": .40}
# The hips start each action. The blade and the free hand arrive last.
_LAG = {"hips": -.8, "pelvis": -1., "chest": -.3, "head": -.2, "hand.R": .3, "elbow.R": .3,
        "blade": .8, "hand.L": 1.1, "elbow.L": 1.1, "point": 1.6}


def equip(rig, body, bounds, grip, design):
    """Fit the blade to the closed fist and hang the moving hair and train."""
    model = Path(__file__).resolve().parents[2]/"generate3dmodel"/"scripts"
    if not (model/"cultivator.py").is_file():
        raise FileNotFoundError("Install generate3dmodel beside generate3danimation to add a sword.")
    if str(model) not in sys.path:
        sys.path.insert(0, str(model))
    from duel.fighters import _equipment
    import human_flow

    rig["human"] = True
    dye = design["gem"].lstrip("#")
    warm = int(dye[:2], 16) > int(dye[-2:], 16)
    _equipment(rig, body, bounds, warm, bool(design["attire"] or design["drape"]), grip)
    human_flow.fit(rig)
    rig["flow"] = True


def _track(keys, t):
    """Monotone cubic through [frame, *values]. It never overshoots a key."""
    frames = [k[0] for k in keys]
    if t <= frames[0]:
        return list(keys[0][1:])
    if t >= frames[-1]:
        return list(keys[-1][1:])
    i = bisect_right(frames, t)-1

    def slope(j, c):
        if not 0 < j < len(keys)-1:
            return 0.
        a, b = frames[j]-frames[j-1], frames[j+1]-frames[j]
        p, q = (keys[j][c]-keys[j-1][c])/a, (keys[j+1][c]-keys[j][c])/b
        return 0. if p*q <= 0 else 3*(a+b)/((2*b+a)/p+(b+2*a)/q)

    span = frames[i+1]-frames[i]
    u = (t-frames[i])/span
    return [(1+2*u)*(1-u)**2*keys[i][c] + u*(1-u)**2*span*slope(i, c)
            + u*u*(3-2*u)*keys[i+1][c] + u*u*(u-1)*span*slope(i+1, c)
            for c in range(1, len(keys[i]))]


def _turned(yaw, pitch=0., roll=0.):
    """Heading, then forward lean, then lean to the left."""
    return (Quaternion((0, 0, 1), radians(yaw)) @ Quaternion((1, 0, 0), radians(pitch))
            @ Quaternion((0, 1, 0), radians(roll)))


def _toward(side, elevation):
    a, b = radians(side), radians(elevation)
    return Vector((sin(a)*cos(b), -cos(a)*cos(b), sin(b)))


def _place(side, ahead, up=0.):
    return Vector((side, -ahead, up))


def _basis(axis, hinge):
    axis = axis.normalized()
    hinge = (hinge-axis*hinge.dot(axis)).normalized()
    return Matrix((hinge, axis, hinge.cross(axis))).transposed()


class Body:
    """Rest measurements and the pose solve, independent of scene evaluation."""

    def __init__(self, rig):
        bones = rig.data.bones
        self.rest = {b.name: b.matrix_local.to_quaternion() for b in bones}
        self.at = {b.name: b.head_local.copy() for b in bones}
        self.parent = {b.name: b.parent.name if b.parent else None for b in bones}
        self.leg = bones["Thigh.R"].length+bones["Shin.R"].length
        self.arm = bones["UpperArm.R"].length+bones["Forearm.R"].length
        self.stride, self.reach = self.leg/.914, self.arm/.52
        self.collar = (self.at["UpperArm.L"]+self.at["UpperArm.R"])/2
        self.ankle = self.at["Foot.R"].z
        self.curl = {b.name: Quaternion(b["curl"]) for b in bones if "curl" in b}

    def joint(self, name, parent, turns, spots):
        return spots[parent]+turns[parent] @ (self.at[name]-self.at[parent])

    def limb(self, names, end, pole, sign, turns, spots):
        """Aim two links at a target, bending toward the pole direction."""
        first, second, last = names
        a, b = (self.at[second]-self.at[first]), (self.at[last]-self.at[second])
        root = spots[first]
        line = end-root
        length = min(line.length, .9985*(a.length+b.length))
        line = line.normalized()
        pole = pole-line*pole.dot(line)
        pole = pole.normalized() if pole.length > 1e-5 else Vector((0, sign, 0))
        bend = acos(max(-1., min(1., (a.length**2+length**2-b.length**2)/(2*a.length*length))))
        middle = root+a.length*(cos(bend)*line+sin(bend)*pole)
        end = root+length*line
        hinge = sign*line.cross(pole)
        for name, rest, way in ((first, a, middle-root), (second, b, end-middle)):
            turns[name] = (_basis(way, hinge) @ _basis(rest, Vector((1, 0, 0))).transposed()).to_quaternion()
        spots[second], spots[last] = middle, end
        if sign < 0:
            return 0.
        # Leave the upper arm without roll, and return the roll that it lacks.
        carried = turns["Chest"]
        loose = (carried @ a).rotation_difference(middle-root) @ carried
        lacks = turns[first] @ loose.inverted()
        turns[first] = loose
        axis = (middle-root).normalized()
        return (2*atan2(Vector((lacks.x, lacks.y, lacks.z)).dot(axis), lacks.w)+pi) % tau-pi

    def sole(self, side, state):
        """Pivot a raised heel on the ball of the foot and a raised toe on the heel."""
        x, ahead, lift, yaw, pitch = state["foot"+side]
        turn = _turned(yaw)
        ball, heel = Vector((0, -.112, -self.ankle)), Vector((0, .066, -self.ankle))
        spot = _place(x*self.stride, ahead*self.stride, lift*self.stride)
        tilt = _turned(yaw, pitch)
        pivot = ball if pitch > 0 else heel
        ground = spot + (Vector() if pitch > 0 else turn @ (heel-ball))
        return ground-tilt @ pivot, tilt

    def hips(self, state):
        side, ahead, drop = state["hips"]
        turn = _turned(state["turn"][0]+state["pelvis"][0], *state["pelvis"][1:])
        spot = self.at["Pelvis"]+_place(side*self.stride, ahead*self.stride, -drop*self.stride)
        return spot, turn

    def slack(self, state):
        """How far the hips must sink for both ankles to stay in reach."""
        spot, turn = self.hips(state)
        need = 0.
        for side in (".L", ".R"):
            hip = spot+turn @ (self.at["Thigh"+side]-self.at["Pelvis"])
            gap = hip-self.sole(side, state)[0]
            level = Vector((gap.x, gap.y)).length
            room = max(0., (.985*self.leg)**2-level**2)**.5
            need = max(need, gap.z-room)
        return need

    def solve(self, state, sink=0., roll=None, swivel=0.):
        turns, spots = {}, {}
        heading = _turned(state["turn"][0])
        spot, turns["Pelvis"] = self.hips(state)
        spots["Pelvis"] = spot-Vector((0, 0, sink))
        for name in ("Chest", "Head"):
            yaw, pitch, lean = state[name.lower()]
            parent = self.parent[name]
            spots[name] = self.joint(name, parent, turns, spots)
            turns[name] = heading @ _turned(yaw, pitch, lean)
        for side in (".L", ".R"):
            thigh = "Thigh"+side
            spots[thigh] = self.joint(thigh, "Pelvis", turns, spots)
            ankle, tilt = self.sole(side, state)
            toes = _turned(state["foot"+side][3]) @ Vector((0, -1, 0))
            knee = (toes+.55*(turns["Pelvis"] @ Vector((.12 if side == ".L" else -.12, -1, 0)))).normalized()
            self.limb((thigh, "Shin"+side, "Foot"+side), ankle, knee, -1, turns, spots)
            turns["Foot"+side] = tilt
        chest = spots["Chest"]+turns["Chest"] @ (self.collar-self.at["Chest"])
        effort = {}
        for side in (".L", ".R"):
            upper = "UpperArm"+side
            spots[upper] = self.joint(upper, "Chest", turns, spots)
            wrist = chest+heading @ _place(*state["hand"+side])*self.reach
            effort["reach"+side] = (wrist-spots[upper]).length/self.arm
            pole = heading @ _place(*state["elbow"+side])
            if side == ".R" and swivel:
                pole = Quaternion((wrist-spots[upper]).normalized(), radians(swivel)) @ pole
            twist = self.limb((upper, "Forearm"+side, "Hand"+side), wrist, pole, 1, turns, spots)
            if side == ".R":
                effort["elbow"] = self._strain(turns["Chest"], spots)
            effort.update(self._grip(side, state, heading, turns, roll))
            # Share the whole roll of the arm. The sleeve hides little at the
            # elbow, while the shoulder plate and the bracer cover the rest.
            effort["twist"+side] = twist
            whole = twist+effort["roll"+side]
            for bone, turn in ((upper, .38*whole), ("Forearm"+side, effort["roll"+side]-.38*whole)):
                axis = turns[bone] @ (self.at[_NEXT[bone[:-2]]+side]-self.at[bone])
                turns[bone] = Quaternion(axis.normalized(), turn) @ turns[bone]
        basis = {}
        for name, turn in turns.items():
            above = turns.get(self.parent[name], Quaternion())
            basis[name] = self.rest[name].inverted() @ above.inverted() @ turn @ self.rest[name]
        shift = self.rest["Pelvis"].inverted() @ (spots["Pelvis"]-self.at["Pelvis"])
        return basis, shift, effort

    def _strain(self, chest, spots):
        """How awkward the sword elbow sits: through the ribs, too high or wrenched back."""
        shoulder = spots["UpperArm.R"]
        scale = (self.at["Forearm.R"]-self.at["UpperArm.R"]).length
        elbow = chest.inverted() @ (spots["Forearm.R"]-shoulder)/scale
        hand = chest.inverted() @ (spots["Hand.R"]-shoulder)/scale
        inward = max(0., elbow.x+.12)*max(0., min(1., (elbow.y+.80)/.35))
        high = max(0., elbow.z-max(.10, .55*hand.z))
        back = max(0., elbow.y-.62)
        return 30*inward**2 + 9*high**2 + 14*back**2

    def _grip(self, side, state, heading, turns, roll):
        """Turn the wrist to its aim, sharing the roll with the forearm."""
        fore, hand = "Forearm"+side, "Hand"+side
        axis = (turns[fore] @ (self.at[hand]-self.at[fore])).normalized()
        if side == ".R":
            # The fist closes around a shaft across the palm.
            held, aim, limit = Vector((0, -1, 0)), heading @ _toward(*state["blade"]), 68
        else:
            held, aim, limit = (self.at[hand]-self.at[fore]).normalized(), heading @ _toward(*state["point"][:2]), 58
        across = turns[fore] @ held
        if side == ".R":
            flat = aim-axis*aim.dot(axis)
            angle = atan2(axis.dot(across.cross(flat)), across.dot(flat))
            clear = flat.length
            if roll is not None:
                angle = roll
        else:
            angle, clear = radians(state["point"][2]), 1.
        twist = Quaternion(axis, angle)
        swing = (twist @ across).rotation_difference(aim)
        turn = degrees(swing.angle)
        if turn > limit:
            swing = Quaternion(swing.axis, radians(limit))
        turns[hand] = swing @ twist @ turns[fore]
        return {"roll"+side: angle, "clear"+side: clear, "wrist"+side: turn}


def _smooth(values, weights, width, loop):
    n = len(values)
    out = []
    span = int(3*width)
    for i in range(n):
        total = amount = 0.
        for k in range(-span, span+1):
            j = (i+k) % (n-1) if loop else min(n-1, max(0, i+k))
            w = weights[j]*exp(-.5*(k/width)**2)
            total += w*values[j]
            amount += w
        out.append(total/amount if amount else values[i])
    return out


def _ease_arm(body, states, sink, loop, ends=None):
    """Choose the sword elbow and the forearm roll for the whole clip at once.

    A blade may point anywhere, but a forearm only rolls so far. The elbow can
    circle, the forearm can roll and the wrist can bend, so take the cheapest
    continuous path that still points the blade.
    """
    elbow = np.arange(-180, 180, 15)
    rolls = np.arange(-120, 121, 15)
    table = []
    for state, low in zip(states, sink):
        row = []
        for angle in elbow:
            effort = body.solve(state, low, None, float(angle))[2]
            bend = np.degrees(np.arccos(np.clip(
                effort["clear.R"]*np.cos(np.radians(rolls)-effort["roll.R"]), -1, 1)))
            whole = np.abs(rolls+degrees(effort["twist.R"]))
            row.append(effort["elbow"] + 1.1*(angle/75)**2 + (np.maximum(0, np.abs(rolls)-45)/35)**2
                       + (np.maximum(0, whole-80)/40)**2
                       + (np.maximum(0, bend-38)/15)**2 + (np.maximum(0, bend-60)/4)**2)
        table.append(np.concatenate(row))
    turn, roll = (g.ravel() for g in np.meshgrid(np.arange(len(elbow)), rolls, indexing="ij"))
    around = np.abs(turn[:, None]-turn[None])
    around = np.minimum(around, len(elbow)-around)
    change = .7*around**2 + ((roll[:, None]-roll[None])/26)**2
    if ends is not None:
        # A one-shot leaves the guard and returns to it with the same arm.
        for row in (table[0], table[-1]):
            row[np.arange(len(row)) != ends] = 1e9
    # Go around a loop three times and keep the settled middle lap.
    n = len(table)-1
    order = [i % n for i in range(3*n)] if loop else list(range(n+1))
    best, back = table[order[0]], []
    for now in order[1:]:
        total = best[:, None]+change
        links = total.argmin(0)
        best = table[now]+total[links, np.arange(len(links))]
        back.append(links)
    path = [int(best.argmin())]
    for links in reversed(back):
        path.append(int(links[path[-1]]))
    path.reverse()
    if loop:
        path = path[n:2*n]+[path[n]]
    swivel = [float(elbow[turn[path[0]]])]
    half = len(elbow)//2
    for a, b in zip(path, path[1:]):
        swivel.append(swivel[-1]+((turn[b]-turn[a]+half) % len(elbow)-half)*15.)
    even = [1.]*len(path)
    return (_smooth(swivel, even, 1.8, loop),
            _smooth([radians(float(roll[k])) for k in path], even, 1.5, loop), path[0])


def _bake(body, name, frames, loop, sample, *, speed=None, root=None, seal=None, ends=None):
    """Solve every frame. Local XYZ angles go to the ordinary motion spec."""
    states = [sample(f) for f in range(frames+1)]
    need = [body.slack(s) for s in states]
    # Sink ahead of a long step instead of snapping when the knee locks.
    wide = [max(need[(i+k) % frames if loop else min(frames, max(0, i+k))] for k in range(-2, 3))
            for i in range(frames+1)]
    sink = _smooth(wide, [1.]*len(wide), 1.2, loop)
    swivel, rolls, hold = _ease_arm(body, states, sink, loop, ends)
    bones = {}
    past = {}
    travel = root or (lambda f: (0., 0.))
    for f, (state, low, roll, elbow) in enumerate(zip(states, sink, rolls, swivel)):
        basis, shift, _ = body.solve(state, low, roll, elbow)
        side, ahead = travel(f)
        move = _place(side*body.stride, ahead*body.stride)
        if root:
            local = body.rest["Root"].inverted() @ move
            bones.setdefault("Root", {}).setdefault("location", []).append([f, *(round(v, 6) for v in local)])
        shift = shift-body.rest["Pelvis"].inverted() @ move
        bones.setdefault("Pelvis", {}).setdefault("location", []).append([f, *(round(v, 6) for v in shift)])
        for bone, turn in basis.items():
            angles = turn.to_euler("XYZ", past[bone]) if bone in past else turn.to_euler("XYZ")
            past[bone] = angles
            bones.setdefault(bone, {}).setdefault("rotation", []).append(
                [f, *(round(degrees(v), 5) for v in angles)])
    for bone, closed in body.curl.items():
        digit, side = bone.split(".")[0], bone[-2:]
        rows = []
        for f in (range(frames+1) if side == ".L" else (0, frames)):
            amount = 1.
            if side == ".L":
                weight = seal(f) if seal else 0.
                amount = _EASY[digit]*(1-weight)+_SEAL[digit]*weight
            angles = Quaternion().slerp(closed, amount).to_euler("XYZ")
            rows.append([f, *(round(degrees(v), 5) for v in angles)])
        if all(row[1:] == rows[0][1:] for row in rows):
            rows = [rows[0], [frames, *rows[0][1:]]]
        bones[bone] = {"rotation": rows}
    clip = {"name": name, "frames": frames, "loop": loop, "bones": bones}
    if speed is not None:
        clip["speed_mps"] = round(speed, 6)
    return clip, hold


GUARD = {
    # Right side leads, weight over the bent rear leg, sword fingers behind.
    "turn": (0,), "hips": (.035, -.02, .125), "pelvis": (30, 3, 0), "chest": (36, 5, -2), "head": (3, 3, 0),
    "foot.R": (-.10, .42, 0, -4, 0), "foot.L": (.15, -.30, 0, 58, 0),
    "hand.R": (-.17, .42, -.30), "elbow.R": (-.45, -.85, -.10), "blade": (7, 21),
    "hand.L": (.37, -.15, .10), "elbow.L": (.65, -.55, -.45), "point": (-20, 48, -20),
}


def _guard(f, frames=72):
    """Breathe through the knees while the point of the sword keeps searching."""
    def swell(delay, power=1):
        return sin(pi*(f/frames-delay))**2-sin(pi*delay)**2

    s = {k: list(v) for k, v in GUARD.items()}
    s["hips"][2] += .022*swell(0)
    s["hips"][1] += .014*swell(.10)
    s["pelvis"][0] += 1.5*swell(.05)
    s["chest"][1] -= 2.6*swell(.08)
    s["chest"][0] += 2.2*swell(.12)
    s["head"][1] += 1.2*swell(.16)
    for i, amount in enumerate((.006, -.012, -.020)):
        s["hand.R"][i] += amount*swell(.14)
    for i, amount in enumerate((.012, -.008, .024)):
        s["hand.L"][i] += amount*swell(.20)
    s["blade"][0] += 2.2*sin(tau*f/frames)
    s["blade"][1] += 3.4*swell(.22)
    s["point"][1] += 5*swell(.26)
    return s


def _run(f, frames=20, speed=4.3):
    """A low, forward run. The sword trails so that its point clears the legs."""
    period = frames/FPS
    phase = f/frames
    duty = .30
    s = {"turn": [0.]}
    wave = cos(tau*phase)       # +1 as the right foot lands ahead.
    for side, start in ((".R", 0.), (".L", .5)):
        u = (phase+.05-start) % 1
        front = .47
        back = front-speed*period*duty
        if u < duty:
            q = u/duty
            ahead = front+(back-front)*q
            lift, pitch = 0., (-7*(1-q/.3) if q < .3 else 52*max(0., (q-.45)/.55)**1.5)
        else:
            q = (u-duty)/(1-duty)
            ahead, lift, pitch = _track([
                (0, back, 0, 52), (.17, back-.09, .20, 78), (.40, -.16, .38, 70), (.62, .27, .30, 24),
                (.82, .56, .13, -8), (.93, .55, .04, -10), (1, front, 0, -7)], q)
            lift = max(0., lift)
        x = .052 if side == ".L" else -.052
        s["foot"+side] = [x, ahead, lift, 5 if side == ".L" else -5, pitch]
    bob = cos(2*tau*(phase+.05-duty/2))
    s["hips"] = [-.012*sin(tau*(phase+.05)), .02, .075+.036*bob]
    s["pelvis"] = [9*wave, 11, 2.6*sin(tau*phase)]
    s["chest"] = [-8*cos(tau*(phase-.03)), 21+1.6*bob, -2*sin(tau*phase)]
    s["head"] = [1.5*wave, 6-1.2*bob, 0]
    sway = cos(tau*(phase-.05))
    s["hand.R"] = [-.33-.012*sway, -.23-.05*sway, -.33+.014*cos(2*tau*(phase-.12))]
    s["elbow.R"] = [-1, -.12, .15]
    s["blade"] = [-157+4*sway, -13+3.5*cos(2*tau*(phase-.17))]
    s["hand.L"] = [.17-.07*sway, .13+.20*sway, -.24+.09*sway]
    s["elbow.L"] = [.55, -.75, -.45]
    s["point"] = [-22-10*sway, 28+12*sway, -25]
    return s


def _walk(f, frames=32, speed=1.28):
    """A measured walk on a narrow line, the blade lowered beside the leg."""
    period = frames/FPS
    phase = f/frames
    duty = .61
    s = {"turn": [0.]}
    wave = cos(tau*phase)
    for side, start in ((".R", 0.), (".L", .5)):
        u = (phase-start) % 1
        front = .445
        back = front-speed*period*duty
        if u < duty:
            q = u/duty
            ahead, lift = front+(back-front)*q, 0.
            pitch = -15*max(0., 1-q/.16)**1.5+31*max(0., (q-.62)/.38)**1.8
        else:
            q = (u-duty)/(1-duty)
            ahead, lift, pitch = _track([
                (0, back, 0, 31), (.22, back+.09, .075, 47), (.50, .07, .105, 24), (.76, .38, .055, -6),
                (.93, front+.012, .012, -15), (1, front, 0, -15)], q)
        x = .045 if side == ".L" else -.045
        s["foot"+side] = [x, ahead, lift, 7 if side == ".L" else -7, pitch]
    bob = cos(2*tau*(phase-.03))
    s["hips"] = [-.020*sin(tau*(phase-.02)), 0., .030+.013*bob]
    s["pelvis"] = [6.5*wave, 1.5, 3.2*sin(tau*phase)]
    s["chest"] = [-5.5*cos(tau*(phase-.03)), 2.5+.8*bob, -2.4*sin(tau*(phase-.02))]
    s["head"] = [.8*wave, 1.5, .6*sin(tau*phase)]
    sway = cos(tau*(phase-.06))
    s["hand.R"] = [-.33, .035-.08*sway, -.43+.01*sway]
    s["elbow.R"] = [-.22, -1, 0]
    s["blade"] = [-18-5*sway, -33+4*cos(tau*(phase-.12))]
    s["hand.L"] = [.275-.03*sway, .045+.155*sway, -.445+.03*sway]
    s["elbow.L"] = [.45, -.85, 0]
    s["point"] = [10-14*sway, -58+16*sway, -12]
    return s


IDLE = {
    # Weight on the left leg, the right knee loose, the point resting low.
    "turn": (0,), "hips": (.034, -.005, .012), "pelvis": (9, 1, 4), "chest": (4, 0, -3.5), "head": (-6, 2, 1.5),
    "foot.R": (-.135, .165, 0, -20, 0), "foot.L": (.092, .085, 0, 11, 0),
    "hand.R": (-.335, .045, -.435), "elbow.R": (-.22, -1, 0), "blade": (-17, -36),
    "hand.L": (.245, .095, -.455), "elbow.L": (.6, -.75, 0), "point": (-8, -66, -18),
}


def _idle(f, frames=120):
    """Settle from the left leg to the right and back over two slow breaths."""
    s = {k: list(v) for k, v in IDLE.items()}
    shift = sin(pi*f/frames)**2
    late = sin(pi*(f/frames-.05))**2-sin(pi*.05)**2
    breath = sin(tau*f/frames)**2
    after = sin(tau*(f/frames-.04))**2-sin(tau*.04)**2
    s["hips"][0] -= .052*shift
    s["hips"][2] += .008*sin(tau*f/frames)**2-.003*breath
    s["pelvis"][2] -= 6.4*shift
    s["pelvis"][0] -= 5*late
    s["chest"][2] += 5.2*late
    s["chest"][0] += 4*late
    s["chest"][1] -= 2.3*breath
    look = _track([(0, 0, 0, 0), (22, 1, 0, 0), (38, 14, -1, -2), (66, 15, 0, -2),
                   (82, 3, 2.5, 1), (104, 0, 0, 0), (120, 0, 0, 0)], f*120/frames)
    s["head"] = [a+b for a, b in zip(s["head"], look)]
    s["head"][1] += 1.2*after
    s["hand.R"][2] += .012*after
    s["hand.R"][0] -= .010*breath
    s["hand.L"][2] += .014*after
    s["hand.L"][0] += .012*breath
    s["blade"][1] += 3*after+2*late
    s["blade"][0] += 4*late
    s["point"][1] += 4*after
    return s


# Three linked cuts that keep turning. The first falls from the right
# shoulder, the second rises as the left foot passes, the third unwinds
# through a full turn into a long lunge.
COMBO = {
    "turn": [(0, 0), (31, 0), (40, 80), (47, 200), (54, 318), (59, 360), (100, 360)],
    "hips": [(0, .035, -.02, .125), (6, .055, -.08, .15), (11, -.02, .30, .20), (16, -.02, .36, .20),
             (21, -.02, .44, .17), (26, .02, .88, .15), (32, .04, 1.05, .09), (39, .03, 1.24, .06),
             (47, 0, 1.50, .06), (54, 0, 1.79, .13), (60, -.02, 2.16, .30), (68, -.02, 2.20, .31),
             (76, -.01, 2.15, .24), (88, .035, 1.96, .125), (100, .035, 1.96, .125)],
    "pelvis": [(0, 30, 3, 0), (6, 6, 1, 2), (11, 42, 8, -2), (17, 50, 9, -2), (22, 30, 6, 0), (27, -26, 3, 2),
               (34, -34, 2, 2), (43, -6, 4, 0), (52, -8, 6, 0), (60, 44, 10, -2), (69, 46, 9, -2),
               (78, 34, 5, 0), (88, 30, 3, 0), (100, 30, 3, 0)],
    "chest": [(0, 36, 5, -2), (6, -22, -4, 5), (11, 52, 19, -6), (16, 64, 20, -7), (21, 56, 15, -4),
              (26, -30, 1, 6), (33, -48, -5, 6), (42, -18, 3, 3), (51, -28, 7, 2), (59, 56, 22, -7),
              (64, 70, 23, -7), (71, 66, 20, -6), (79, 46, 9, -3), (88, 36, 5, -2), (100, 36, 5, -2)],
    "head": [(0, 3, 3, 0), (6, 2, 2, 0), (11, 4, 9, 0), (20, 6, 6, 0), (27, 0, 0, 0), (33, 8, 1, 0),
             (40, 46, 3, 0), (46, 62, 3, 0), (53, 26, 5, 0), (59, 4, 9, 0), (71, 6, 8, 0), (88, 3, 3, 0),
             (100, 3, 3, 0)],
    "hand.R": [(0, -.17, .42, -.30), (3, -.23, .36, -.06), (6, -.33, .10, .20), (8.5, -.28, .37, .20),
               (10.5, -.09, .55, .02), (12.5, .11, .49, -.19), (14.5, .23, .33, -.33), (18, .26, .20, -.36),
               (21.5, .21, .26, -.35), (24, -.01, .40, -.21), (26.5, -.21, .36, -.03), (30, -.47, .15, .17),
               (37, -.54, .02, .06), (46, -.57, .06, -.06), (53, -.55, .14, -.02), (56, -.44, .38, .01),
               (58.5, -.19, .57, -.07), (61, .15, .51, -.17), (64, .29, .34, -.22), (67, .32, .25, -.24),
               (73, .26, .28, -.26), (80, .01, .42, -.28), (88, -.17, .42, -.30), (100, -.17, .42, -.30)],
    # A preference only. The solve moves the elbow to suit the blade.
    "elbow.R": [(0, -.45, -.85, -.10), (6, -.45, .10, -.90), (12, -.90, 0, -.40), (20, -1, 0, 0),
                (29, -.40, -.30, -.85), (54, -.40, -.30, -.85), (60, -1, 0, 0), (73, -1, 0, 0),
                (88, -.45, -.85, -.10), (100, -.45, -.85, -.10)],
    # Past 90 degrees of elevation the point tips back over the shoulder.
    "blade": [(0, 7, 21), (3, 2, 70), (6, -12, 126), (8.5, -32, 98), (10.5, -16, 46), (12.5, 26, 0),
              (14.5, 76, -26), (18, 108, -32), (21.5, 102, -34), (24, 44, -20), (26.5, -30, 16), (29, -84, 36),
              (32, -110, 40), (40, -104, 15), (50, -102, 6), (55, -88, 8), (57.5, -52, 7), (59.5, -4, 2),
              (61.5, 46, -6), (64.5, 92, -11), (68, 108, -13), (73, 96, -5), (79, 52, 22), (88, 7, 21),
              (100, 7, 21)],
    # Held clear of the shoulder. Passing close to it makes the elbow snap over.
    "hand.L": [(0, .37, -.15, .10), (3, .40, .08, .10), (7.5, .42, .12, .04), (13, .36, .04, -.10),
               (17, .44, -.16, .02), (22, .30, .20, -.12), (27, .24, .38, -.04), (34, .32, .32, .04), (43, .46, .16, .02),
               (53, .34, .30, -.04), (60, .40, -.14, .12), (67, .38, -.24, .24), (77, .40, -.20, .18),
               (88, .37, -.15, .10), (100, .37, -.15, .10)],
    "elbow.L": [(0, .65, -.55, -.45), (8, .7, -.1, -.7), (17, .6, -.6, -.5), (30, .7, -.1, -.7),
                (53, .7, -.2, -.7), (62, .65, -.6, -.4), (88, .65, -.55, -.45), (100, .65, -.55, -.45)],
    "point": [(0, -20, 48, -20), (6, -52, 42, -10), (11, 40, 10, -20), (17, 60, 20, -20), (22, 0, 20, -10),
              (27, 0, 22, -10), (34, 6, 26, -10), (43, 60, 16, -10), (52, 20, 18, -10), (60, 60, 40, -20),
              (67, 12, 62, -20), (88, -20, 48, -20), (100, -20, 48, -20)],
    # Lift-off, landing, then where the ball of the foot plants and its heading.
    "steps": {".R": [(0, 0, -.10, .42, -4, 0), (4, 11, -.12, .82, -6, .10), (34, 43, .02, 1.55, 160, .12),
                     (52, 60, -.12, 2.58, 354, .13), (78, 86, -.10, 2.40, 356, .04)],
              ".L": [(0, 0, .15, -.30, 58, 0), (17, 25, .11, 1.32, 22, .09), (42, 51, .12, 1.78, 330, .10),
                     (55, 61, .17, 1.58, 418, .03), (76, 83, .15, 1.68, 418, .04)]},
    "heel": {".R": [(0, 0), (28, 0), (34, 30), (35, 0), (100, 0)],
             ".L": [(0, 0), (6, 0), (12, 26), (17, 34), (18, 0), (35, 0), (41, 22), (42, 0), (62, 14), (70, 10),
                    (78, 0), (100, 0)]},
}


def _stepped(rows, heel, f):
    """Hold each plant. Travel between them on a low arc led by the toes."""
    x, ahead, yaw = rows[0][2:5]
    for off, land, *spot, height in rows[1:]:
        if f <= off:
            break
        if f < land:
            u = (f-off)/(land-off)
            v = u*u*(3-2*u)
            pitch = 30*max(0., 1-u/.55)*min(1., 6*u)-11*max(0., (u-.6)/.4)*min(1., 6*(1-u))
            return [*(a+(b-a)*v for a, b in zip((x, ahead), spot)), height*sin(pi*u)**1.2,
                    yaw+(spot[2]-yaw)*v, pitch]
        x, ahead, yaw = spot
    return [x, ahead, 0., yaw, max(0., _track(heel, f)[0])]


def _combo(f):
    s = {name: _track(COMBO[name], f-_LAG.get(name, 0.)) for name in COMBO if name not in ("steps", "heel")}
    for side in (".L", ".R"):
        s["foot"+side] = _stepped(COMBO["steps"][side], COMBO["heel"][side], f)
    return s


def moves(rig):
    """Return the armed character's clips as an ordinary motion spec."""
    body = Body(rig)
    end = 94
    path = [(0, 0, 0), (4, 0, 0), (28, 0, 1.0), (60, 0, 1.98), (end, 0, 1.98)]
    seal = lambda f: 1.
    guard, hold = _bake(body, "Guard", 72, True, _guard, seal=seal)
    clips = [
        _bake(body, "Idle", 120, True, _idle)[0],
        _bake(body, "Walk", 32, True, _walk, speed=1.28*body.stride)[0],
        guard,
        _bake(body, "Run", 20, True, _run, speed=4.3*body.stride)[0],
        _bake(body, "Combo", end, False, _combo, root=lambda f: _track(path, f), seal=seal, ends=hold)[0],
    ]
    from human_detail import blink
    # A turning head closes its eyes on the way round.
    for clip, starts in zip(clips, ((34, 96), (), (50,), (), (38,))):
        if starts:
            clip["bones"].update(blink(rig, clip["frames"], *starts))
    return {"fps": FPS, "clips": clips}
