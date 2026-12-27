"""Translate motion JSON into editable pose-bone keys in the rig's rotation modes."""
import math

import bpy
from mathutils import Euler


def _fields(obj, required, optional=()):
    if not isinstance(obj, dict) or not set(required) <= obj.keys() <= set(required) | set(optional):
        raise ValueError(f"Expected fields {required}, optional {optional}. Got {list(obj) if isinstance(obj, dict) else type(obj)}")


def _number(n):
    return type(n) in (float, int) and math.isfinite(n)


def _validate(spec, rig):
    _fields(spec, ("fps", "clips"))
    if type(spec["fps"]) is not int or not 1 <= spec["fps"] <= 240:
        raise ValueError("fps must be an integer from 1 to 240")
    if not isinstance(spec["clips"], list) or not spec["clips"]:
        raise ValueError("Supply a non-empty clips list")
    names, channels = set(), set()
    for clip in spec["clips"]:
        _fields(clip, ("name", "frames", "loop", "bones"), ("speed_mps",))
        name, end = clip["name"], clip["frames"]
        if not isinstance(name, str) or not name.strip() or len(name.encode()) > 63 or name in names:
            raise ValueError(f"Use unique non-empty clip names of at most 63 bytes. Got {name!r}")
        names.add(name)
        if type(end) is not int or not 1 <= end <= 1048574 or type(clip["loop"]) is not bool:
            raise ValueError(f"{name}: frames must be a positive Blender frame number and loop a boolean")
        if not _number(clip.get("speed_mps", 0)):
            raise ValueError(f"{name}: speed_mps must be a finite number")
        if not isinstance(clip["bones"], dict) or not clip["bones"]:
            raise ValueError(f"{name}: supply at least one bone")
        for bone, curves in clip["bones"].items():
            if bone not in rig.pose.bones:
                raise ValueError(f"{name}: unknown bone {bone!r} on {rig.name}. Run inspect for bone names.")
            _fields(curves, (), ("rotation", "location"))
            if not curves:
                raise ValueError(f"{name}: no channels supplied for {bone}")
            for channel, keys in curves.items():
                label = f"{name}/{bone}/{channel}"
                if not isinstance(keys, list) or not keys:
                    raise ValueError(f"{label}: supply keys [frame, x, y, z]")
                prev = -1
                for row in keys:
                    if (not isinstance(row, list) or len(row) != 4 or type(row[0]) is not int
                            or row[0] <= prev or not all(_number(v) for v in row[1:])):
                        raise ValueError(f"{label}: keys must be increasing [integer frame, x, y, z] with finite values")
                    prev = row[0]
                if keys[0][0] != 0 or prev != end:
                    raise ValueError(f"{label}: keys must start at 0 and finish at {end}")
                channels.add((bone, channel))
    return sorted(channels)


def _insert(bone, channel, keys):
    previous = None
    for frame, x, y, z in keys:
        if channel == "location":
            path, value = "location", (x, y, z)
        else:
            rotation = Euler(tuple(math.radians(v) for v in (x, y, z)), "XYZ")
            mode = bone.rotation_mode
            if mode == "QUATERNION":
                path, value = "rotation_quaternion", rotation.to_quaternion()
                if previous is not None and value.dot(previous) < 0:
                    value.negate()
            elif mode == "AXIS_ANGLE":
                axis, angle = rotation.to_quaternion().to_axis_angle()
                path, value = "rotation_axis_angle", (angle, *axis)
            else:
                path = "rotation_euler"
                value = rotation.to_matrix().to_euler(mode, previous) if previous else rotation.to_matrix().to_euler(mode)
        setattr(bone, path, value)
        bone.keyframe_insert(data_path=path, frame=frame, group=bone.name)
        previous = value


def create_actions(spec, rig):
    channels = _validate(spec, rig)
    scene = bpy.context.scene
    scene.render.fps, scene.render.fps_base = spec["fps"], 1.0
    actions = []
    for clip in spec["clips"]:
        name = clip["name"]
        if name in bpy.data.actions:
            # The original stays in the editable copy, with its NLA references intact.
            original = bpy.data.actions[name]
            original.use_fake_user = True
            original.name = "Source." + name
        action = bpy.data.actions.new(name)
        action.use_fake_user = True
        rig.animation_data.action = action
        for bone, channel in channels:
            # Key the union of channels so switching actions cannot leave a stale pose.
            keys = clip["bones"].get(bone, {}).get(channel)
            _insert(rig.pose.bones[bone], channel, keys or [[0, 0, 0, 0], [clip["frames"], 0, 0, 0]])
        actions.append((action, clip["loop"], clip.get("speed_mps")))
    return actions
