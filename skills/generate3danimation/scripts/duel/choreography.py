"""Two swordsmen. Distances in meters, angles in degrees, 24 frames per second."""
from math import acos, atan2, degrees, radians, sin, cos, pi

import bpy
from mathutils import Euler, Matrix, Vector


def between(f, keys):
    if f <= keys[0][0]:
        return keys[0][1:]
    for a, b in zip(keys, keys[1:]):
        if f <= b[0]:
            t = (f-a[0]) / (b[0]-a[0])
            t = t*t*(3-2*t)
            return [x + (y-x)*t for x, y in zip(a[1:], b[1:])]
    return keys[-1][1:]


def contact(f, start, end):
    return between(f, [(start-4, 0), (start, 1), (end, 1), (end+4, 0)])[0]


# Distance from center, flight height, hip drop, lead foot reach, lean, twist,
# sword shoulder, elbow flexion, off-hand shoulder, blade pitch, lateral sweep.
DUEL = [
    (1, 1.87, 0, .085, .27, 7, 22, 26, 30, -48, -23, -25),
    (6, 1.90, 0, .245, .32, 33, 37, 62, 22, -67, -26, -110),
    (11, 1.63, .13, .18, .42, 22, 16, -59, 87, 12, 135, -33),
    (14, 1.32, .05, .18, .42, 21, 12, -115, 37, 45, 85, -9),
    (17, 1.12, 0, .20, .42, 19, 24, -91, 28, 56, 29, 10),
    (21, 1.15, 0, .23, .42, 23, 25, -85, 30, 51, 29, 15),
    (25, 1.39, .035, .16, .37, -8, -21, -58, 79, -23, 74, -63),
    (28, 1.31, .04, .225, .43, 18, -45, -26, 33, -75, -19, -85),
    (32, 1.04, 0, .26, .46, 27, 23, -74, 26, 48, 15, 5),
    (34, 1.06, 0, .28, .46, 31, 21, -67, 27, 44, 23, 27),
    (41, 1.83, .09, .17, .37, -7, -29, -30, 84, -63, 82, -60),
    (46, 1.97, 0, .32, .41, 36, 34, 56, 14, -53, -30, -167),
    (52, 2.29, .70, .075, .26, 5, 13, 31, 28, -14, 0, 0),
    (60, 2.01, 1.37, .075, .24, 13, -10, 42, 16, -59, 0, 0),
    (68, 1.94, 1.65, .225, .38, 31, 19, 66, 19, -84, 0, 0),
    (74, 1.8, 1.95, .15, .39, 22, 34, 55, 37, -48, -40, -157),
    (78, 1.61, 2.27, .16, .42, 12, 8, -90, 69, -10, 125, -39),
    (82, 1.04, 1.87, .23, .47, 35, 27, -96, 24, 72, 23, 0),
    (84, .95, 1.82, .25, .48, 41, 30, -99, 23, 68, 28, 14),
    (89, -.78, 1.66, .16, .38, 47, 62, -17, 21, 42, -28, 116),
    (96, -2.13, .43, .19, .40, 11, 18, 31, 12, -56, 10, 173),
    (101, -2.26, 0, .36, .48, 42, -12, 57, 19, -64, -28, 204),
    (108, -2.19, 0, .20, .37, 20, 19, 47, 22, -19, -31, 156),
]
# After passing one another, the two characters assume distinct roles.
CAST = [
    (110, -2.1, 0, .16, .32, 5, -33, -31, 61, -48, -34, -65),
    (118, -1.89, .22, .07, .20, -9, 5, -106, 34, -53, 75, -43),
    (128, -1.88, .47, .045, .14, -8, 0, -134, 19, -35, 66, -18),
    (135, -1.86, .54, .07, .19, -6, 5, -141, 15, -38, 75, -32),
    (141, -1.62, .29, .20, .39, 26, 37, -97, 13, 59, -7, 10),
    (149, -1.60, .19, .215, .42, 25, 34, -91, 12, 57, -7, 7),
    (158, -1.79, .07, .17, .43, 12, 14, -65, 52, -23, 14, -4),
    (167, -1.93, 0, .25, .44, 33, 28, 35, 19, -64, -28, -160),
    (180, -1.93, 0, .11, .28, 8, 14, 32, 21, -15, -27, -122),
]
WARD = [
    (110, -1.94, 0, .15, .32, 11, -22, 33, 45, -47, -10, -97),
    (118, -1.75, 0, .18, .37, 17, 37, -50, 57, 4, 68, -17),
    (129, -1.63, 0, .265, .43, 26, -17, -74, 42, -64, 86, 24),
    (137, -1.53, 0, .25, .44, 22, 7, -70, 37, -79, 87, 24),
    (145, -1.55, 0, .32, .45, 26, 8, -64, 38, -72, 88, 26),
    (152, -1.86, 0, .23, .43, -4, -9, -56, 55, -55, 82, 21),
    (158, -2.19, .08, .28, .46, 4, -27, -48, 69, -43, 58, -11),
    (165, -2.43, 0, .39, .48, 48, 18, -22, 22, 42, -35, -27),
    (180, -2.42, 0, .30, .45, 27, 21, -33, 46, 17, -23, -43),
]
HITS = [(17, 21, (0, 0, 1.54)), (32, 34, (0, 0, 1.02)), (82, 84, (0, 0, 3.18))]


def pose(rig, f, sign):
    bones = rig.pose.bones
    def turn(name, x, y=0, z=0):
        b = bones[name]
        b.rotation_mode = "XYZ"
        b.rotation_euler = Euler(tuple(map(radians, (x, y, z))))
        b.keyframe_insert("rotation_euler", frame=f)

    dist, alt, drop, reach, lean, twist, arm, elbow, free, pitch, sweep = between(
        f, DUEL + (CAST if sign > 0 else WARD))
    air = contact(f, 52, 97)
    ride = contact(f, 55, 69)
    wind = air * 24 + 12 * (1 + sin(f*.33))
    if 85 < f < 94:
        alt += sign * .39 * contact(f, 87, 89)
    if sign < 0 and f < 104:
        alt += air * .22 * sin(f*.26)
        if f < 16:
            arm -= 52 * contact(f, 3, 8)
            pitch += 53 * contact(f, 2, 8)
        if 22 < f < 32:
            pitch += 60 * contact(f, 25, 28)
    spin = between(f, [(94, 0), (110, 180)])[0]
    rig.location = (-sign*dist, -sign*(.41*contact(f, 85, 93) + .06), alt)
    rig.rotation_euler.z = radians(sign*(90+spin))
    rig.keyframe_insert("location", frame=f)
    rig.keyframe_insert("rotation_euler", frame=f)
    pelvis = bones["Pelvis"]
    pelvis.location.y = -drop
    pelvis.keyframe_insert("location", frame=f)
    turn("Chest", lean, twist, -5 * cos(f*.2))
    turn("Head", -.83*lean + 4 + 6*sin(f*.24), -.8*twist, 3)
    turn("UpperArm.R", arm, 0, 14 + 20*sin(f*.16)**2)
    turn("Forearm.R", -elbow)
    turn("Hand.R", -5)
    turn("UpperArm.L", free, 0, -28-28*ride)
    turn("Forearm.L", -21 - 17 * cos(f*.26))
    turn("Hand.L", -12, -28, -10)
    for side, direction in ((".R", 1), (".L", -1)):
        # Two-link solve for level feet. Raise the forward knee in free flight.
        flight = max(0, air-ride)
        lift = flight*(.30 if direction == 1 else .12)
        forward = direction*reach
        down = .84 - drop - lift
        angle = degrees(atan2(-forward, down))
        bend = degrees(acos(min(.9999, (down*down + forward*forward)**.5 / .84)))
        turn("Thigh"+side, angle-bend)
        turn("Shin"+side, 2*bend)
        turn("Foot"+side, -angle-bend + flight*27)
        turn("Robe"+side, 28 + wind*.78 + 9*direction, 0, direction*(12 + 6*sin(f*.21)))
        turn("RobeTip"+side, -18 + 13*sin(f*.23+direction))
    turn("Hair", 17+wind*.89, 0, 13*sin(f*.19))
    turn("HairTip", -16+16*sin(f*.21), 0, 6*cos(f*.2))
    bpy.context.view_layer.update()
    sword = bones["Sword"]
    parent = bones["Hand.R"]
    rest = parent.matrix @ parent.bone.matrix_local.inverted() @ sword.bone.matrix_local
    handle = rig.matrix_world @ rest.translation
    angle = radians(pitch)
    aim = Vector((sin(radians(sweep))*cos(angle), -cos(radians(sweep))*cos(angle), sin(angle)))
    aim = rig.matrix_world.to_quaternion() @ aim
    for start, end, point in HITS:
        weight = contact(f, start, end)
        if weight:
            aim = aim.lerp((Vector(point)-handle).normalized(), weight).normalized()
    if ride:
        # Detach from the hand for sword flight and summon it back on the dive.
        handle = handle.lerp(rig.matrix_world @ Vector((0, .34, -.015)), ride)
        aim = aim.lerp(Vector((sign, 0, 0)), ride).normalized()
    sword.rotation_mode = "QUATERNION"
    orient = aim.to_track_quat("-Y", "Z").to_matrix().to_4x4()
    orient.translation = handle
    sword.matrix_basis = rest.inverted() @ rig.matrix_world.inverted() @ orient @ Matrix.Rotation(radians(-90), 4, "X")
    sword.keyframe_insert("location", frame=f)
    sword.keyframe_insert("rotation_quaternion", frame=f)
    return handle, handle + 1.12*aim
