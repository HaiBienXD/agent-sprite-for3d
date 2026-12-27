"""Build closed, rounded, UV-mapped solids from the visible contours of a drawing."""
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler

from silhouette import biped, extract


def _join_corners(mask):
    """A diagonal point contact would give a wall edge four adjacent faces."""
    mask = mask.copy()
    a, b, c, d = mask[:-1, :-1], mask[:-1, 1:], mask[1:, :-1], mask[1:, 1:]
    while True:
        down = a & d & ~b & ~c
        up = b & c & ~a & ~d
        if not (down.any() or up.any()):
            return mask
        b[down] = True
        a[up] = True


def _dome(mask):
    """Solve the discrete Poisson equation for squared depth on the silhouette.

    A disk yields a hemisphere. Solving on progressively finer grids lets thin
    ears, limbs and wide bellies acquire different local radii without a template.
    """
    if min(mask.shape) > 12:
        coarse = _dome(mask[::2, ::2])
        values = 4 * coarse.repeat(2, axis=0).repeat(2, axis=1)[:mask.shape[0], :mask.shape[1]]
        values *= mask
    else:
        values = np.zeros(mask.shape, dtype=np.float32)
    for _ in range(42):
        field = np.pad(values, 1)
        neighbors = field[:-2, 1:-1] + field[2:, 1:-1] + field[1:-1, :-2] + field[1:-1, 2:]
        values = mask * (1 + neighbors * .25)
    return values


def _shell(region, kind, depth):
    """Return vertices in grid units, their source pixels, and outward quads."""
    rows, cols = np.nonzero(region)
    covered = np.zeros(np.add(region.shape, 1), dtype=np.int32)
    for j, i in ((0, 0), (0, 1), (1, 1), (1, 0)):
        covered[rows+j, cols+i] += 1
    y, x = np.nonzero(covered)
    n = len(x)
    ids = np.zeros(covered.shape, dtype=int)
    ids[y, x] = np.arange(n)
    quads = np.column_stack([ids[rows+j, cols+i] for j, i in ((1, 0), (1, 1), (0, 1), (0, 0))])
    walls = []
    padded = np.pad(region, 1)
    for side, (j, i) in enumerate(((1, 0), (0, 1), (-1, 0), (0, -1))):
        a, b = quads[~padded[rows+1+j, cols+1+i]][:, [side, (side+1) % 4]].T
        walls.append(np.column_stack((b, a, a+n, b+n)))
    faces = np.vstack((quads, n + quads[:, ::-1], *walls))
    radius = np.sqrt(_dome(covered == 4)[y, x] + .45)
    radius *= depth * {"head": .92, "body": .71}.get(kind, .79)
    bias = np.zeros_like(radius)
    if kind.startswith("leg"):
        # The toe box extends forward while the ankle stays under the knee.
        toe = np.clip(((y - y.min()) / np.ptp(y) - .72) / .22, 0, 1)
        bias -= toe * radius * .55
        radius *= 1 + toe * .32
    front = np.column_stack((x, bias - radius, -y))
    back = np.column_stack((x, bias + radius, -y))
    points = np.vstack((front, back))
    # Relax both sides together at the rim to round over the contour.
    starts = faces.ravel()
    ends = np.roll(faces, -1, axis=1).ravel()
    degree = np.bincount(starts)
    for _ in range(7):
        mean = np.column_stack([np.bincount(starts, weights=p[ends]) / degree for p in points.T])
        points = .34 * points + .66 * mean

    # Relax texture coordinates inwards at the rim. Front and back use
    # separate materials, so no UV interpolation crosses the silhouette.
    source = np.column_stack((x, y)).astype(float)
    for _ in range(21):
        for v in source.T:
            v[:] = .22*v + .78*np.bincount(starts, weights=v[ends % n])[:n] / degree[:n]
    # Blend through the rim in depth, avoiding a hard seam at the visible edge.
    fade = np.clip((back[:, 1] - front[:, 1]) / (13 * depth), 0, 1)
    return points, np.vstack((source, source)), faces, len(quads), np.r_[np.zeros(n), fade]


def _rear_colors(region, kind, rgb, coords, rim, fade):
    # Pick the most common local color instead of mirroring eyes, symbols or
    # text. Rounded heads use one continuous color across the rear hemisphere.
    rows, cols = np.nonzero(region)
    swatches = rgb[rows, cols]
    labels = np.floor(swatches.clip(0, 1) * 6).astype(int) @ [49, 7, 1]
    def dominant(selection):
        label = np.bincount(labels[selection]).argmax()
        return np.median(swatches[selection & (labels == label)], axis=0)
    palette = np.zeros((len(region), 3))
    if kind == "head":
        palette[:] = dominant(np.ones(len(rows), bool))
    else:
        for y in range(rows.min(), rows.max()+1):
            band = abs(rows-y) <= 2
            if band.any():
                palette[y] = dominant(band)
    values = palette[coords[:, 1].astype(int).clip(0, len(region)-1)]
    values = rim + (values - rim) * fade[:, None]
    # File-backed byte images report sRGB values. Blender's float colors
    # and glTF COLOR_0 use linear channels.
    return np.where(values <= .04045, values / 12.92, ((values + .055) / 1.055) ** 2.4)


def _back_material():
    material = bpy.data.materials.new("Inferred back")
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = .72
    color = material.node_tree.nodes.new("ShaderNodeVertexColor")
    color.layer_name = "Rear"
    color.location = (-480, 270)
    material.node_tree.links.new(color.outputs["Color"], shader.inputs["Base Color"])
    return material


def _material(image):
    material = bpy.data.materials.new("Character colors")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = image
    texture.location = (-480, 270)
    shader = nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = .72
    material.node_tree.links.new(texture.outputs["Color"], shader.inputs["Base Color"])
    nodes.active = texture
    return material


def make(path: Path, style, depth, *, resolution=180, reference="reference", wrap_cloth=False):
    if not path.is_file():
        raise FileNotFoundError(path)
    image = bpy.data.images.load(str(path), check_existing=False)
    w, h = image.size
    if not w or not h:
        raise ValueError("Blender could not read this image. Try PNG or JPEG.")
    pixels = np.empty((h, w, 4), np.float32)
    image.pixels.foreach_get(pixels.ravel())
    subject, method = extract(pixels[::-1])
    y, x = np.nonzero(subject)
    first = np.array([x.min(), y.min()])
    extent = np.array([np.ptp(x) + 1, np.ptp(y) + 1])
    # Limit topology independently of texture resolution.
    width, height = np.maximum(8, np.rint(resolution * extent / extent.max()).astype(int))
    step = extent / [width, height]
    sx = np.floor(first[0] + (np.arange(width)+.5)*step[0]).astype(int)
    sy = np.floor(first[1] + (np.arange(height)+.5)*step[1]).astype(int)
    mask = _join_corners(subject[np.ix_(sy, sx)])
    if not mask.any():
        raise ValueError("No solid area at mesh resolution. Thicken the character silhouette.")
    parts = biped(mask) if style != "free" else None
    if style == "biped" and not parts:
        raise ValueError("Cannot separate limbs. Use a front A-pose with clear gaps or select --shape free.")
    if not parts:
        parts = {"silhouette": mask}
    vertices, faces, uvs, groups, bounds = [], [], [], {}, {}
    rgb = pixels[::-1][np.ix_(sy, sx)][:, :, :3]
    colors, materials = [], []
    for name, region in parts.items():
        region = _join_corners(region)
        points, coords, polygons, count, fade = _shell(region, name, depth)
        tx, ty = (first + coords * step).astype(int).T
        rim = pixels[::-1][ty.clip(0, h-1), tx.clip(0, w-1), :3]
        colors.append(_rear_colors(region, name, rgb, coords, rim, fade))
        # Carry painted fabric around the sleeves, torso and boots during
        # turns. Keep the back of the head free of mirrored facial features.
        wrap = wrap_cloth and name not in ("head", "silhouette")
        materials.extend([0]*count + [0 if wrap else 1]*(len(polygons)-count))
        points += [-width/2, 0, height]
        points *= 2 / max(width, height)
        if len(parts) > 1:
            points *= max(width, height) / height
        lo, hi = points.min(axis=0), points.max(axis=0)
        bounds[name] = tuple(map(float, (lo[0], hi[0], lo[2], hi[2])))
        groups[name] = list(range(len(vertices), len(vertices)+len(points)))
        faces.extend((polygons + len(vertices)).tolist())
        vertices.extend(points.tolist())
        uv = (first + coords*step) / [w, h]
        uv[:, 1] = 1 - uv[:, 1]
        uvs.append(uv.astype(np.float32))

    mesh = bpy.data.meshes.new("Surface")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
    mesh.uv_layers.new(name="Reference").data.foreach_set("uv", np.vstack(uvs)[np.ravel(faces)].ravel())
    obj = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    if len(parts) > 1:
        for name, indices in groups.items():
            obj.vertex_groups.new(name=name).add(indices, 1, "REPLACE")
    # Pack under a relative name. Blender can retain the old absolute path
    # in the unused tail of its fixed-size string buffer.
    image.filepath_raw = " " * len(image.filepath_raw.encode())
    image.filepath_raw = "//" + reference + path.suffix.lower()
    data = path.read_bytes()
    image.pack(data=data, data_len=len(data))
    mesh.materials.append(_material(image))
    mesh.materials.append(_back_material())
    mesh.polygons.foreach_set("material_index", materials)
    rear = mesh.color_attributes.new(name="Rear", type="FLOAT_COLOR", domain="CORNER")
    rgba = np.ones((len(faces), 4, 4), dtype=np.float32)
    rgba[:, :, :3] = np.vstack(colors)[faces]
    rgba[np.array(materials) == 0] = 1
    rear.data.foreach_set("color", rgba.ravel())
    bpy.context.scene.view_settings.view_transform = "Standard"
    bpy.context.scene.view_settings.exposure = -.85
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "FILE_BROWSER" and area.spaces.active.params:
                params = area.spaces.active.params
                params.directory = b" " * len(params.directory)
                params.directory = b"//"
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.shading.color_type = "TEXTURE"
            space.overlay.show_outline_selected = False
            view = space.region_3d
            view.view_perspective = "ORTHO"
            view.view_location = (0, 0, height / max(width, height))
            view.view_rotation = Euler((1.49, 0, .26)).to_quaternion()
            view.view_distance = 2.45
    return obj, bounds, {"image_size": [w, h], "separation": method, "parts": list(parts),
                         "depth": depth, "vertices": len(vertices)}
