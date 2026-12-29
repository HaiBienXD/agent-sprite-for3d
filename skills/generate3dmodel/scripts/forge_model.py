"""Build an editable model and an animation-free GLB in a fresh directory."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
IMAGE_SCRIPTS = HERE.parents[1] / "generate3danimation" / "scripts"


def blender_path():
    binary = os.environ.get("BLENDER_BIN") or shutil.which("blender")
    if binary:
        return binary
    windows = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Blender Foundation"
    options = [*windows.glob("Blender */blender.exe"),
               *Path("/Applications").glob("Blender*.app/Contents/MacOS/Blender"),
               Path("/snap/bin/blender")]
    def version(path):
        return tuple(map(int, re.findall(r"\d+", str(path))))

    for path in sorted(options, key=version, reverse=True):
        if path.is_file():
            return str(path)
    raise FileNotFoundError("Set BLENDER_BIN to the Blender executable or add Blender to PATH.")


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="kind", required=True)
    image = commands.add_parser("image", help="Make an unbound textured mesh from an isolated drawing.")
    image.add_argument("input", type=Path)
    image.add_argument("--shape", choices=("auto", "free", "biped"), default="auto")
    image.add_argument("--depth", type=float, default=1.0, help="Relative thickness (0.1 to 3).")
    image.add_argument("--human", action="store_true",
                       help="Model the face, body and fingers from a front-facing human reference.")
    image.add_argument("--design", type=Path, metavar="FILE.json",
                       help="Customize --human with a JSON object.")
    hero = commands.add_parser("cultivator", help="Build a poseable xianxia swordsman at rest.")
    hero.add_argument("--variant", choices=("jade", "ember"), default="jade")
    for command in (image, hero):
        command.add_argument("--output-dir", required=True, type=Path, help="New directory.")
    args = parser.parse_args()
    if args.kind == "image":
        if args.human:
            if args.shape == "free":
                parser.error("--human requires a fitted biped and cannot use --shape free")
            args.shape = "biped"
        if not .1 <= args.depth <= 3:
            parser.error("--depth must be between 0.1 and 3")
        if not args.input.is_file():
            raise FileNotFoundError(args.input)
        if not (IMAGE_SCRIPTS / "image_mesh.py").is_file():
            raise FileNotFoundError("Image modeling requires generate3danimation beside generate3dmodel.")
        if args.design is not None:
            sys.path.insert(0, str(IMAGE_SCRIPTS))
            from forge3d import read_design
            args.design = read_design(parser, args)
        args.input = str(args.input.resolve())
    return args


def model(job):
    """Execute inside Blender in an empty scene."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    if job["kind"] == "image":
        sys.path.insert(0, str(IMAGE_SCRIPTS))
        if job.get("human"):
            import human_detail
            obj, rig, _, _, info, _ = human_detail.make(
                Path(job["input"]), job["depth"], design=job.get("design"))
            # Preserve each fitted part as an independent unbound rest mesh.
            for part in bpy.context.scene.objects:
                if part.parent == rig:
                    world = part.matrix_world.copy()
                    part.parent = None
                    part.matrix_world = world
                if part.type == "MESH":
                    for modifier in list(part.modifiers):
                        if modifier.type == "ARMATURE" and modifier.object == rig:
                            part.modifiers.remove(modifier)
                    for group in list(part.vertex_groups):
                        if not group.name.startswith("Select "):
                            part.vertex_groups.remove(group)
            armature = rig.data
            bpy.data.objects.remove(rig, do_unlink=True)
            if not armature.users:
                bpy.data.armatures.remove(armature)
            info["human"] = True
        else:
            from image_mesh import make
            obj, _, info = make(Path(job["input"]), job["shape"], job["depth"])
    else:
        sys.path.insert(0, str(HERE))
        from cultivator import make
        from mathutils import Euler
        obj = make(job["variant"])
        info = {"variant": job["variant"], "armature": obj.name}
        # Show the material colors and the sword silhouette on opening the file.
        for area in bpy.context.screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.shading.color_type = "MATERIAL"
                space.shading.show_cavity = True
                view = space.region_3d
                view.view_perspective = "ORTHO"
                view.view_location = (-.10, -.14, 1.02)
                view.view_rotation = Euler((1.43, 0, .49)).to_quaternion()
                view.view_distance = 2.55
        # Avoid serializing the local Documents path in a shared asset.
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type == "FILE_BROWSER" and area.spaces.active.params:
                    params = area.spaces.active.params
                    params.directory = b" " * len(params.directory)
                    params.directory = b"//"
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.context.view_layer.update()
    out = Path(job["output_dir"])
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "model.blend"))
    bpy.ops.export_scene.gltf(filepath=str(out / "model.glb"), export_format="GLB",
                              export_animations=False, export_skins=job["kind"] == "cultivator")
    return {"blender": bpy.app.version_string, "kind": job["kind"], **info}


def verify(folder, kind):
    """Ensure an exported model is usable before publishing its folder."""
    if not (folder / "model.blend").stat().st_size:
        raise ValueError("Empty Blender file")
    path = folder / "model.glb"
    with path.open("rb") as stream:
        magic, version, length, size, tag = struct.unpack("<4sIII4s", stream.read(20))
        if (magic, version, length, tag) != (b"glTF", 2, path.stat().st_size, b"JSON"):
            raise ValueError("Expected a complete GLB 2.0 file")
        data = json.loads(stream.read(size))
    primitives = [p for mesh in data.get("meshes", []) for p in mesh["primitives"]]
    if not primitives or any("POSITION" not in p["attributes"] for p in primitives) or data.get("animations"):
        raise ValueError("Expected mesh geometry without animation clips")
    skins = data.get("skins", [])
    if kind == "cultivator":
        bound = any("skin" in node and "mesh" in node for node in data.get("nodes", []))
        if not (bound and skins and skins[0]["joints"] and
                any({"WEIGHTS_0", "JOINTS_0"} <= p["attributes"].keys() for p in primitives)):
            raise ValueError("Missing skinned character mesh")
    elif skins or not any("bufferView" in im for im in data.get("images", [])):
        raise ValueError("Expected an unbound mesh with an embedded texture")
    return {"meshes": len(data["meshes"]), "skins": len(skins), "materials": len(data.get("materials", []))}


def run(args):
    out = args.output_dir.absolute()
    if os.path.lexists(out):
        raise FileExistsError(f"Output already exists: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".model-") as tmp:
        stage = Path(tmp) / "output"
        stage.mkdir()
        request = Path(tmp) / "job.json"
        request.write_text(json.dumps({**vars(args), "output_dir": str(stage)}), encoding="utf-8")
        result = subprocess.run(
            [blender_path(), "--background", "--factory-startup", "--disable-autoexec",
             "--python-exit-code", "1", "--python", str(Path(__file__).resolve()), "--", str(request)],
            capture_output=True)
        if result.returncode:
            log = (result.stdout + result.stderr).decode("utf-8", "replace")
            raise RuntimeError(log[-2200:].strip() or "Blender failed")
        report = json.loads((stage / "model.json").read_text(encoding="utf-8"))
        report["verified"] = verify(stage, args.kind)
        (stage / "model.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        if os.path.lexists(out):
            raise FileExistsError(out)
        stage.rename(out)
    return {"output": str(out), **report}


if __name__ == "__main__":
    if "--python" in sys.argv and sys.argv[-2] == "--":
        job = json.loads(Path(sys.argv[-1]).read_text(encoding="utf-8"))
        report = model(job)
        (Path(job["output_dir"]) / "model.json").write_text(json.dumps(report), encoding="utf-8")
    else:
        try:
            print(json.dumps(run(parse_args())))
        except (OSError, RuntimeError, ValueError, struct.error) as error:
            print(json.dumps({"error": str(error)}), file=sys.stderr)
            sys.exit(1)
