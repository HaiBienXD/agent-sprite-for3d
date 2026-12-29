"""Shared portrait and textile shading for the image-based human builders.

Colors passed to Blender are linear. Packed PNG pigment is sRGB and surface
maps are data. No lighting, object names or character IDs are required.
"""
from math import tau
import re
from zlib import crc32

import bpy
import numpy as np


def controls(settings):
    defaults = dict(iris_color=None, catchlight=1., skin_detail=1., weave=1.)
    if not isinstance(settings, dict) or settings.keys() - defaults.keys():
        raise ValueError("Use surface with iris_color, catchlight, skin_detail and weave")
    opts = {**defaults, **settings}
    color = opts["iris_color"]
    if color is not None and (not isinstance(color, str) or not re.fullmatch("#?[0-9a-fA-F]{6}", color)):
        raise ValueError("Use six sRGB hex digits for surface.iris_color")
    for key in ("catchlight", "skin_detail", "weave"):
        if type(opts[key]) not in (int, float) or not 0 <= opts[key] <= 2:
            raise ValueError(f"Use surface.{key} from 0 to 2")
    return opts


def srgb(linear):
    linear = np.clip(linear, 0, 1)
    return np.where(linear <= .0031308, 12.92*linear, 1.055*linear**(1/2.4)-.055)


def metric(mesh):
    """Measure generated coordinates in metres at rest.

    The default space stretches to each bounding box, which would draw
    coarse pores along the body and dense ones on a small part.
    """
    mesh.use_auto_texspace = False
    mesh.texspace_location = (0., 0., 0.)
    mesh.texspace_size = (.5, .5, .5)


def _set(inputs, key, value, legacy=None):
    socket = inputs.get(key)
    if socket is None and legacy:
        socket = inputs.get(legacy)
    if socket is not None:
        socket.default_value = value


def wet_eye(mat):
    # A second strong, broad coat over a dark pupil washes out the iris.
    inputs = mat.node_tree.nodes["Principled BSDF"].inputs
    inputs["Roughness"].default_value = .115
    _set(inputs, "Specular IOR Level", .05, "Specular")
    _set(inputs, "Coat Weight", .03, "Clearcoat")
    _set(inputs, "Coat Roughness", .065, "Clearcoat Roughness")


def eye(x, y, pigment, opts):
    """Local iris radii, positive Y towards the upper lid. Both eyes share a key."""
    from human_face import _linear, _smooth
    if opts["iris_color"]:
        rgb = bytes.fromhex(opts["iris_color"].lstrip("#"))
        pigment = _linear(np.array(list(rgb))/255.)
    r = np.hypot(x, y)
    a = np.arctan2(y, x)
    # Short inner crypts and longer outer fibres meet at the collarette.
    warp = a+.029*np.sin(10*a+3*r)+.012*np.sin(19*a-5*r)
    rays = .19*np.sin(37*warp+2*r)+.15*np.cos(57*warp-4*r)+.08*np.sin(81*a)
    ring = np.exp(-((r-.52-.04*np.sin(15*a))/.085)**2)
    light = (1+rays+.44*ring)*(.57+1.06*_smooth((.24-y)/.94))
    light *= 1-.94*_smooth((r-.70)/.255)
    dark = np.array([.0025, .0016, .003])
    iris = dark + pigment*(light*_smooth((r-.374)/.049))[..., None]
    white = np.array([.62, .54, .51]) - _smooth((abs(x)-1.)/1.45)[..., None]*[.24,.29,.27]
    color = iris + (white-iris)*_smooth((r-.96)/.074)[..., None]
    shade = .29+.71*_smooth((.47-y-.096*abs(x))/.83)
    color *= shade[..., None]
    # Small painted reflections keep their contrast under flat game lighting.
    key = np.exp(-(((x+.242)/.103)**2+((y-.155)/.081)**2)**1.5)
    pin = np.exp(-((x+.05)**2+(y-.19)**2)/.046**2)
    return color + (opts["catchlight"]*(.93*key+.46*pin))[..., None]


def _texture(mat, label, pixels, y, data=True):
    """Pack a map once. Materials with identical pixels share the image."""
    h, w = pixels.shape[:2]
    rgba = np.full((h, w, 4), 255, np.uint8)
    rgba[:, :, :3] = np.rint(255*pixels.clip(0, 1))
    name = f"{label} {w} {crc32(rgba.tobytes()):08x}.png"
    image = bpy.data.images.get(name)
    if image is None:
        image = bpy.data.images.new(name, w, h, alpha=False)
        if data:
            image.colorspace_settings.name = "Non-Color"
        image.pixels.foreach_set((rgba/255.).astype(np.float32).ravel())
        image.update()
        image.pack()
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.location = (-730, y)
    tex.label, tex.image = label, image
    return tex


def _relief(mat, label, height, roughness):
    """Use the standard glTF tangent normal and green roughness channel."""
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    inputs = nodes["Principled BSDF"].inputs
    active = nodes.active
    dx = np.roll(height, 1, axis=1)-np.roll(height, -1, axis=1)
    dy = np.roll(height, 1, axis=0)-np.roll(height, -1, axis=0)
    normal = np.dstack((dx, dy, np.ones_like(height)))
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    tex = _texture(mat, label, .5+.5*normal, -410)
    relief = nodes.new("ShaderNodeNormalMap")
    relief.location = (-335, -405)
    links.new(tex.outputs[0], relief.inputs["Color"])
    links.new(relief.outputs[0], inputs["Normal"])

    packed = np.ones((*roughness.shape, 3), np.float32)
    packed[:, :, 1] = roughness
    packed[:, :, 2] = 0
    tex = _texture(mat, "Roughness", packed, -55)
    split = nodes.new("ShaderNodeSeparateColor" if hasattr(bpy.types, "ShaderNodeSeparateColor")
                      else "ShaderNodeSeparateRGB")
    split.location = (-335, -55)
    links.new(tex.outputs[0], split.inputs[0])
    links.new(split.outputs[1], inputs["Roughness"])
    nodes.active = active


def _grain(mat, strength, scale):
    """Rest-space grain for surfaces without a usable UV unwrap, including hands.

    Scale counts features per metre once the mesh has passed through metric.
    """
    if not strength:
        return
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    active = nodes.active
    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-710, -105)
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 2.
    bump = nodes.new("ShaderNodeBump")
    bump.location = (-355, -105)
    bump.inputs["Strength"].default_value = .27*strength
    bump.inputs["Distance"].default_value = .000105
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs[0], nodes["Principled BSDF"].inputs["Normal"])
    nodes.active = active


def skin(mat, opts, unit, rough=.52, mapped=False):
    inputs = mat.node_tree.nodes["Principled BSDF"].inputs
    strength = opts["skin_detail"]
    inputs["Roughness"].default_value = rough
    _set(inputs, "Sheen Weight", 0., "Sheen")
    _set(inputs, "Specular IOR Level", .31, "Specular")
    _set(inputs, "Subsurface Weight", .125*strength, "Subsurface")
    radius = np.array([1., .45, .26])
    scale = .072*unit
    if "Subsurface Scale" in inputs:
        inputs["Subsurface Scale"].default_value = scale
    else:
        radius *= scale
    _set(inputs, "Subsurface Radius", tuple(radius))
    if not mapped:
        _grain(mat, strength, 850)
    return mat


def _zones(uv, local, mouth):
    """Splat soft facial regions into the actual atlas, including UV seams.

    Heights follow the measured distance from the eyes down to the lip line.
    """
    x, y, z = local.T  # eye midpoint as origin, eye half-spacing as unit
    a, t = abs(x), -z
    def bell(u, v, w, h):
        return np.exp(-((a-u)/w)**2-((t-v)/h)**2)
    cheek = bell(1.32, .42*mouth, .60, .50)
    nose = bell(0, .52*mouth, .36, .29)
    lip = bell(0, mouth, .59, .235)
    socket = bell(1., .035, .61, .235)
    shine = .13*bell(0, .25*mouth, .33, .74)+.14*nose+.25*lip+.062*cheek
    shine += .075*bell(0, -1.1, .85, .52)
    warmth = cheek+.65*nose+.7*lip+.35*socket
    front = np.clip((.32-y)/.43, 0, 1)
    size = 384
    grid = np.zeros((size, size, 4), np.float32)
    u, v = (uv*size).astype(int).clip(0, size-1).T
    np.add.at(grid, (v, u), np.column_stack((front*warmth, front*shine, front*socket,
                                            np.ones_like(x))))
    # Repeated small box filters approximate a Gaussian. Normalize by sample
    # density so areas with dense edge loops do not become disproportionately red.
    for _ in range(3):
        for axis in (0, 1):
            grid = sum(np.roll(grid, k, axis=axis) for k in range(-3, 4))/7
    return grid[:, :, :3]/np.maximum(grid[:, :, 3:], .003)


def _sample(grid, width, height, start=0, stop=None):
    """Bilinear enlargement of the low-frequency zones."""
    def axis(n, size):
        x = ((np.arange(n, dtype=np.float32)+.5)*size/n-.5).clip(0, size-1)
        lo = x.astype(np.int32)
        return lo, np.minimum(lo+1, size-1), (x-lo).astype(np.float32)
    a, b, f = axis(width, grid.shape[1])
    row = grid[:, a]*(1-f[:, None])+grid[:, b]*f[:, None]
    a, b, f = axis(height, grid.shape[0])
    a, b, f = (array[start:stop] for array in (a, b, f))
    return row[a]*(1-f[:, None, None])+row[b]*f[:, None, None]


def _pores(rng, size):
    """Fine pores over a slower unevenness, seamless and close to unit scale."""
    fine, soft = rng.standard_normal((2, size, size), dtype=np.float32)
    for _ in range(2):
        for axis in (0, 1):
            soft = (np.roll(soft, 1, axis=axis)+soft+np.roll(soft, -1, axis=axis))/3
    return .55*fine + .75*soft/soft.std()


def complexion(mat, opts, unit, uv, local, mouth):
    """Bake pores, blush and a softer lip highlight into the fitted UV space."""
    node = mat.node_tree.nodes.active
    strength = opts["skin_detail"]
    mapped = strength > 0 and getattr(node, "image", None) is not None
    skin(mat, opts, unit, mapped=mapped)
    if not mapped:
        return
    w, h = node.image.size
    # Work only on the character's packed copy. Never overwrite a fitter tile.
    pixels = np.empty((h, w, 4), np.float32)
    node.image.pixels.foreach_get(pixels.ravel())
    rng = np.random.default_rng(718)
    zones = _zones(uv, local, mouth)
    # Blood under the skin varies over a few millimetres, beyond any one zone.
    zones = np.dstack((zones, _pores(rng, len(zones))))
    for start in range(0, h, 256):
        stop = min(start+256, h)
        warmth, _, socket, blood = np.moveaxis(_sample(zones, w, h, start, stop), 2, 0)
        rgb = pixels[start:stop, :, :3]
        # Scale existing pigment instead of applying a fixed skin tone.
        grain = rng.standard_normal(warmth.shape, dtype=np.float32)*.017
        rgb *= 1+strength*(warmth[..., None]*np.array([.020,-.100,-.074], np.float32)
                           + blood[..., None]*np.array([.006,-.017,-.014], np.float32)
                           + (grain-.094*socket)[..., None])
    node.image.pixels.foreach_set(pixels.clip(0, 1).ravel())
    node.image.update()
    node.image.pack()
    dim = min(max(w, h), 1024)
    shine = _sample(zones, dim, dim)[:, :, 1]
    pores = _pores(rng, dim)
    _relief(mat, "Pores", -.046*strength*np.maximum(pores, -.5),
            np.clip(.555+strength*(.043*pores-shine), .235, .72))


def cloth(mat, opts, relief=None):
    """Layer grazing sheen over cloth. Leave armor and leather untouched."""
    inputs = mat.node_tree.nodes["Principled BSDF"].inputs
    amount = opts["weave"]
    inputs["Metallic"].default_value = 0.
    _set(inputs, "Specular IOR Level", .29, "Specular")
    _set(inputs, "Sheen Weight", .20*amount, "Sheen")
    _set(inputs, "Sheen Roughness", .52)
    tint = inputs.get("Sheen Tint")
    if tint is not None and tint.type == "RGBA":
        # A white sheen lays gray dust over a deep dye under flat light.
        dye = np.array(mat.diffuse_color[:3])
        tint.default_value = (*(.25+.75*dye/max(.02, dye.max())), 1)
    _set(inputs, "Anisotropic IOR Level", .32*amount, "Anisotropic")
    if relief is None:
        _grain(mat, amount, 700)
    elif amount:
        # Periodic twill with alternating strands crossing under the motif.
        size = relief.shape[0]
        y, x = np.mgrid[:size, :size].astype(np.float32)*(tau/size)
        warp = np.cos(97*x+.42*np.sin(3*y))
        weft = np.cos(83*y+.25*np.sin(4*x))
        top = .5+.47*np.cos(24*x-21*y)
        yarn = top*warp+(1-top)*weft
        height = amount*(.088*yarn+.17*relief)
        roughness = .495-amount*(.091*relief+.038*yarn+.039*(top-.5))
        _relief(mat, "Twill", height, roughness.clip(.28, .66))
    return mat


def _dye(mat, linear):
    nodes = mat.node_tree.nodes
    swatch = _texture(mat, "Pattern", srgb(linear), 305, data=False)
    mat.node_tree.links.new(swatch.outputs[0], nodes["Principled BSDF"].inputs["Base Color"])
    nodes.active = swatch


def textile(mat, linear, relief, opts):
    """Pack the pigment separately so the original dye survives flat lighting."""
    _dye(mat, linear)
    return cloth(mat, opts, relief)


def crystal(mat, base, tip):
    """Tint a polished petal from its root to its tip, with fine veins.

    Across runs from 0 to 1 over the petal and the second UV axis follows it.
    """
    h, w = 256, 128
    v, u = np.mgrid[:h, :w].astype(np.float32)
    v, u = v/(h-1), abs(2*u/(w-1)-1)
    blend = (v**1.25*(.80+.20*u)+.10*u*u).clip(0, 1)[..., None]
    base, tip = np.asarray(base), np.asarray(tip)
    vein = np.exp(-((np.sin(_veins(v, u)))/.16)**2)*(1-v)**.4*(1-.55*u)
    ridge = np.exp(-(u/.055)**2)
    color = (base*(1-blend)+tip*blend)*(1+.16*vein+.22*ridge)[..., None]
    _dye(mat, color)
    _relief(mat, "Veins", 1.2*vein+.6*ridge, (.17+.10*vein).clip(.1, .4))
    inputs = mat.node_tree.nodes["Principled BSDF"].inputs
    _set(inputs, "Coat Weight", .55, "Clearcoat")
    _set(inputs, "Coat Roughness", .07, "Clearcoat Roughness")
    return mat


def _veins(v, u):
    """Phase of the side veins, which leave the midrib and bend to the tip."""
    return np.pi*(9*v-3.4*u**.8)


def stitch(rings, across):
    """Run UVs along a strand in rest space, so stitches keep one pitch.

    Across gives the lateral position of each ring sample from 0 to 1.
    """
    rows, run, last = [], 0., None
    for ring in rings:
        center = np.mean([p for p, _, _ in ring], axis=0)
        if last is not None:
            run += float(np.linalg.norm(center-last))
        last = center
        rows.append([(p, w, (u, run/.0076)) for (p, w, _), u in zip(ring, across)])
    return rows


def floss(mat, sewn=False, metal=.49):
    """A spun metal thread has a softer highlight than a polished clasp.

    Sewn strands need UVs from stitch. They carry their own stitch maps, which
    also reach glTF. Plain cords stay free of textures.
    """
    inputs = mat.node_tree.nodes["Principled BSDF"].inputs
    # Fibres scatter what polished gold would mirror. Deepen the dye to match.
    dye = .86*np.array(inputs["Base Color"].default_value[:3])**1.28
    mat.diffuse_color = (*dye, 1)
    inputs["Base Color"].default_value = mat.diffuse_color
    inputs["Metallic"].default_value *= metal
    inputs["Roughness"].default_value = .435
    _set(inputs, "Sheen Weight", .07, "Sheen")
    _set(inputs, "Anisotropic IOR Level", .46, "Anisotropic")
    if not sewn:
        _grain(mat, 1., 950)
        return mat
    size, count = 128, 8
    y, x = np.mgrid[:size, :size]/size
    phase = count*y + x
    pull = np.random.default_rng(43).random(count)[np.floor(phase).astype(int) % count]
    loft = np.sqrt(1-(2*(phase % 1)-1)**2)*(.72+.28*pull)
    _dye(mat, (.46+.66*loft)[..., None]*dye)
    _relief(mat, "Stitch", loft, .53-.15*loft)
    return mat
