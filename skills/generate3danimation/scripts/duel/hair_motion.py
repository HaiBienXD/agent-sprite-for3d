"""Bake secondary motion on long hair directly into the fighter action."""
from math import atan2, ceil, exp, tanh

from mathutils import Vector


def _limit(value, low, high):
    return min(high, max(low, value))


class _Spring:
    """Damped angular response in the head's moving frame."""

    def __init__(self, frequency, damping):
        self.frequency = frequency
        self.damping = damping
        self.angle = None
        self.rate = Vector()

    def advance(self, target, dt):
        if self.angle is None:
            self.angle = target.copy()
        # Split the frame for stability at low playback rates.
        steps = max(1, ceil(dt*self.frequency/.17))
        h = dt/steps
        for _ in range(steps):
            self.rate += h*self.frequency**2*(target-self.angle)
            self.rate *= exp(-2*self.damping*self.frequency*h)
            self.angle += h*self.rate
        return self.angle.copy()


def _key(bone, angles, frame):
    # The downward hair bones use zero roll. Their local +X bends the
    # length behind the shoulders, +Z swings it toward character right.
    bone.rotation_mode = "XYZ"
    bone.rotation_euler = tuple(angles)
    bone.keyframe_insert("rotation_euler", frame=frame)


class FollowThrough:
    """One solver per fighter, sampled in chronological order during baking.

    Velocities are filtered in world space before conversion to head space.
    The camera never enters the solve, including at a cut or close-up.
    """

    def __init__(self, rig, fps):
        self.rig = rig
        self.dt = 1/fps
        self.last = None
        self.velocity = Vector()
        self.axis = None
        self.tail = rig["groom_motion"] == "ponytail"
        # A tied ponytail moves freely. A broad cascade settles against
        # the shoulders, with the two outer sections responding later.
        self.chains = []
        for suffix, side in (("", 0), (".L", 1), (".R", -1)):
            if "Hair"+suffix not in rig.pose.bones:
                continue
            speed = (17.5 if self.tail else 14.8)*(1-.12*abs(side)+.065*side)
            root = _Spring(speed, .65 if self.tail else .78)
            tip = _Spring(speed*.73, .56 if self.tail else .69)
            self.chains.append((suffix, side, root, tip))

    def step(self, frame):
        bones = self.rig.pose.bones
        head = bones["Head"]
        basis = self.rig.matrix_world @ head.matrix @ head.bone.matrix_local.inverted()
        anchor = basis @ bones["Hair"].bone.head_local
        inverse = basis.to_quaternion().inverted()
        axis = basis.to_3x3().col[1].normalized()
        dt = self.dt
        if self.last is None:
            self.last, self.axis = anchor, axis
        # Signed change of heading avoids angle wrapping on the half-turn.
        yaw = atan2(self.axis.cross(axis).z, self.axis.dot(axis))/dt
        change = ((anchor-self.last)/dt-self.velocity)*(1-exp(-dt/.078))
        self.velocity += change
        self.last, self.axis = anchor, axis
        velocity = inverse @ self.velocity
        accel = inverse @ (change/dt)
        down = inverse @ (self.rig.matrix_world @ bones["Pelvis"].head -
                          self.rig.matrix_world @ head.head)
        lean = max(0., atan2(down.y, -down.z))
        # The upper lengths must clear the back when the fighter lunges.
        clearance = _limit(.83*lean-.055, 0., .68)
        drag = .20*tanh(-velocity.y/3) + .14*tanh(-velocity.z/3.5)
        inertia = .22*tanh(-accel.y/20) + .095*tanh(-accel.z/22)
        turn = tanh(yaw/4)
        sweep = .19*tanh(velocity.x/2.5) + .14*tanh(accel.x/16) - .19*turn
        free = 1.12 if self.tail else .83
        lift = .12 + .81*lean + free*(drag+inertia) + .10*abs(turn)
        spread = .034 + .08*tanh(self.velocity.length/4)
        for suffix, side, root, tip in self.chains:
            target = Vector((_limit(lift + side*.065*turn, clearance, 1.02),
                             .095*turn, free*sweep - side*spread))
            bend = root.advance(target, dt)
            bend.x = _limit(bend.x, clearance, 1.08)
            _key(bones["Hair"+suffix], bend, frame)
            # The second spring follows the first with gravity-biased
            # pitch. Key only its relative bend so that the two rotations
            # do not add a second full deflection at the tip.
            aim = Vector((.58*bend.x + .6*drag + .27*inertia,
                          .45*bend.y, 1.16*bend.z - side*.44*spread))
            end = tip.advance(aim, dt)
            end.x = _limit(end.x, -.13, .92)
            delta = end-bend
            delta.x = _limit(delta.x, -.61, .38)
            delta.z = _limit(delta.z, -.36, .36)
            _key(bones["HairTip"+suffix], delta, frame)
