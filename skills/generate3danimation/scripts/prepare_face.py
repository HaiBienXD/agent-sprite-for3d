"""Run a separately installed face_workflow in its own Python environment.

Use the interpreter that has the fitting dependencies installed. All paths in
the command line are relative to the caller. The external project is executable
code and must be an explicitly trusted, unpacked local checkout.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def local(value):
    return Path(value).expanduser().resolve()


def options():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--workflow", required=True, type=local, help="Trusted folder containing face_workflow/")
    parser.add_argument("--work", required=True, type=local, help="Private output folder for one identity")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--views", type=local, help="Five-view manifest for a new fit")
    source.add_argument("--resume", action="store_true", help="Add outputs to a previously fused head")
    parser.add_argument("--models", type=local, help="Folder with gnm_head.npz, gmr/ and glr/")
    parser.add_argument("--masks", type=local, help="Reviewed mask directory for texture baking")
    parser.add_argument("--eyes", type=local, help="Iris measurements on the normalized front view")
    parser.add_argument("--size", type=int, choices=(256, 512, 1024, 2048), help="Skin texture size (default 512)")
    parser.add_argument("--iris", action="store_true", help="Also produce the two adjusted eye maps")
    parser.add_argument("--openxr", type=local, help="OpenXR head NPZ for exporting expression controls")
    args = parser.parse_args()
    if (args.views or args.openxr) and not args.models:
        parser.error("--views and --openxr require --models")
    if args.resume and not (args.masks or args.iris or args.openxr):
        parser.error("Choose --masks, --iris or --openxr to add to the existing fit")
    if bool(args.eyes) != bool(args.masks or args.iris):
        parser.error("Provide --eyes together with --masks or --iris")
    if args.size and not args.masks:
        parser.error("--size requires --masks")
    if args.iris and not (args.masks or args.resume):
        parser.error("A new iris adjustment requires --masks or a previous bake with --resume")
    return args


def require(path):
    if not path.is_file():
        raise FileNotFoundError(f"Missing input or incomplete workflow output at {path}")
    return path


def vacant(path):
    if path.exists() or path.is_symlink():
        raise FileExistsError(f"Refusing to replace {path}. Choose a new folder or omit that stage.")


def prepare(args):
    for name in ("__init__.py", "__main__.py"):
        require(args.workflow / "face_workflow" / name)
    work = args.work
    neutral = Path("consensus/face-v1.npz")
    if args.views:
        vacant(work)
        require(args.views)
        gmr = require(args.models / "gmr/model.tflite")
        glr = require(args.models / "glr/model.tflite")
        metadata = require(args.models / "glr/metadata.json")
    else:
        require(work / "manifest.json")
        require(work / neutral)
    if args.views or args.openxr:
        head = require(args.models / "gnm_head.npz")
    if args.eyes:
        require(args.eyes)

    # Keep the completed neutral available even if a later bake fails. Stage
    # optional products separately so a corrected mask can be tried again.
    products = {}
    if args.masks:
        if not args.masks.is_dir():
            raise NotADirectoryError(args.masks)
        products.update({"masks": "Front/person.png", "textures": "GNM-Eye-Interior.1002.png",
                         "bake_qa": "bake-receipt.json"})
    if args.iris:
        products["iris_textures"] = "iris-uv-receipt.json"
    if args.openxr:
        require(args.openxr)
        products["rig"] = "head-controls.npz"
    for name in products:
        vacant(work / name)

    env = dict(os.environ, PYTHONUTF8="1", PYTHONOPTIMIZE="0", PYTHONDONTWRITEBYTECODE="1")

    def run(folder, stage, *flags):
        print(f"Running face_workflow {stage}", flush=True)
        subprocess.run([sys.executable, "-B", "-m", "face_workflow", stage, "--work", folder,
                        *map(str, flags)], cwd=args.workflow, env=env, check=True)

    if args.views:
        work.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work.parent, prefix=".fit-") as scratch:
            new = Path(scratch) / "fit"
            run(new, "prepare", "--manifest", args.views)
            run(new, "fit", "--head", head, "--gmr", gmr, "--glr", glr, "--glr-meta", metadata)
            run(new, "fuse", "--head", head)
            require(new / neutral)
            vacant(work)
            new.rename(work)
        print(f"Neutral head ready in {work}. Use --resume to add outputs.", flush=True)
    if not products:
        return

    with tempfile.TemporaryDirectory(dir=work, prefix=".face-") as scratch:
        stage = Path(scratch)
        shutil.copy2(work / "manifest.json", stage)
        shutil.copytree(work / "consensus", stage / "consensus")
        if args.masks:
            for name in ("refs", "fits", "heldout_fits"):
                if name != "heldout_fits" or (work / name).is_dir():
                    shutil.copytree(work / name, stage / name)
            if (work / "cameras.json").is_file():
                shutil.copy2(work / "cameras.json", stage)
            else:
                run(stage, "calibrate")
                for name in ("cameras.json", "heldout-cameras.json"):
                    if (stage / name).is_file():
                        products[name] = ""
            run(stage, "import-masks", "--source", args.masks)
            run(stage, "bake", "--eyes", args.eyes, "--size", args.size or 512)
        if args.iris:
            if not args.masks:
                shutil.copy2(require(work / "cameras.json"), stage)
                shutil.copytree(work / "textures", stage / "textures")
            run(stage, "iris", "--eyes", args.eyes)
        if args.openxr:
            run(stage, "export-controls", "--head", head, "--openxr", args.openxr)
        for name, sample in products.items():
            require(stage / name / sample)
            vacant(work / name)
        for name in products:
            (stage / name).rename(work / name)
    print(f"Added {', '.join(products)} to {work}")


if __name__ == "__main__":
    try:
        prepare(options())
    except (OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"Face preparation failed. {error}")
