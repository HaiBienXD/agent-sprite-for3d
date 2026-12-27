"""Render a transparent studio preview in a disposable Blender session."""
from math import radians
from pathlib import Path

import bpy
import numpy as np  # Bundled with Blender.
from mathutils import Euler, Vector


def _bounds(scene, frames, rotation):
    # Use posed vertices in camera axes. Fitting once keeps the camera fixed even
    # when the feet leave the ground or the character crosses the frame.
    low, high = np.full(3, np.inf), np.full(3, -np.inf)
    view = rotation.to_matrix().transposed().to_4x4()
    for frame in frames:
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        for item in graph.object_instances:
            obj = item.object
            if obj.type != "MESH" or obj.hide_render or not item.show_self:
                continue
            vertices = obj.data.vertices
            if not vertices:
                continue
            points = np.empty((len(vertices), 3), dtype=np.float32)
            vertices.foreach_get("co", points.ravel())
            matrix = np.asarray(view @ item.matrix_world)
            projected = points @ matrix[:3, :3].T + matrix[:3, 3]
            low = np.minimum(low, projected.min(axis=0))
            high = np.maximum(high, projected.max(axis=0))
    if not np.isfinite([low, high]).all() or max((high - low)[:2]) <= 0:
        raise ValueError("Preview needs a visible mesh with finite dimensions")
    return rotation.to_matrix() @ Vector((low + high) / 2), high - low


def _studio(scene, center, rotation, extent):
    scale = max(extent)

    def place(data, offset):
        obj = bpy.data.objects.new(data.name, data)
        scene.collection.objects.link(obj)
        obj.location = center + rotation.to_matrix() @ Vector(offset) * scale
        obj.rotation_euler = (center - obj.location).to_track_quat("-Z", "Y").to_euler()
        return obj

    camera = bpy.data.cameras.new("Preview")
    camera.type = "ORTHO"
    camera.ortho_scale = max(extent[:2]) * 1.15
    camera.clip_start, camera.clip_end = 0.01 * scale, 8 * scale
    scene.camera = place(camera, (0, 0, 3))
    scene.camera.rotation_euler = rotation

    for obj in scene.objects:
        if obj.type == "LIGHT":
            obj.hide_render = True
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.color = (0.22, 0.25, 0.32)
    for name, offset, color, watts, width in (
        ("Key", (-1.1, 1.4, 1.6), (1.0, 0.84, 0.66), 155, 1.4),
        ("Fill", (1.2, 0.2, 1.1), (0.55, 0.76, 1.0), 55, 1.5),
        ("Rim", (0.6, 1.1, -1.0), (0.76, 0.9, 1.0), 160, 0.9),
    ):
        light = bpy.data.lights.new(name, "AREA")
        light.color, light.energy, light.size = color, watts * scale**2, width * scale
        place(light, offset)


def render_frames(directory: Path, frames: list[int], size: int, azimuth: float = 30.0,
                  elevation: float = 12.0) -> list[Path]:
    """Render in list order, numbering from 1. Call after saving and exporting.

    The camera faces the subject from -Y at zero degrees. Positive azimuth
    moves it toward +X. Studio, camera and render changes remain in memory.
    """
    if not frames or size < 4:
        raise ValueError("Specify at least one frame and a size of at least 4 px")
    scene = bpy.context.scene
    rotation = Euler((radians(90 - elevation), 0, radians(azimuth)))
    center, extent = _bounds(scene, frames, rotation)
    _studio(scene, center, rotation, extent)
    for marker in scene.timeline_markers:
        marker.camera = None

    render = scene.render
    render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8
    scene.cycles.use_denoising = True
    if scene.view_settings.view_transform == "AgX" and scene.view_settings.look == "None":
        scene.view_settings.look = "AgX - Medium High Contrast"
    render.use_compositing = render.use_sequencer = render.use_motion_blur = False
    render.use_border = render.use_stamp = False
    render.resolution_x = render.resolution_y = size
    render.resolution_percentage = 100
    render.pixel_aspect_x = render.pixel_aspect_y = 1
    render.film_transparent = True
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGBA"
    render.image_settings.color_depth = "8"

    directory.mkdir(parents=True, exist_ok=True)
    paths = []
    for index, frame in enumerate(frames, 1):
        scene.frame_set(frame)
        path = directory / f"frame_{index:04d}.png"
        render.filepath = str(path.resolve())
        if "FINISHED" not in bpy.ops.render.render(write_still=True) or not path.is_file():
            raise RuntimeError(f"Failed to render frame {frame} to {path}")
        paths.append(path)
    return paths
