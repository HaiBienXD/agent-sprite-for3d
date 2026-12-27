"""Launch the Forge worker using Blender's Python, from any working directory."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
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
    for path in (windows / "Blender 4.5/blender.exe",
                 Path("/Applications/Blender.app/Contents/MacOS/Blender"),
                 *sorted(windows.glob("Blender */blender.exe"), reverse=True)):
        if path.is_file():
            return str(path)
    raise FileNotFoundError("Set BLENDER_BIN to the Blender executable (tested with Blender 4.5 LTS).")


def parse_args():
    parser = argparse.ArgumentParser(description="Author Blender actions and export skinned GLB clips.")
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect", help="List rigs, bone axes, mesh bindings and actions.")
    inspect.add_argument("input", type=Path, help="A .blend, .glb, .gltf or .fbx file.")
    demo = commands.add_parser("demo", help="Build the courier robot with Idle, Walk and Wave.")
    build = commands.add_parser("build", help="Animate a skinned rig or package existing actions.")
    build.add_argument("input", type=Path, help="A .blend, .glb, .gltf or .fbx file.")
    build.add_argument("--rig", help="Armature object name, required if the scene has several.")
    source = build.add_mutually_exclusive_group(required=True)
    source.add_argument("--spec", type=Path, help="Motion JSON with fps and named clips.")
    source.add_argument("--action", action="append", help="Existing action name. Repeat for multiple clips.")
    build.add_argument("--loop", action="append", default=[], help="Existing action to verify as a loop. Repeatable.")
    for cmd in (demo, build):
        cmd.add_argument("--output-dir", required=True, type=Path, help="New folder, never overwritten.")
        cmd.add_argument("--preview", metavar="CLIP", action="append", default=[],
                         help="Also render this clip as transparent PNGs. Repeat for multiple clips.")
        cmd.add_argument("--size", type=int, default=320, help="Square preview size in pixels (default 320).")
        cmd.add_argument("--azimuth", type=float, default=30, help="Preview degrees from -Y toward +X.")
    args = parser.parse_args()
    if getattr(args, "loop", []) and (args.spec or set(args.loop) - set(args.action)):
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
        (stage / "animation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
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
