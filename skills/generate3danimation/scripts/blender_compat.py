"""Select export features from the running Blender glTF add-on."""


def _gltf_options(properties):
    # Never fall back to exporting the whole scene if selection isn't supported.
    required = {"filepath", "export_format", "use_selection", "export_animations", "export_skins"}
    missing = required.difference(properties.keys())
    if missing:
        raise RuntimeError(f"The glTF exporter lacks required options: {', '.join(sorted(missing))}")

    options = dict(export_format="GLB", use_selection=True, export_skins=True,
                   export_animations=True, export_anim_single_armature=False,
                   export_force_sampling=True, export_anim_slide_to_zero=True,
                   export_frame_range=False, export_yup=True, export_cameras=False,
                   export_lights=False, export_morph_animation=False)
    if "export_animation_mode" in properties:
        options["export_animation_mode"] = "ACTIONS"
    elif "export_nla_strips" in properties:
        options["export_nla_strips"] = True
    else:
        raise RuntimeError("The glTF exporter cannot export separate skeletal actions")
    return {key: value for key, value in options.items() if key in properties}


def export_selected(path):
    """Write one GLB with the selected rig, skinned meshes and staged actions."""
    import bpy

    exporter = bpy.ops.export_scene.gltf
    try:
        properties = exporter.get_rna_type().properties
    except (AttributeError, KeyError, RuntimeError) as exc:
        raise RuntimeError("This Blender build needs the glTF 2.0 exporter") from exc
    result = exporter(filepath=str(path), **_gltf_options(properties))
    if "FINISHED" not in result or not path.is_file():
        raise RuntimeError("Blender did not write the requested GLB")
