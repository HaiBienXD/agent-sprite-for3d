"""Biped motion sources. Local joint angles in degrees, distances in meters."""
from math import acos, atan2, cos, degrees, hypot, pi, sin


def _idle():
    return {
        "name": "Idle", "frames": 48, "loop": True,
        "bones": {
            "Chest": {"rotation": [[0, 3, 0, 0], [21, -1, 0, 0], [48, 3, 0, 0]]},
            "Head": {"rotation": [[0, -2, 0, 0], [14, 2, 6, -3], [27, 0, 6, -2],
                                  [40, -3, 0, 0], [48, -2, 0, 0]]},
            **{"UpperArm." + side: {"rotation": [[0, -2, 0, -3*s], [22, 4, 0, -6*s], [48, -2, 0, -3*s]]}
               for side, s in (("L", 1), ("R", -1))},
            **{"Forearm." + side: {"rotation": [[0, -8, 0, 0], [26, -12, 0, 0], [48, -8, 0, 0]]}
               for side in ("L", "R")},
        },
    }


def _wave():
    # Lead with the elbow, trail the wrist and let the weight settle after the greeting.
    return {
        "name": "Wave", "frames": 48, "loop": False,
        "bones": {
            "Chest": {"rotation": [[0, 3, 0, 0], [5, 8, 4, -3], [14, -3, -5, 6],
                                   [33, -2, -5, 5], [42, 5, 2, -1], [48, 3, 0, 0]]},
            "Head": {"rotation": [[0, -2, 0, 0], [5, 1, 10, -4], [14, 3, 2, 6], [26, 0, 4, 3],
                                  [35, 4, 8, 2], [43, -3, -1, 1], [48, -2, 0, 0]]},
            "UpperArm.L": {"rotation": [[0, -2, 0, -3], [5, 10, 0, -6], [13, -10, 0, -84],
                                        [32, -8, 0, -78], [43, 3, 0, -1], [48, -2, 0, -3]]},
            "Forearm.L": {"rotation": [[0, -8, 0, 0], [6, -22, 0, -4], [12, -6, 0, -62],
                                       [17, 0, 0, -110], [22, 0, 0, -68], [27, 0, 0, -110],
                                       [32, -4, 0, -68], [37, -10, 0, -49], [44, -15, 0, -1],
                                       [48, -8, 0, 0]]},
            "Hand.L": {"rotation": [[0, 0, 0, 0], [13, 0, 0, 18], [18, 0, 0, -16], [23, 0, 0, 16],
                                    [28, 0, 0, -16], [33, 0, 0, 16], [40, 0, 0, -12], [48, 0, 0, 0]]},
            "UpperArm.R": {"rotation": [[0, -2, 0, 3], [15, 8, 0, 13], [40, -8, 0, 4], [48, -2, 0, 3]]},
            "Forearm.R": {"rotation": [[0, -8, 0, 0], [14, -22, 0, 0], [48, -8, 0, 0]]},
        },
    }


def _walk(leg, foot_pitch):
    # Solve both leg lengths per frame. The planted sole moves back at a constant
    # speed, so an engine translating the root forward at that speed cancels it.
    scale = leg / .66
    step = .39 * scale
    bones = {}
    for frame in range(25):
        def key(bone, x, y=0, z=0, channel="rotation"):
            values = bones.setdefault(bone, {}).setdefault(channel, [])
            values.append([frame, round(x, 6), round(y, 6), round(z, 6)])

        t = frame / 24
        phase = 2 * pi * t
        bob = (-.055 - .022 * cos(2 * phase)) * scale
        key("Pelvis", 0, bob, 0, "location")
        key("Chest", 6 + 2*sin(2*phase), -7*cos(phase), -4*sin(phase))
        key("Head", -5 + 2*cos(2*phase), 5*cos(phase), 3*sin(phase))
        for side, sign in ((".L", 1), (".R", -1)):
            u = (2 * t + (sign < 0)) % 2
            if u < 1:
                dy, lift, pitch = step * (u - .5), 0, 0
            else:
                u -= 1
                arc = sin(pi * u)**2
                dy = step * (.5 * cos(pi*u) + u * (1-u) * (1-2*u))
                lift, pitch = .137 * scale * arc, foot_pitch * arc * cos(pi*u)
            down = leg + bob - lift
            bend = degrees(acos(hypot(dy, down) / leg))
            thigh = degrees(atan2(dy, down)) - bend
            key("Thigh" + side, thigh)
            key("Shin" + side, 2 * bend)
            key("Foot" + side, pitch - thigh - 2 * bend)
            key("UpperArm" + side, 4 + sign * 27*cos(phase - .12), 0, -6*sign)
            key("Forearm" + side, -21 + sign * 12*cos(phase - .40))
    return {"name": "Walk", "frames": 24, "loop": True, "bones": bones,
            "speed_mps": round(2 * step, 6)}


def biped_spec(leg, foot_pitch=14):
    """Build a one-second walk cycle from the hip-to-ankle distance."""
    return {"fps": 24, "clips": [_idle(), _walk(float(leg), foot_pitch), _wave()]}


def demo_spec():
    return biped_spec(.66)
