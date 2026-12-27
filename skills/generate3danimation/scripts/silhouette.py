"""Separate a single isolated subject and identify open spaces between limbs."""
import numpy as np


def _runs(row, minimum=1):
    ends = np.flatnonzero(np.diff(np.r_[False, row, False]))
    return [(int(a), int(b)) for a, b in ends.reshape((-1, 2)) if b - a >= minimum]


def _components(mask):
    # Connected scanline intervals. This also handles transparent holes without
    # introducing OpenCV or SciPy into the Blender installation.
    groups, previous = {}, []
    for y, row in enumerate(mask):
        current = []
        for a, b in _runs(row):
            active = {key for left, right, key in previous if left < b and a < right}
            key = min(active, default=(y, a))
            for other in active - {key}:
                groups[key].extend(groups.pop(other))
                for span in previous + current:
                    if span[2] == other:
                        span[2] = key
            groups.setdefault(key, []).append((y, a, b))
            current.append([a, b, key])
        previous = current
    return groups.values()


def extract(pixels):
    """Top-down RGBA. Return a full-resolution mask and separation method."""
    h, w = pixels.shape[:2]
    if min(h, w) < 16:
        raise ValueError("Use an image at least 16 pixels on each side")
    if np.mean(pixels[:, :, 3] < .5) > .01:
        foreground = pixels[:, :, 3] >= .5
        method = "alpha"
    else:
        # Estimate a solid background at the border. Only remove regions that
        # touch the border, retaining matching features like white eyes.
        rgb = pixels[:, :, :3]
        rim = np.concatenate((rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]))
        color = np.median(rim, axis=0)
        if np.mean(np.abs(rim - color).max(axis=1) < .10) < .8:
            raise ValueError("Busy background. Isolate one character on transparency or a flat color.")
        foreground = np.ones((h, w), bool)
        for spans in _components(np.abs(rgb - color).max(axis=2) < .10):
            if any(y in (0, h-1) or not a or b == w for y, a, b in spans):
                for y, a, b in spans:
                    foreground[y, a:b] = False
        method = "border"
    groups = sorted(_components(foreground), key=lambda g: sum(b - a for _, a, b in g), reverse=True)
    if not groups or foreground.mean() > .985:
        raise ValueError("No distinct subject. Use one full character with a clear margin.")
    mask = np.zeros_like(foreground)
    for y, a, b in groups[0]:
        mask[y, a:b] = True
    if mask.sum() < 60 or min(mask.any(axis=0).sum(), mask.any(axis=1).sum()) < 8:
        raise ValueError("Subject too small. Use a closer crop of the complete character.")
    if mask.sum() < .72 * foreground.sum():
        raise ValueError("Several disconnected shapes. Use a single connected character.")
    return mask, method


def _longest(rows):
    spans = _runs(np.array([bool(r) for r in rows]))
    return max(spans, key=lambda pair: pair[1] - pair[0], default=(0, 0))


def biped(mask):
    """Find paired legs, then arms flanking a torso and the neck above them."""
    h, w = mask.shape
    if h < w * .85:
        return None
    rows = [_runs(row, max(2, int(h * .013))) for row in mask]
    center = w / 2
    legs = [len(r) >= 2 and any(a <= center <= b for (_, a), (b, _) in zip(r, r[1:]))
            and i > .35 * h for i, r in enumerate(rows)]
    hip, floor = _longest(legs)
    if floor < .90*h or floor - hip < .13*h:
        return None
    arms = [len(r) == 3 and r[1][0] < center < r[1][1] and i > .16*h
            for i, r in enumerate(rows[:hip])]
    pit, wrist = _longest(arms)
    if wrist - pit < .04*h:
        return None
    # The valley between the head and shoulders is more informative than a
    # fixed ratio for characters with oversized heads.
    widths = np.array([r[-1][1] - r[0][0] if r else 0 for r in rows])
    lo, hi = int(.09*h), pit - max(3, int(.045*h))
    if hi <= lo:
        return None
    candidates = [i for i in range(lo, hi) if widths[i] > 0 and
                  widths[:i].max() > widths[i] * 1.15]
    if not candidates:
        return None
    neck = min(candidates, key=lambda i: widths[i])
    collar = int(neck + .28*(pit-neck))
    y, x = np.indices(mask.shape)
    mid = np.mean([r[1] for r in rows[pit:min(wrist, pit+5)]], axis=0)
    core = np.zeros_like(mask)
    left = np.zeros_like(mask)
    right = np.zeros_like(mask)
    for i, row in enumerate(rows):
        if not row:
            continue
        a, b = mid
        if i < pit:
            # Overlap rounded shoulder caps with the chest during rotations.
            k = np.clip((pit - i) / (pit - collar), 0, 1)
            a += k*(center - a)*.25
            b -= k*(b - center)*.25
        elif len(row) >= 3:
            a, b = row[1][0], row[-2][1]
        elif i >= wrist:
            a, b = 0, w
        if i >= collar:
            left[i, :round(a)] = True
            right[i, round(b):] = True
        pad = max(1, round(.02*h)) if collar <= i < pit else 0
        core[i, max(0, round(a)-pad):min(w, round(b)+pad)] = True
    overlap = max(2, round(.023*h))
    thigh = (y >= hip - 2*overlap) & core
    parts = {
        "head": y <= neck + overlap//2,
        "body": (y >= neck - overlap//2) & (y <= hip + overlap) & (core | (y < collar)),
        "arm.L": right, "arm.R": left,
        "leg.L": thigh & (x >= center), "leg.R": thigh & (x < center),
    }
    result = {}
    for name, region in parts.items():
        spans = max(_components(mask & region), key=lambda g: sum(b - a for _, a, b in g), default=[])
        part = np.zeros_like(mask)
        for i, a, b in spans:
            part[i, a:b] = True
        if part.sum() < 20 or part.any(axis=1).sum() < .08*h:
            return None
        result[name] = part
    return result
