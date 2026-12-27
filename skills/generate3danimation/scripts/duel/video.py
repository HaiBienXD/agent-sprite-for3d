"""Render the duel as a 1080p film with synchronized sound effects."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def _ffmpeg():
    binary = os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg")
    if not binary:
        try:
            from imageio_ffmpeg import get_ffmpeg_exe
            binary = get_ffmpeg_exe()
        except (ImportError, RuntimeError):
            pass
    if not binary or not shutil.which(binary):
        raise FileNotFoundError("Install FFmpeg or set FFMPEG_BIN to its executable for --video.")
    # Check the encoders before spending time on a full Cycles render.
    check = subprocess.run([binary, "-hide_banner", "-encoders"], capture_output=True)
    if check.returncode or not {b"libx264", b"aac"} <= set(check.stdout.split()):
        raise RuntimeError("Set FFMPEG_BIN to an FFmpeg build with libx264 and AAC encoding.")
    return binary


def _device(context):
    prefs = context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            if any(d.type == backend for d in prefs.devices):
                for device in prefs.devices:
                    device.use = device.type == backend
                return backend
        except (AttributeError, TypeError, ValueError, RuntimeError):
            # The available backends vary by platform, driver and Blender build.
            continue
    return "CPU"


def _frames(folder, cpu):
    """Run in a fresh Blender session. Never save these render overrides."""
    import bpy

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = str(folder / "frame_####")
    scene.cycles.samples = 32
    scene.cycles.max_bounces = 2
    scene.cycles.use_denoising = True
    backend = "CPU" if cpu else _device(bpy.context)
    scene.cycles.device = "CPU" if backend == "CPU" else "GPU"
    if backend != "CPU":
        (folder / "gpu").write_text(backend, encoding="ascii")
    if backend == "OPTIX":
        scene.cycles.denoiser = "OPTIX"
    if "FINISHED" not in bpy.ops.render.render(animation=True):
        raise RuntimeError("Blender stopped before finishing the duel render")


def _run(command, label):
    with tempfile.TemporaryFile() as log:
        process = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
        if process.returncode:
            log.seek(max(0, log.tell() - 2000))
            message = log.read().decode("utf-8", "replace").strip()
            raise RuntimeError(f"{label} failed ({process.returncode}). {message}")


def render(blender, stage):
    """Write duel.mp4 inside the launcher's unpublished output folder."""
    from . import foley

    scene, movie = stage / "duel.blend", stage / "duel.mp4"
    if not scene.is_file():
        raise FileNotFoundError(scene)
    if movie.exists():
        raise FileExistsError(movie)
    ffmpeg = _ffmpeg()
    with tempfile.TemporaryDirectory(dir=stage, prefix=".render-") as temp:
        folder = Path(temp).resolve()
        command = [blender, "--background", "--factory-startup", "--disable-autoexec",
                   str(scene.resolve()), "--python-exit-code", "1", "--python",
                   str(Path(__file__).resolve()), "--", str(folder)]
        try:
            _run(command, "Blender render")
        except RuntimeError:
            # A GPU can be detected but still fail on kernel compilation or memory.
            if not (folder / "gpu").exists():
                raise
            _run([*command, "--cpu"], "Blender CPU render")
        if not all((folder / f"frame_{i:04d}.png").is_file() for i in range(1, 181)):
            raise RuntimeError("Blender did not render all 180 frames")
        foley.write(folder / "effects.wav")
        _run([ffmpeg, "-nostdin", "-loglevel", "error", "-xerror", "-framerate", str(foley.FPS),
              "-start_number", "1", "-i", str(folder / "frame_%04d.png"), "-i", str(folder / "effects.wav"),
              "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
              "-c:a", "aac", "-b:a", "224k", "-movflags", "+faststart", str(folder / "duel.mp4")],
             "FFmpeg encoding")
        (folder / "duel.mp4").rename(movie)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    _frames(Path(args[0]), "--cpu" in args)
