---
name: generate3danimation
description: Create or edit skeletal 3D animation in Blender and deliver editable .blend actions and game-ready .glb clips. Use for rigged characters and creatures, custom poses, walk cycles, gestures, and packaging existing armature actions. For 2D frame sheets or video-to-sprite work, use a 2D skill.
---

# Generate 3D animation

Work from the user's model and preserve its identity, proportions, rig, and materials. Resolve `<skill-dir>` to the folder containing this file. The launcher uses Python 3.10+ and Blender (tested with 4.5 LTS). Set `BLENDER_BIN` to the executable if discovery fails. No model service or API key is needed.

## Choose the source

- **Existing asset** — inspect the file before choosing bones or actions. Use the actual armature object name with `--rig` when several are present.
- **Original character** — build a mesh and rig suited to the brief in Blender, bind the mesh and inspect that source. For the courier or a pipeline check, the included demo builds a complete weighted robot. Its geometry and motion generators are in [courier.py](scripts/courier.py) and [motions.py](scripts/motions.py). Adapt copies in the project for other designs.
- **Only a picture or unrigged mesh** — model or bind it first. Resolve missing character design or rig choices if they materially affect the result. A flat picture alone supplies no skeleton or hidden surfaces. Keep the courier for demos unless the user wants this character.

```text
python "<skill-dir>/scripts/forge3d.py" inspect "hero.glb"
python "<skill-dir>/scripts/forge3d.py" demo --output-dir "courier" --preview Walk
```

## Author or package the actions

Choose timing, loop versus one-shot playback, and in-place versus root motion for the target engine. Retain the source frame rate where practical. Use one new output folder per build.

- For **new motion**, read [the motion format](references/motion.md). Write a spec for the inspected local axes. Block contact, anticipation, primary action and recovery before adding secondary movement. Check that the weight shifts over the supporting foot. In a walk, keep the stance foot fixed in world space after applying the intended travel speed.
- For **existing motion**, repeat `--action` for every requested action. Mark loops with `--loop`. On complex rigs, bake constraints or layered motion into separate skeletal actions in a working copy when needed. The exporter packages one armature and its bound meshes. Independent props, cloth simulation and animated shape keys need a separate workflow.

```text
python "<skill-dir>/scripts/forge3d.py" build "hero.glb" --spec "moves.json" --output-dir "hero-v1" --preview Walk
python "<skill-dir>/scripts/forge3d.py" build "hero.blend" --action Idle --loop Idle --action Attack --output-dir "hero-v2"
```

## Review and deliver

1. Read `animation.json`. The tool checks the exported skin, clip names, timing, finite transforms, joint motion and loop endpoints. A failed build reports its error and leaves the source alone.
2. Check the poses visually. Repeat `--preview NAME` to render several clips as transparent PNGs, with fixed framing per clip. Use `--azimuth 90` for a side view of a character facing Blender −Y. Review contacts, extremes and the seam at playback speed. Check clipping, counter-rotation, weight and foot sliding. Fix the source keys and rebuild when needed.
3. Reopen the GLB with `inspect` or test it in the target engine. Verify the intended model, materials, actions and playback. State what you actually tested.
4. Deliver `animation.blend`, `animation.glb`, the timing manifest and any requested previews. New motion builds include `motion.json` for revision. Explain which actions loop and how the engine should move the character. In Blender the first action is active. Use the Action Editor to switch actions and adjust the playback range to the chosen clip.
