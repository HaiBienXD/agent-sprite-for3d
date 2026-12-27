"""Launch the Forge worker using Blender's Python, from any working directory."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


def blender_path():
    """Prefer an explicit executable, then PATH and the usual desktop installs."""
    if os.getenv("BLENDER_BIN"):
        return os.environ["BLENDER_BIN"]
    found = shutil.which("blender")
    if found:
        return found
    windows = Path(os.getenv("ProgramFiles", "C:/Program Files")) / "Blender Foundation"

    def version(path):
        return tuple(map(int, re.findall(r"\d+", str(path))))

    for path in (Path("/Applications/Blender.app/Contents/MacOS/Blender"),
                 *sorted(windows.glob("Blender */blender.exe"), key=version, reverse=True),
                 *sorted(Path("/Applications").glob("Blender*.app/Contents/MacOS/Blender"),
                         key=version, reverse=True),
                 Path("/snap/bin/blender")):
        if path.is_file():
            return str(path)
    raise FileNotFoundError("Set BLENDER_BIN to the Blender executable or put it on PATH.")


def parse_args():
    parser = argparse.ArgumentParser(description="Author Blender actions and export skinned GLB clips.")
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect", help="List rigs, bone axes, mesh bindings and actions.")
    inspect.add_argument("input", type=Path, help="A .blend, .glb, .gltf, .fbx or .obj file.")
    demo = commands.add_parser("demo", help="Build the courier robot with Idle, Walk and Wave.")
    duel = commands.add_parser("duel", help="Build the editable xianxia short with generate3dmodel.")
    duel.add_argument("first", nargs="?", type=Path, help="First character drawing, starts on the left.")
    duel.add_argument("second", nargs="?", type=Path, help="Second character drawing, starts on the right.")
    duel.add_argument("--shape", nargs=2, choices=("auto", "biped", "free"), default=("auto", "auto"),
                      help="Choose each rig independently, e.g. --shape biped free.")
    duel.add_argument("--depth", type=float, default=1.0, help="Image mesh thickness (0.1 to 3).")
    duel.add_argument("--silk", action="store_true", help="Add flowing sashes and hair ribbons to bipeds.")
    duel.add_argument("--video", action="store_true", help="Also render 1080p with sound. Requires FFmpeg.")
    duel.add_argument("--output-dir", required=True, type=Path, help="New folder, never overwritten.")
    image = commands.add_parser("image", help="Model, rig and animate a character drawing.")
    image.add_argument("--shape", choices=("auto", "biped", "free"), default="auto",
                       help="Detect a separated biped or use a flexible silhouette rig.")
    image.add_argument("--depth", type=float, default=1.0, help="Relative thickness (0.1 to 3).")
    bind = commands.add_parser("bind", help="Rig and animate an unbound model.")
    for cmd in (image, bind):
        cmd.add_argument("input", type=Path, help="Isolated picture." if cmd is image else "Unbound 3D model.")
        cmd.add_argument("--layout", type=Path, help="Optional custom skeleton JSON in normalized bounds.")
        cmd.add_argument("--spec", type=Path, help="Replace the fitted default motions with custom keys.")
    build = commands.add_parser("build", help="Animate a skinned rig or package existing actions.")
    build.add_argument("input", type=Path, help="A .blend, .glb, .gltf or .fbx file.")
    build.add_argument("--rig", help="Armature object name, required if the scene has several.")
    source = build.add_mutually_exclusive_group(required=True)
    source.add_argument("--spec", type=Path, help="Motion JSON with fps and named clips.")
    source.add_argument("--auto", action="store_true", help="Generate Idle and Sway on the existing skeleton.")
    source.add_argument("--action", action="append", help="Existing action name. Repeat for multiple clips.")
    build.add_argument("--loop", action="append", default=[], help="Existing action to verify as a loop. Repeatable.")
    for cmd in (demo, build, image, bind):
        cmd.add_argument("--output-dir", required=True, type=Path, help="New folder, never overwritten.")
        cmd.add_argument("--preview", metavar="CLIP", action="append", default=[],
                         help="Also render this clip as transparent PNGs. Repeat for multiple clips.")
        cmd.add_argument("--size", type=int, default=320, help="Square preview size in pixels (default 320).")
        cmd.add_argument("--azimuth", type=float, default=30, help="Preview degrees from -Y toward +X.")
    args = parser.parse_args()
    if args.command == "duel":
        if bool(args.first) != bool(args.second):
            parser.error("Provide two character images together, or omit both to build Moonlit Duel.")
        if not args.first and (args.silk or args.depth != 1 or tuple(args.shape) != ("auto", "auto")):
            parser.error("--shape, --depth and --silk require two character images.")
        if args.first:
            for path in (args.first, args.second):
                if not path.is_file():
                    raise FileNotFoundError(path)
    if args.command in ("duel", "image"):
        if not .1 <= args.depth <= 3:
            parser.error("--depth must be between 0.1 and 3")
        if args.command == "image" and args.layout and args.shape == "biped":
            parser.error("Use the fitted biped or a custom --layout, not both")
    if getattr(args, "loop", []) and set(args.loop) - set(args.action or []):
        parser.error("--loop must name a selected --action. Set loop inside JSON for --spec.")
    if getattr(args, "preview", None) and not 16 <= args.size <= 4096:
        parser.error("--size must be between 16 and 4096")
    return args


def run_worker(args, stage=None):
    script = Path(__file__).with_name("blender_job.py").resolve()
    request = {key: str(val.resolve()) if isinstance(val, Path) else val for key, val in vars(args).items()}
    if stage:
        request["output_dir"] = str(stage)
    with tempfile.TemporaryDirectory(prefix="forge3d-") as temp:
        job = Path(temp) / "job.json"
        job.write_text(json.dumps(request), encoding="utf-8")
        command = [blender_path(), "--background", "--factory-startup", "--disable-autoexec",
                   "--python-exit-code", "1", "--python", str(script), "--", str(job)]
        # Blender and its exporters write progress on stdout. Keep the CLI JSON-only.
        with tempfile.TemporaryFile() as log:
            process = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
            result = job.with_name("result.json")
            if process.returncode or not result.is_file():
                log.seek(max(0, log.tell() - 2800))
                raise RuntimeError(log.read().decode("utf-8", "replace").strip() or "Blender failed")
            return json.loads(result.read_text(encoding="utf-8"))


def run(args):
    if args.command == "inspect":
        return run_worker(args)
    out = args.output_dir.absolute()
    if os.path.lexists(out):
        raise FileExistsError(f"Choose a new output directory. Already exists: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    # A sibling keeps relative Blender links valid after publication.
    stage = Path(tempfile.mkdtemp(dir=out.parent, prefix=".forge3d-"))
    try:
        report = run_worker(args, stage)
        if args.command == "duel" and args.video:
            from duel.video import render
            render(blender_path(), stage)
            report["video"] = "duel.mp4"
        manifest = "duel.json" if args.command == "duel" else "animation.json"
        (stage / manifest).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        if os.path.lexists(out):
            raise FileExistsError(out)
        stage.rename(out)
        return {"output": str(out), **report}
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


if __name__ == "__main__":
    try:
        print(json.dumps(run(parse_args())))
    except (OSError, RuntimeError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        sys.exit(1)
