"""Check the skinned, sampled TRS clips produced by Blender's GLB exporter."""
import json
import math
from pathlib import Path
import struct


def _read_glb(path):
    raw = path.read_bytes()
    if len(raw) < 28:
        raise ValueError("truncated GLB header")
    magic, version, length, size, kind = struct.unpack_from("<4sIII4s", raw)
    if (magic, version, length, kind) != (b"glTF", 2, len(raw), b"JSON"):
        raise ValueError("Expected a complete GLB 2.0 file with a JSON header")
    end = 20 + size
    size, kind = struct.unpack_from("<I4s", raw, end)
    if kind != b"BIN\0" or end + 8 + size != length:
        raise ValueError("Expected an embedded GLB binary buffer")
    return json.loads(raw[20:end]), memoryview(raw)[end + 8:]


def _samples(doc, data, index, kind):
    accessor = doc["accessors"][index]
    view = doc["bufferViews"][accessor["bufferView"]]
    if accessor["componentType"] != 5126 or accessor["type"] != kind or view["buffer"] != 0:
        raise ValueError(f"accessor {index} must contain embedded {kind} floats")
    row = struct.Struct({"SCALAR": "<f", "VEC3": "<3f", "VEC4": "<4f"}[kind])
    base = view.get("byteOffset", 0)
    offset = accessor.get("byteOffset", 0)
    stride = view.get("byteStride", row.size)
    count = accessor["count"]
    end = offset + stride * (count - 1) + row.size
    if (min(offset, base) < 0 or stride < row.size or count < 1
            or end > view["byteLength"] or base + end > len(data)):
        raise ValueError(f"invalid animation buffer range for accessor {index}")
    rows = [row.unpack_from(data, base + offset + i * stride) for i in range(count)]
    if not all(math.isfinite(x) for sample in rows for x in sample):
        raise ValueError(f"non-finite animation data in accessor {index}")
    return rows


def _distance(a, b, rotation):
    # Both signs represent the same orientation.
    direct = max(abs(x - y) for x, y in zip(a, b))
    return min(direct, max(abs(x + y) for x, y in zip(a, b))) if rotation else direct


def _check_clip(doc, data, animation, clip, joints):
    start, end, moving = math.inf, -math.inf, False
    for channel in animation["channels"]:
        sampler = animation["samplers"][channel["sampler"]]
        node, path = channel["target"]["node"], channel["target"]["path"]
        if path not in ("rotation", "translation", "scale") or not 0 <= node < len(doc["nodes"]):
            raise ValueError(f"unexpected target {path} on node {node}")
        rotation = path == "rotation"
        times = [t for t, in _samples(doc, data, sampler["input"], "SCALAR")]
        values = _samples(doc, data, sampler["output"], "VEC4" if rotation else "VEC3")
        if sampler.get("interpolation") == "CUBICSPLINE":
            if len(values) != len(times) * 3:
                raise ValueError(f"missing spline tangents for node {node} {path}")
            values = values[1::3]  # Each key is stored between its two tangents.
        if len(times) != len(values) or any(a >= b for a, b in zip(times, times[1:])):
            raise ValueError(f"mismatched samples or unordered times for node {node} {path}")
        if rotation and any(abs(math.hypot(*q) - 1) > 1e-4 for q in values):
            raise ValueError(f"invalid quaternion for node {node}")
        start, end = min(start, times[0]), max(end, times[-1])
        if clip["loop"] and _distance(values[0], values[-1], rotation) > 1e-4:
            raise ValueError(f"loop endpoints differ on {doc['nodes'][node].get('name', node)} {path}")
        if node in joints and any(_distance(values[0], v, rotation) > 1e-5 for v in values[1:]):
            moving = True
    if not moving:
        raise ValueError("no animated joint motion found, check the rig action and bake settings")
    seconds = clip["seconds"]
    if abs(start) > 1e-4 or not math.isclose(end, seconds, abs_tol=1e-4):
        raise ValueError(f"expected 0 to {seconds:g} seconds, got {start:g} to {end:g}")


def check_glb(path: Path, clips: list[dict]) -> dict:
    """Validate exported clips against their name, seconds and loop settings."""
    context = path.name
    try:
        doc, data = _read_glb(path)
        joints = set()
        for node in doc.get("nodes", []):
            if "skin" in node and "mesh" in node:
                primitives = doc["meshes"][node["mesh"]]["primitives"]
                if any({"POSITION", "JOINTS_0", "WEIGHTS_0"} <= p["attributes"].keys() for p in primitives):
                    joints.update(doc["skins"][node["skin"]]["joints"])
        if not joints or min(joints) < 0 or max(joints) >= len(doc["nodes"]):
            raise ValueError("missing skinned mesh with valid joints and vertex weights")
        expected = {clip["name"]: clip for clip in clips}
        animations = doc.get("animations", [])
        names = [a.get("name", "") for a in animations]
        if not clips or len(expected) != len(clips) or sorted(names) != sorted(expected):
            raise ValueError(f"expected unique animation names {list(expected)}, got {names}")
        for animation in animations:
            name = animation["name"]
            context = f"{path.name}, clip {name!r}"
            _check_clip(doc, data, animation, expected[name], joints)
        return {"meshes": len(doc["meshes"]), "skins": len(doc["skins"]), "joints": len(joints),
                "animations": len(animations), "channels": sum(len(a["channels"]) for a in animations)}
    except (ValueError, KeyError, IndexError, TypeError, AttributeError, struct.error) as error:
        raise ValueError(f"{context}: {error}") from error
