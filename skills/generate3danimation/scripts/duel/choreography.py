"""Two swordsmen. Distances in meters, angles in degrees, 24 frames per second."""
from math import acos, atan2, degrees, radians, sin, cos, pi

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector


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


def _guard(f, sign):
    # Fold the empty hand into a sword seal on the draw and the recovery.
    # The two fighters take turns leading and answering the attacks.
    return max(contact(f, 1, 5) if sign < 0 else 0,
               contact(f, 30, 34) if sign < 0 else 0,
               contact(f, 42, 46) if sign < 0 else 0,
               contact(f, 60, 67) if sign > 0 else contact(f, 72, 74),
               contact(f, 107, 131) if sign > 0 else contact(f, 115, 150),
               contact(f, 175, 180) if sign < 0 else 0)


def _seal(bones, f, weight):
    if not weight:
        return
    for digit, curl in (("Thumb", .83), ("Index", .01), ("Middle", .05), ("Ring", .95), ("Pinky", 1)):
        for i in range(1, 4):
            bone = bones[f"{digit}.{i:02d}.L"]
            closed = Quaternion().slerp(Quaternion(bone.bone["curl"]), curl)
            if i == 1 and digit == "Index":
                # Draw the index finger in alongside the middle finger.
                closed = Quaternion((0, 0, 1), radians(-7.5)) @ closed
            bone.rotation_quaternion = bone.rotation_quaternion.slerp(closed, weight)
            bone.keyframe_insert("rotation_quaternion", frame=f)


def pose(rig, f, sign):
    bones = rig.pose.bones
    human = rig.get("human")
    def turn(name, x, y=0, z=0):
        b = bones[name]
        b.rotation_mode = "XYZ"
        b.rotation_euler = Euler(tuple(map(radians, (x, y, z))))
        if human and name in ("Forearm.R", "Hand.R"):
            # The final wrist fit keys these two rotations as quaternions.
            return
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
    if human:
        guard = _guard(f, sign)
        # Lead the parry from the shoulder. The blade trails the hand, then
        # tips past neutral after each lock before returning to guard.
        press = max(contact(f, a, b) for a, b, _ in HITS)
        recoil = max(contact(f, b+3, b+3) for _, b, _ in HITS)
        load = max(contact(f, a-5, a-4) for a, _, _ in HITS)
        twist += sign*(9*press - 12*recoil + 8*guard)
        lean += sign*(5*press - 4*load) - 4*guard
        arm += sign*(10*load - 7*press) + 6*recoil
        elbow += 13*recoil + 5*load
        pitch += 10*load - 12*recoil
        # Keep a soft bend at the wrist as the hilt passes the hip on
        # release and recall. Let the edge sweep out ahead of the hand.
        draw = max(contact(f, 44, 49), contact(f, 71, 76))
        sweep *= 1 - .61*draw
        if sign < 0:
            arm -= 22*contact(f, 1, 3)
            elbow += 8*contact(f, 1, 4)
        else:
            arm += 22*contact(f, 23, 24)
            cast = contact(f, 118, 135)
            arm += 18*cast
            elbow -= 7*cast
            pitch -= 8*cast
            sweep *= 1 - .61*contact(f, 163, 180)
        # Carry the sword around the outside on the turn. Crossing 180°
        # behind the back would snap the wrist into the opposite roll.
        sweep += 30 * contact(f, 5, 7)
        if 89 < f < 110:
            sweep = between(f, [(89, 116), (96, 103), (101, 68), (108, -72),
                                (110, (CAST if sign > 0 else WARD)[0][-1])])[0]
    spin = between(f, [(94, 0), (110, 180)])[0]
    rig.location = (-sign*dist, -sign*(.41*contact(f, 85, 93) + .06), alt)
    rig.rotation_euler.z = radians(sign*(90+spin))
    rig.keyframe_insert("location", frame=f)
    rig.keyframe_insert("rotation_euler", frame=f)
    if rig.get("reference_rig") == "spine":
        # A creature hovers next to its weapon and casts it independently.
        # Keep its painted side visible during the pass.
        facing = sign*cos(radians(spin))
        rig.rotation_euler.z = radians(19*facing)
        rig.location.z += max(.10, .93 - rig["body_height"]*.5) + .05*sin(.31*f)
        rig.keyframe_insert("location", frame=f)
        rig.keyframe_insert("rotation_euler", frame=f)
        for i, name in enumerate(("Base", "Body", "Bend", "Tip")):
            turn(name, 3*sin(.22*f-.47*i), 0, (3+i)*sin(.28*f-.62*i))
        bpy.context.view_layer.update()
        handle = Vector((rig.location.x+.48*facing, -.30, alt+1.22-.45*drop+.13*sin(f*.23)))
        rotation = Matrix.Rotation(radians(sign*(90+spin)), 3, "Z")
        return blade_pose(rig, f, sign, pitch, sweep, ride, handle,
                          bones["Sword"].bone.matrix_local, rotation, alt)
    fitted = rig.get("reference_rig") == "biped"
    def neutral(side):
        if not fitted:
            return 0
        joint = bones["UpperArm"+side].bone
        # The shoulder angle is measured in armature space. Bone.vector
        # alone is relative to the chest on a parented bone.
        axis = joint.tail_local-joint.head_local if human else joint.vector
        return degrees(atan2(axis.x, -axis.z))
    leg = bones["Thigh.R"].length + bones["Shin.R"].length
    length_scale = leg / .84 if fitted else 1
    drop *= length_scale
    reach *= length_scale
    pelvis = bones["Pelvis"]
    pelvis.location.y = -drop
    pelvis.keyframe_insert("location", frame=f)
    if fitted:
        facing = sign*cos(radians(spin))
        twist = twist*.72 - facing*15
    bank = -5 * cos(f*.2)
    if human:
        bank = 6*load - 7*press + sign*(5*guard - 3*recoil) + 3*sin(f*.11)
    turn("Chest", lean, twist, bank)
    if fitted:
        # Stabilize the head relative to the horizon as the torso twists.
        chest = bones["Chest"].rotation_euler.to_matrix()
        nod = radians(3 + lean*.14 + 6*sin(f*.24))
        glance = radians(-facing*33 + twist*.14)
        if human:
            # Look into the attack and lead the body through the turn.
            portrait = contact(f, 1, 3) if sign < 0 else contact(f, 107, 110)
            tracking = contact(f, 93, 98) - .4*contact(f, 103, 106)
            glance = radians(-facing*(10 + 24*portrait) + sign*tracking*38)
            nod = radians(2 + 5*press - 4*load + 7*sign*contact(f, 85, 89)
                          + 2*sin(.17*f + sign))
        aim = Euler((nod, glance, radians(3*sin(.15*f))), "YXZ").to_matrix()
        angles = (chest.transposed() @ aim).to_euler("XYZ")
        turn("Head", *map(degrees, angles))
    else:
        turn("Head", -.83*lean + 4 + 6*sin(f*.24), -.8*twist, 3)
    turn("UpperArm.R", arm, 0, neutral(".R") + 14 + 20*sin(f*.16)**2)
    turn("Forearm.R", -elbow)
    turn("Hand.R", 0 if human else -5)
    if human:
        fold = _guard(f-.65, sign)
        wrist = _guard(f-1.25, sign)
        turn("UpperArm.L", free*(1-guard) + (-74 + 5*sin(.23*f))*guard, 47*guard,
             neutral(".L")-22 - (15*press + 25*ride)*(1-guard))
        turn("Forearm.L", (-23 - 12*cos(.21*f+sign))*(1-fold) - (98 + 5*sin(.23*f))*fold,
             12*fold)
        turn("Hand.L", -8 + 9*sin(.24*f)*(1-wrist), -34 + 19*wrist, 2 - 13*(1-wrist))
    else:
        turn("UpperArm.L", free, 0, neutral(".L")-28-28*ride)
        turn("Forearm.L", -21 - 17 * cos(f*.26))
        turn("Hand.L", -12, -28, -10)
    for side, direction in ((".R", 1), (".L", -1)):
        # Two-link solve for level feet. Raise the forward knee in free flight.
        flight = max(0, air-ride)
        lift = length_scale*flight*(.30 if direction == 1 else .12)
        forward = direction*reach
        down = leg - drop - lift
        if human and sign < 0:
            # The defender folds a different knee in the airborne lock.
            if direction<0:
                down -= .115*flight
                forward *= 1-.31*flight
            else:
                down += .079*flight
                forward *= 1-.15*flight
        angle = degrees(atan2(-forward, down))
        bend = degrees(acos(min(.9999, (down*down + forward*forward)**.5 / leg)))
        turn("Thigh"+side, angle-bend)
        turn("Shin"+side, 2*bend)
        turn("Foot"+side, -angle-bend + flight*27)
        if "Robe"+side in bones:
            if rig.get("woven_coat"):
                # Spread on take-off, then let the hem catch up after the
                # waist turns. Sample the same choreography at two delays.
                def drag(at):
                    travel = DUEL + (CAST if sign > 0 else WARD)
                    before = between(max(1, at-3), travel)
                    after = between(min(180, at+3), travel)
                    speed = min(1., abs(after[0]-before[0])*.77 + .47*abs(after[1]-before[1]))
                    gust = contact(at, 55, 94)
                    wheel = contact(at, 97, 106)
                    lift = min(76, 20+56*drop+23*speed+18*gust+12*wheel+3*sin(at*.23+direction))
                    sweep = direction*(6+5*gust+2*sin(at*.19)) - sign*18*wheel
                    return lift, sweep
                lift, spread = drag(f-1)
                hem, sweep_angle = drag(f-5)
                turn("Robe"+side, lift, 3*direction, spread)
                turn("RobeTip"+side, .88*hem-lift+6*sin(f*.17+direction), 0, sweep_angle-spread)
            else:
                turn("Robe"+side, 28 + wind*.78 + 9*direction, 0, direction*(12 + 6*sin(f*.21)))
                turn("RobeTip"+side, -18 + 13*sin(f*.23+direction))
    if "Hair" in bones and not rig.get("groom_motion"):
        turn("Hair", 17+wind*.89, 0, 13*sin(f*.19))
        turn("HairTip", -16+16*sin(f*.21), 0, 6*cos(f*.2))
    if human:
        import human_detail
        human_detail.pose(rig, f)
        _seal(bones, f, wrist)
    bpy.context.view_layer.update()
    sword = bones["Sword"]
    parent = bones["Hand.R"]
    rest = parent.matrix @ parent.bone.matrix_local.inverted() @ sword.bone.matrix_local
    handle = rig.matrix_world @ rest.translation
    return blade_pose(rig, f, sign, pitch, sweep, ride, handle, rest,
                      rig.matrix_world.to_quaternion(), alt)


def _contact_pose(rig, f, handle, aim):
    for start, end, point in HITS:
        weight = contact(f, start, end)
        if weight:
            delta = Vector(point)-handle
            step = Vector()
            if rig.get("reference_rig") and delta.length > 1.02:
                # A shorter reach needs an extra step into the lock. Keep
                # the grip attached to the hand rather than stretching the arm.
                lateral = Vector((delta.x, delta.y, 0))
                allowed = max(0, 1.02**2 - delta.z**2)**.5
                step = lateral.normalized() * (lateral.length - allowed)
                step.z = delta.z - max(-1.02, min(1.02, delta.z))
                step *= weight
            return aim.lerp((delta-step).normalized(), weight).normalized(), step
    return aim, None


def _fit_grip(rig, f, handle, aim, ride):
    """Align the shaft through the curled fingers, sharing roll with the forearm."""
    fore, hand = rig.pose.bones["Forearm.R"], rig.pose.bones["Hand.R"]
    wrist = rig.matrix_world @ hand.head
    axis = (rig.matrix_world.to_3x3() @ fore.vector).normalized()
    basis = (rig.matrix_world @ hand.matrix).to_quaternion()
    across = basis @ hand.bone.matrix_local.to_quaternion().inverted() @ Vector((0,-1,0))
    grip = handle
    # Moving the wrist also moves the hilt. Solve the contact direction
    # again with that offset before placing the blade on the shared point.
    for _ in range(8):
        target, step = _contact_pose(rig, f, grip, aim)
        roll = atan2(axis.dot(across.cross(target)), across.dot(target))
        twist = Quaternion(axis, roll)
        motion = (twist @ across).rotation_difference(target) @ twist
        motion = motion.slerp(Quaternion(), ride)
        moved = wrist + motion @ (handle-wrist)
        if step is None or (moved-grip).length < 1e-6:
            break
        grip = moved
    shared = .6 * roll * (1-ride)
    elbow = fore.rotation_euler.to_quaternion()
    fore.rotation_mode = hand.rotation_mode = "QUATERNION"
    fore.rotation_quaternion = elbow @ Quaternion((0,1,0), shared)
    hand.rotation_quaternion = basis.inverted() @ Quaternion(axis, -shared) @ motion @ basis
    for bone in (fore, hand):
        bone.keyframe_insert("rotation_quaternion", frame=f)
    bpy.context.view_layer.update()
    sword = rig.pose.bones["Sword"]
    rest = hand.matrix @ hand.bone.matrix_local.inverted() @ sword.bone.matrix_local
    return rig.matrix_world @ rest.translation, rest


def blade_pose(rig, f, sign, pitch, sweep, ride, handle, rest, rotation, alt):
    sword = rig.pose.bones["Sword"]
    angle = radians(pitch)
    aim = Vector((sin(radians(sweep))*cos(angle), -cos(radians(sweep))*cos(angle), sin(angle)))
    aim = rotation @ aim
    if rig.get("human"):
        handle, rest = _fit_grip(rig, f, handle, aim, ride)
    aim, step = _contact_pose(rig, f, handle, aim)
    if step is not None and step.length:
        rig.location += step
        rig.keyframe_insert("location", frame=f)
        bpy.context.view_layer.update()
        handle += step
    if ride:
        # Detach from the hand for sword flight and summon it back on the dive.
        mount = Vector((rig.location.x-sign*.34, rig.location.y, alt-.015))
        handle = handle.lerp(mount, ride)
        aim = aim.lerp(Vector((sign, 0, 0)), ride).normalized()
    sword.rotation_mode = "QUATERNION"
    orient = aim.to_track_quat("-Y", "Z").to_matrix().to_4x4()
    orient.translation = handle
    sword.matrix_basis = rest.inverted() @ rig.matrix_world.inverted() @ orient @ Matrix.Rotation(radians(-90), 4, "X")
    sword.keyframe_insert("location", frame=f)
    sword.keyframe_insert("rotation_quaternion", frame=f)
    return handle, handle + 1.12*aim
