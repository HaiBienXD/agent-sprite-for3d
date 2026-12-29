"""Render individual tapered hair curves from the actual skinned comb.

The modifier reads guide columns after armature deformation. It uses
the same mesh the artist edits, with no cache or separate scalp to rebind.
The mesh alone remains a complete portable hair asset for glTF.
"""
import bpy
import numpy as np


def _guides(mesh, grids):
    # Mark lengthwise edges, skip cap faces and the existing single flyaways.
    # At each point record the adjacent column to sample on the posed mesh.
    n = len(mesh.vertices)
    edges = np.empty((len(mesh.edges), 2), dtype=np.int32)
    mesh.edges.foreach_get("vertices", edges.ravel())
    following = np.full(n, -1, dtype=np.int32)
    across = np.arange(n, dtype=np.int32)
    arch = np.zeros(n, dtype=np.float32)
    for start, rows, cols in grids:
        ids = np.arange(start, start+rows*cols).reshape(rows, cols)
        following[ids[:-1]] = ids[1:]
        across[ids] = np.roll(ids, -1, axis=1)
        arch[ids] = np.sin(np.linspace(0., np.pi, rows)[:, None])**.61
    i, j = edges.T
    guides = (following[i] == j) | (following[j] == i)
    for name, kind, domain, values in (("along", "BOOLEAN", "EDGE", guides),
                                       ("across", "INT", "POINT", across),
                                       ("arch", "FLOAT", "POINT", arch)):
        mesh.attributes.new(name, kind, domain).data.foreach_set("value", values)


def _pigment(rgb):
    mat = bpy.data.materials.new("Fine hair")
    mat.diffuse_color = (*rgb, 1.)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.remove(nodes["Principled BSDF"])
    strand = nodes.new("ShaderNodeHairInfo")
    strand.location = (-690, 240)
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (-465, 250)
    links.new(strand.outputs["Random"], ramp.inputs[0])
    a, b = ramp.color_ramp.elements
    a.color = (*(rgb*.31), 1.)
    b.color = (*np.minimum(rgb*1.48, .98), 1.)
    tint = nodes.new("ShaderNodeMapRange")
    tint.location = (-420, -90)
    links.new(strand.outputs["Intercept"], tint.inputs["Value"])
    tint.inputs["From Max"].default_value = .38
    tint.inputs["To Min"].default_value = .49
    mix = nodes.new("ShaderNodeMixRGB")
    mix.location = (-160, 230)
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1.
    links.new(ramp.outputs[0], mix.inputs[1])
    links.new(tint.outputs[0], mix.inputs[2])
    bsdf = nodes.new("ShaderNodeBsdfHairPrincipled")
    bsdf.location = (50, 260)
    bsdf.parametrization = "COLOR"
    bsdf.inputs["Roughness"].default_value = .34
    bsdf.inputs["Radial Roughness"].default_value = .42
    bsdf.inputs["Random Roughness"].default_value = .22
    links.new(mix.outputs[0], bsdf.inputs["Color"])
    output = nodes["Material Output"]
    output.location = (340, 230)
    links.new(bsdf.outputs[0], output.inputs["Surface"])
    return mat


def comb(obj, grids, rgb, unit, count, seed):
    _guides(obj.data, grids)
    group = bpy.data.node_groups.new("Comb • "+obj.data.name, "GeometryNodeTree")
    interface = group.interface.new_socket
    interface(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    density = interface(name="Strands per guide", in_out="INPUT", socket_type="NodeSocketInt")
    density.min_value, density.max_value, density.default_value = 0, 48, count
    thickness = interface(name="Radius", in_out="INPUT", socket_type="NodeSocketFloat")
    thickness.min_value, thickness.max_value, thickness.default_value = .1, 3., 1.
    interface(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    fibers = bpy.data.objects.new("Strands", bpy.data.hair_curves.new("Strands"))
    bpy.context.scene.collection.objects.link(fibers)
    fibers.parent = obj
    mod = fibers.modifiers.new("Individual strands", "NODES")
    mod.node_group = group

    def node(kind, x, y, **attributes):
        item = group.nodes.new(kind)
        item.location = (x*205, y)
        for key, value in attributes.items():
            setattr(item, key, value)
        return item

    def wire(src, dest, port=0):
        if isinstance(src, bpy.types.NodeSocket):
            group.links.new(src, dest.inputs[port])
        else:
            dest.inputs[port].default_value = src

    def attr(name, kind, x, y):
        item = node("GeometryNodeInputNamedAttribute", x, y, data_type=kind)
        wire(name, item, "Name")
        return item.outputs[0]

    def store(geo, field, name, x, domain="POINT"):
        item = node("GeometryNodeStoreNamedAttribute", x, 250,
                    data_type="FLOAT_VECTOR", domain=domain, label=name)
        wire(geo, item)
        wire(name, item, "Name")
        wire(field, item, "Value")
        return item.outputs[0]

    def math(op, a, b, x, y, c=None):
        item = node("ShaderNodeMath", x, y, operation=op)
        wire(a, item)
        wire(b, item, 1)
        if c is not None:
            wire(c, item, 2)
        return item.outputs[0]

    def vector(op, a, b, x, y):
        item = node("ShaderNodeVectorMath", x, y, operation=op)
        wire(a, item)
        wire(b, item, "Scale" if op == "SCALE" else 1)
        return item.outputs[0]

    inputs = node("NodeGroupInput", 0, 250).outputs
    source = node("GeometryNodeObjectInfo", 0, 620)
    wire(obj, source, "Object")
    mesh = source.outputs["Geometry"]
    position = node("GeometryNodeInputPosition", 1, -320).outputs[0]
    sample = node("GeometryNodeSampleIndex", 2, -60, data_type="FLOAT_VECTOR")
    wire(mesh, sample)
    wire(position, sample, "Value")
    wire(attr("across", "INT", 1, -70), sample, "Index")
    offset = vector("SUBTRACT", sample.outputs[0], position, 3, -60)
    geo = store(mesh, offset, "Step", 4)
    normal = node("GeometryNodeInputNormal", 4, -70).outputs[0]
    geo = store(geo, normal, "Outward", 5)
    lines = node("GeometryNodeMeshToCurve", 6, 250)
    wire(geo, lines)
    wire(attr("along", "BOOLEAN", 5, -90), lines, "Selection")
    copies = node("GeometryNodeDuplicateElements", 7, 250, domain="SPLINE")
    wire(lines.outputs[0], copies)
    # A lighter live preview keeps posing and animation playback responsive.
    scale = node("GeometryNodeSwitch", 5, 540, input_type="INT")
    wire(node("GeometryNodeIsViewport", 4, 590).outputs[0], scale, "Switch")
    wire(inputs["Strands per guide"], scale, "False")
    wire(math("MINIMUM", inputs["Strands per guide"], 2, 4, 840), scale, "True")
    wire(scale.outputs[0], copies, "Amount")
    # Store the random sample on CURVE so every point of a strand shares
    # its lateral position, its distance from the guide and its radius.
    random = node("FunctionNodeRandomValue", 7, -70, data_type="FLOAT_VECTOR")
    wire(node("GeometryNodeInputIndex", 6, -245).outputs[0], random, "ID")
    wire(seed, random, "Seed")
    geo = store(copies.outputs[0], random.outputs[0], "Variation", 8, "CURVE")
    xyz = node("ShaderNodeSeparateXYZ", 9, -365)
    wire(attr("Variation", "FLOAT_VECTOR", 8, -450), xyz)
    s, h, w = xyz.outputs
    arch = attr("arch", "FLOAT", 10, -750)
    # A few loose arcs above denser, close-fitting layers. The ends
    # converge to the comb again at both the hairline and the tie.
    lift = math("POWER", h, 5.0, 10, -350)
    lift = math("MULTIPLY_ADD", lift, unit*.154, 11, -350, unit*.007)
    lift = math("MULTIPLY", lift, arch, 12, -350)
    # Stagger the arcs. A few wisps cross the next guide and return.
    phase = math("MULTIPLY", s, 12.56, 9, -1020)
    phase = math("MULTIPLY_ADD", arch, 7.5, 10, -1020, phase)
    drift = math("SINE", phase, 0., 11, -1020)
    drift = math("MULTIPLY", drift, arch, 12, -1020)
    lift = math("MULTIPLY_ADD", math("MULTIPLY", lift, .39, 13, -355),
                drift, 14, -390, lift)
    cross = math("MULTIPLY_ADD", drift, .30, 10, 5, s)
    along = vector("SCALE", attr("Step", "FLOAT_VECTOR", 11, -20), cross, 12, 80)
    outward = vector("SCALE", attr("Outward", "FLOAT_VECTOR", 12, -90), lift, 13, -80)
    move = node("GeometryNodeSetPosition", 15, 250)
    wire(geo, move)
    wire(vector("ADD", along, outward, 14, -50), move, "Offset")
    spline = node("GeometryNodeCurveSplineType", 16, 250, spline_type="CATMULL_ROM")
    wire(move.outputs[0], spline)
    resolution = node("GeometryNodeSetSplineResolution", 17, 250)
    wire(spline.outputs[0], resolution)
    wire(2, resolution, "Resolution")
    width = math("MULTIPLY_ADD", w, unit*.0014, 13, -710, unit*.00136)
    width = math("MULTIPLY", width, inputs["Radius"], 14, -710)
    taper = math("MULTIPLY_ADD", arch, .92, 14, -430, .08)
    radius = node("GeometryNodeSetCurveRadius", 18, 250)
    wire(resolution.outputs[0], radius)
    wire(math("MULTIPLY", width, taper, 16, -250), radius, "Radius")
    material = node("GeometryNodeSetMaterial", 19, 250)
    wire(radius.outputs[0], material)
    wire(_pigment(rgb), material, "Material")
    wire(material.outputs[0], node("NodeGroupOutput", 20, 250))
    fibers["strand_count_at_build"] = sum(n for _, _, n in grids)*count
