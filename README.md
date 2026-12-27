# Agent Sprite For3D

Animate a rig in Blender and export its actions to a single game-ready GLB. The `$generate3danimation` skill runs locally, keeps the editable Blender file, and checks the exported motion before delivering it.

| Idle · 2 s loop | Walk · 1 s loop | Wave · 2 s |
| :---: | :---: | :---: |
| ![Courier robot breathing and looking around](examples/courier/Idle.webp) | ![Courier robot walking in place](examples/courier/Walk.webp) | ![Courier robot raising a hand to wave](examples/courier/Wave.webp) |

**Try the courier** · [Editable Blender file](examples/courier/animation.blend) · [Animated GLB](examples/courier/animation.glb) · [Clip timing](examples/courier/animation.json)

The courier is an original 16-bone robot. Its walk stays in place. Move the character forward at **0.78 m/s** in your game to keep the planted foot still. Enable looping for Idle and Walk in the engine, and play Wave once.

## Use with an assistant

Install Python 3.10+ and Blender 4.5 LTS. The skill uses Blender's bundled Python modules and the standard library. No API key, add-on download or GPU is required.

Copy [`skills/generate3danimation`](skills/generate3danimation) into your assistant's skills folder or give it the path to the skill instructions. Start a new session and try either prompt.

> Use $generate3danimation to make the courier demo. Give me the Blender source, animated GLB and Walk preview.

> Use $generate3danimation to inspect my hero.glb. Add a looping idle and a one-shot bow at 24 fps. Keep the original rig and materials. Show me the bow and export both actions.

## Run directly

From a checkout of this repository, run the following command to generate the example in a new folder. If Blender isn't detected, set `BLENDER_BIN` to the full path of the Blender executable.

```sh
python skills/generate3danimation/scripts/forge3d.py demo --output-dir outputs/courier --preview Walk --size 320
```

Open `animation.blend` and press Space to play the first action. Choose another action in the Action Editor. Set the playback range to 0–47 for Idle, 0–23 for Walk or 0–48 for Wave. Looping actions include an extra closing key for interpolation.

### Animate your own model

Inspect a rigged `.blend`, `.glb`, `.gltf` or `.fbx` file to find its armature, bone axes, bound meshes and actions. For scenes with several armatures, select one with `--rig "ArmatureName"`.

```sh
python skills/generate3danimation/scripts/forge3d.py inspect hero.glb
```

For new motion, author [a motion JSON file](skills/generate3danimation/references/motion.md) with the inspected bone names. For existing actions, supply their names and mark the ones that should loop.

```sh
python skills/generate3danimation/scripts/forge3d.py build hero.glb --spec moves.json --output-dir outputs/hero
python skills/generate3danimation/scripts/forge3d.py build examples/courier/animation.blend --action Walk --loop Walk --action Wave --output-dir outputs/selected
```

Every build writes a new directory. The source and earlier builds stay intact.

| File | Purpose |
| --- | --- |
| `animation.blend` | Editable armature and actions. The first requested action is active. |
| `animation.glb` | Skinned model and requested clips, sampled at the scene frame rate. |
| `animation.json` | Clip names, durations, loop settings and validation counts. |
| `motion.json` | Editable input for demo and custom motion builds. |
| `preview/` | Transparent PNG frames from a fixed camera. Repeat `--preview NAME` for multiple clips. Their numbered folders follow the requested order. |

The helper targets one armature and its skinned meshes. Supply a bound model or build one in Blender first. Bake complex constraints and layered animation to individual skeletal actions as needed. Independent prop motion, dynamic cloth and morph animation fall outside this export path.

## Verification

The exporter reads the GLB back to check skin data, clip names, sample times, finite transforms, quaternion lengths, joint movement and loop closure. Review contacts and silhouette in motion before shipping. Run the integration tests with Blender available.

```sh
python -m unittest discover -s tests -v
```

[Skill instructions](skills/generate3danimation/SKILL.md) · [MIT license](LICENSE)
