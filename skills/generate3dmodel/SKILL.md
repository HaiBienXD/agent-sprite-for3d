---
name: generate3dmodel
description: Build editable 3D character models for Blender and GLB from a single character illustration or a design brief. Use for layered human models with separate hair, clothes, fitted GNM faces, articulated eyes, accessories and articulated hand geometry, textured static meshes, creature models and poseable xianxia sword cultivators. For animation clips, use generate3danimation.
---

# Generate 3D model

Use the user's artwork or brief. Resolve `<skill-dir>` to this folder. The launcher needs Python 3.10+ and Blender with glTF export. Set `BLENDER_BIN` to select a Blender executable. Work in a new output directory on each run.

## From artwork

For a human, follow [layered human modeling](../generate3danimation/references/humans.md). Match the underlying figure first. For an adult humanoid use `"anatomy": {}` in the design and estimate its frame, muscle, waist and hips from the reference. Preserve accepted face data on body-only revisions. Use `"brocade": true` for embroidered silk tunics when appropriate. Fit the jaw and nose to the character and add an optional detailed portrait for close shots. Use `"eye_rig": true` for separate modeled eyeballs. For a fitted neutral head, follow the [multi-view face guide](../generate3danimation/references/face-workflow.md) and use `face` in place of the portrait settings. For a five-view request, prepare the front, both three-quarter views and both profiles for each subject. Keep the same face, head proportions and expression across views. Use the guide’s `fetch_gnm.py` if local weights are missing. Use `neck_fit` for a layered collar and `iris_detail` for incomplete calibrated iris maps. Then match the hair, costume, gloves and accessories. Write the design from the reference and use the following command for an editable static model.

For fitted xianxia clothing, keep the current head, hairstyle and body measurements. Use the [outfit guide](../generate3danimation/references/humans.md#fit-the-outfit) to set `attire` per wearer. Match the trim, folded sleeves, split hem and any contrast `yoke` to the artwork. Leave the optional train off with `"train": 0` when there is no trailing fabric.

For detailed human hair, keep the accepted face and body fit. Add `"groom": {}` with `hair` set to `short`, `loose` or `bun`. Match the part and hairline before adjusting the longer locks. See [groom settings and export details](../generate3danimation/references/humans.md#fit-the-hair) for the optional cascade or ponytail, strand density and game mesh.

Finish with the materials. Leave `surface` out for the defaults, then correct the iris color, eye reflections, skin detail or cloth weave from a close-up. See [material settings](../generate3danimation/references/humans.md#match-the-eyes-skin-and-cloth) for when to change each value and which effects stay in Blender.

```text
python "<skill-dir>/scripts/forge_model.py" image "person.png" --human --design "design.json" --output-dir "person-v1"
```

This command removes the fitting rig. For a poseable model, use the sibling animation skill directly with the original drawing, `--human` and the same design.

For a fight between two people, author two designs in one JSON array and use `generate3danimation` with `duel "first.png" "second.png" --human --design "pair.json" --output-dir "fight-v1"`. This creates two poseable GLBs, binds the weapons and exports a shared animated scene in one run. For independent static models, run this model skill once per image with separate output folders and designs.

## Creatures and simple silhouettes

Keep `generate3danimation` beside `generate3dmodel` for the shared image reconstruction scripts. Use the actual image as input. Prefer one connected, complete silhouette on transparent or flat contrasting background. Preserve the original when cleaning up a busy background.

```text
python "<skill-dir>/scripts/forge_model.py" image "character.png" --output-dir "model-v1"
```

- Auto mode tries to separate a front-facing biped into six rounded regions. For an A-pose with clear gaps between limbs, `--shape biped` makes this mandatory. For a creature or prop use `--shape free` to keep one silhouette.
- The front uses the source texture. The rear is estimated from visible colors. Adjust `--depth` from 0.1 to 3 to change the thickness. Explain significant guesses about hidden shapes. The resulting model is unbound and includes the original artwork.
- For image-to-animation requests, use the sibling skill's `image` command directly on the reference to retain the automatic biped fit.

## From a brief

For a poseable sword cultivator choose the matching variant. This generator runs independently and exports a rigged character at rest.

```text
python "<skill-dir>/scripts/forge_model.py" cultivator --variant jade --output-dir "jade-v1"
python "<skill-dir>/scripts/forge_model.py" cultivator --variant ember --output-dir "ember-v1"
```

To stage both characters in a sword duel, run the `duel` command in the sibling animation skill. It builds fresh copies of both models.

For a custom hero, adapt a project copy of [the character generator](scripts/cultivator.py) and its launcher. Match proportions, costume layers, hair, weapon placement and materials. Move joints and weight assignments together when changing proportions. For a different body plan, build the intended silhouette from a suitable drawing or model it directly in Blender.

## Review

Reopen the model, inspect its silhouette and materials from several angles, and check that the rig bends correctly when included. Deliver `model.blend`, `model.glb` and `model.json`. State whether it is unbound or poseable. The model export contains no animation clips.
