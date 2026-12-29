"""Read a local face_workflow output directory without importing the fitter.

Geometry and expression offsets stay in metres, +Y up and +Z forward.
Triangle corners retain independent UVs, normalized per material tile.
"""
from hashlib import sha256
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import numpy as np


def _path(root, name):
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"Face asset outside the work directory: {name}")
    return path


def _read(path, fields):
    if not path.is_file():
        raise ValueError(f"Missing face data: {path.name}")
    try:
        with ZipFile(path) as archive:
            members = archive.infolist()
            if (sum(m.file_size for m in members) > 512 * 1024**2
                    or len({m.filename for m in members}) != len(members)):
                raise ValueError("Oversized or ambiguous face archive")
        with np.load(path, allow_pickle=False) as data:
            return {key: data[key] for key in fields.split()}
    except (BadZipFile, KeyError, EOFError, ValueError) as exc:
        raise ValueError(f"Cannot read {path.name}: {exc}") from exc


def _check(array, shape, name, integer=False):
    if (array.shape != shape or array.dtype.kind not in ("iu" if integer else "iuf")
            or not array.size or not np.isfinite(array).all()):
        raise ValueError(f"Invalid face {name}, expected numeric array {shape}")
    return array


def _indices(array, shape, limit, name):
    _check(array, shape, name, integer=True)
    if array.min() < 0 or array.max() >= limit:
        raise ValueError(f"Out-of-range {name}")
    return array.astype(np.int32)


def _names(array, label):
    if array.ndim != 1 or not array.size or array.dtype.kind not in "US":
        raise ValueError(f"Invalid face {label} names")
    names = array.astype(str).tolist()
    if (len(set(names)) != len(names)
            or any(not n.strip() or not n.isprintable() or len(n.encode()) > 63 for n in names)):
        raise ValueError(f"Invalid or duplicate face {label} names")
    return names


def _digest(path):
    return sha256(path.read_bytes()).hexdigest()


def _receipt(root, name, key, geometry):
    path = _path(root, name)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get(key) != _digest(geometry):
        raise ValueError(f"{path.name} does not match this neutral head")
    return data


def _maps(root, geometry, iris):
    folder = _path(root, "textures")
    bake = _receipt(root, "bake_qa/bake-receipt.json", "geometry_sha256", geometry)
    if not folder.exists() and not iris and bake is None:
        return {}
    # Only bind visible color. Clear cornea, surface response and normals
    # are authored by the renderer, not sampled as color from placeholders.
    maps = {}
    for tile, stem in ((1001, "Skin-Photo"), (1002, "Eye-Interior"), (1004, "Eye-Interior"),
                       (1006, "Mouth-Provisional"), (1007, "Mouth-Provisional")):
        path = _path(root, f"textures/GNM-{stem}.{tile}.png")
        if path.is_file():
            maps[tile] = path
        elif tile < 1006:
            raise ValueError(f"Missing face color map: {path.name}")
    if len(set(maps.values())) != len(maps):
        raise ValueError("Face texture tiles must be separate files")
    if iris:
        receipt = _receipt(root, "iris_textures/iris-uv-receipt.json",
                           "geometry_sha256_unchanged", geometry)
        for tile in (1002, 1004):
            original = maps[tile]
            name = f"GNM-Eye-Interior.{tile}.png"
            adjusted = _path(root, "iris_textures/" + name)
            if not adjusted.is_file() or adjusted in maps.values():
                raise ValueError(f"Missing or aliased adjusted iris: {name}")
            if receipt is not None:
                entries = receipt.get("tiles")
                item = entries.get(name) if isinstance(entries, dict) else None
                if (not isinstance(item, dict) or item.get("source_sha256") != _digest(original)
                        or item.get("output_sha256") != _digest(adjusted)):
                    raise ValueError(f"Iris receipt does not match {name}")
            maps[tile] = adjusted
    return maps


def _controls(root, geometry, vertices, triangles, uv):
    _receipt(root, "rig/mesh-receipt.json", "source_npz_sha256", geometry)
    data = _read(_path(root, "rig/head-controls.npz"),
                 "positions source_index triangles uv controls position_deltas joint_names joint_positions")
    n = data["source_index"].size
    source = _indices(data["source_index"], (n,), len(vertices), "source index")
    faces = _indices(data["triangles"], triangles.shape, n, "control triangles")
    points = _check(data["positions"], (n, 3), "control positions")
    coords = _check(data["uv"], (n, 2), "control UVs")
    if (not np.array_equal(source[faces], triangles)
            or not np.allclose(points, vertices[source], atol=1e-6, rtol=0)
            or not np.allclose(coords[faces], uv, atol=1e-6, rtol=0)):
        raise ValueError("Face controls use a different neutral head or UV layout")

    names = _names(data["controls"], "expression")
    deltas = _check(data["position_deltas"], (len(names), n, 3), "expression deltas")
    # A seam can split one source point several ways. Every copy must move
    # together, otherwise a single offset on the original point is ambiguous.
    ids, first = np.unique(source, return_index=True)
    if len(ids) != len(vertices):
        raise ValueError("Incomplete face control vertex coverage")
    expressions = {}
    for name, split in zip(names, deltas):
        delta = split[first]
        if not np.allclose(delta[source], split, atol=1e-7, rtol=0):
            raise ValueError(f"Inconsistent expression at UV seam: {name}")
        expressions[name] = delta
    joints = _names(data["joint_names"], "joint")
    xyz = _check(data["joint_positions"], (len(joints), 3), "joint positions")
    eyes = {}
    for side, name, sign in ((".L", "left_eye", 1), (".R", "right_eye", -1)):
        if name not in joints or sign * xyz[joints.index(name), 0] <= 0:
            raise ValueError(f"Missing or misaligned face joint: {name}")
        eyes[side] = xyz[joints.index(name)]
    return expressions, eyes


def _eyes(vertices, triangles, tiles):
    eyes = {}
    for tile in (1002, 1004):
        points = vertices[np.unique(triangles[tiles == tile])].astype(float)
        lower, upper = points.min(axis=0), points.max(axis=0)
        center = (lower + upper) * .5
        # Approximate a pivot from the globe when no joint data is supplied.
        p = points - center
        system = np.column_stack((2*p, np.ones(len(p))))
        fit, _, rank, _ = np.linalg.lstsq(system, (p*p).sum(axis=1), rcond=None)
        if rank == 4 and np.all(np.abs(fit[:3]) < (upper - lower) * .5):
            center += fit[:3]
        side = ".L" if center[0] > 0 else ".R"
        if side in eyes or center[0] == 0:
            raise ValueError("Expected one ocular tile on each side of the face")
        eyes[side] = center
    return eyes


def _iris_layout(root, textures):
    """Accept calibrated UV discs from the fitter or a portable example."""
    source = _path(root, "iris_textures/iris-uv-receipt.json")
    if source.is_file():
        tiles = json.loads(source.read_text(encoding="utf-8"))["tiles"]
    else:
        source = _path(root, "fit.json")
        if not source.is_file():
            raise ValueError("Iris detail requires calibrated UV discs")
        tiles = json.loads(source.read_text(encoding="utf-8"))["iris"]
    discs = {}
    for tile in (1002, 1004):
        path = textures[tile]
        entry = tiles[path.name]
        center = np.asarray(entry["center_uv"], dtype=float)
        radius = float(entry["radius_uv"])
        if (center.shape != (2,) or not np.isfinite(center).all()
                or not .005 < radius <= .5 or (center < radius).any()
                or (center > 1-radius).any() or entry.get("output_sha256") != _digest(path)):
            raise ValueError(f"Invalid iris calibration for tile {tile}")
        discs[tile] = (*center, radius)
    return discs


def load_bundle(work, controls=False, iris=False, iris_detail=False):
    """Load a neutral head, optional expression deltas and optional iris color."""
    root = Path(work).expanduser().resolve()
    geometry = _path(root, "consensus/face-v1.npz")
    data = _read(geometry, "neutral triangles uv")
    vertices = _check(data["neutral"], (data["neutral"].size // 3, 3), "vertices")
    count = data["triangles"].size // 3
    triangles = _indices(data["triangles"], (count, 3), len(vertices), "triangles")
    uv = _check(data["uv"], (count, 3, 2), "UVs").astype(float)
    # Determine the tile by the face interior so u=1 on a shared tile
    # boundary maps to the correct edge of either neighboring material.
    offset = np.floor(uv[:, :, 0].mean(axis=1))
    uv[:, :, 0] -= offset[:, None]
    if offset.min() < 0 or offset.max() > 6 or uv.min() < -1e-6 or uv.max() > 1.000001:
        raise ValueError("Invalid or cross-tile facial UVs")
    tiles = offset.astype(np.int32) + 1001
    if not {1001, 1002, 1004}.issubset(np.unique(tiles)):
        raise ValueError("Neutral face requires skin and both eye interior tiles")
    if controls:
        expressions, eyes = _controls(root, geometry, vertices, triangles, uv)
    else:
        expressions, eyes = {}, _eyes(vertices, triangles, tiles)
    textures = _maps(root, geometry, iris)
    return dict(vertices=vertices, triangles=triangles, uv=uv.clip(0, 1), tiles=tiles,
                textures=textures, eyes=eyes, expressions=expressions,
                discs=_iris_layout(root, textures) if iris_detail else {})
