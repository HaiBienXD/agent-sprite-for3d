"""Build the clothed quad cage from MPFB2's CC0 asset directory (offline)."""
from pathlib import Path
import gzip
import json
import sys

import numpy as np


def compile_suit(data):
    vertices, groups = [], {}
    for row in (data / "3dobjs/base.obj").read_text(encoding="utf-8").splitlines():
        if row.startswith("v "):
            vertices.append(list(map(float, row.split()[1:4])))
        elif row.startswith("g "):
            group = groups.setdefault(row.split()[1], [])
        elif row.startswith("f "):
            group.append([int(item.split("/")[0])-1 for item in row.split()[1:]])

    def load(name):
        path = data / "rigs/standard" / (name + ".game_engine.json")
        return json.loads(path.read_text(encoding="utf-8"))

    def delta(key):
        result = np.zeros_like(vertices)
        path = data / "targets/macrodetails" / (key + ".target.gz")
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            for line in stream:
                if line and line[0].isdigit():
                    index, x, y, z = line.split()[:4]
                    result[int(index)] = (float(x), float(y), float(z))
        return result

    # The helper is a unitard with open wrists and neck. Drop all of the
    # unrelated mesh groups, keeping the UV-independent surface intact.
    source = np.asarray(groups["helper-tights"])
    ids = np.unique(source)
    quads = np.searchsorted(ids, source)
    rig, skin = load("rig"), load("weights")["weights"]
    lookup = {v: i for i, v in enumerate(ids)}
    columns, weights, joints = [], [], []
    for name, pairs in skin.items():
        column = np.zeros(len(ids))
        for index, amount in pairs:
            if index in lookup:
                column[lookup[index]] = amount
        if column.any():
            columns.append(name)
            weights.append(column)
            joints.append(np.unique(groups[rig[name]["head"]["cube_name"]]))

    def samples(points):
        landmarks = [points[j].mean(axis=0) for j in joints]
        return np.vstack((points[ids], landmarks))[:, [0, 2, 1]]*(.1, -.1, .1)

    shapes = []
    for frame in ("female", "male"):
        offsets = [delta(f"{k}-{frame}-young") for k in ("asian", "african", "caucasian")]
        neutral = np.asarray(vertices) + np.mean(offsets, axis=0)
        for muscle in ("average", "max"):
            for weight in ("average", "min"):
                key = f"universal-{frame}-young-{muscle}muscle-{weight}weight"
                shapes.append(samples(neutral + delta(key)))
    np.savez_compressed(Path(__file__).with_name("unitard.npz"), faces=quads.astype("u2"),
                        shapes=np.asarray(shapes, "f4"), names=np.array(columns),
                        weights=np.asarray(weights, "f4").T)


if __name__ == "__main__":
    compile_suit(Path(sys.argv[1]))
