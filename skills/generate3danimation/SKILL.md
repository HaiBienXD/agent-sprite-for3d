---
name: generate3danimation
description: Turn a character image into a textured 3D model, automatically fit a skeleton, bind skin weights and animate it in Blender. Also rig unbound 3D meshes or animate existing character and creature rigs. Deliver editable .blend actions and an animated GLB, with optional transparent renders. Use for image-to-3D, layered human anatomy, separate hair and clothing, independent gaze, five-view GNM heads, facial and finger bones, auto-rigging, gestures, walk cycles, two-image xianxia fights, kiếm tu đối kháng, and skeletal animation exports.
---

# Generate 3D animation

Work locally from the user's reference. Resolve `<skill-dir>` to the folder containing this file. The launcher needs Python 3.10+ and Blender with its glTF exporter. It uses the installed Blender's capabilities. Set `BLENDER_BIN` to a specific executable when necessary. No AI provider, account, model download or GPU is required.

## Pick the input

**Human artwork.** Follow [layered humans](references/humans.md) in order. For adult human proportions, start with `"anatomy": {}` in each design and fit the frame, muscle, waist and hip settings to that subject. The fitted body needs the bundled `assets/figure/unitard.npz`. Fit the figure, shape the face, match hair and clothing, then pose the hands and body. Use `"brocade": true` for raised embroidery on a silk robe. Preserve an existing fitted head and its calibration during body revisions. For close shots, use a clear frontal portrait when available and enable `"eye_rig": true` for independent gaze. If the user supplies fitted face data or wants multi-view reconstruction, use [the local face workflow](references/face-workflow.md) with the matching full-body drawing. Read output data without launching any project bundled with an input. Run an external fitter only from a trusted installation. Keep weights, private views and private fits outside the repository. If the user asks for five views from a single fictional portrait, generate the missing angles with consistent identity, neutral expression and unobstructed features. State that these angles are inferred. Fit each subject separately. For a textured close-up, use calibrated iris maps and expression controls when available. Enable `neck_fit` on a layered collar. Create `design.json` yourself with one object for a solo or two in input order for a duel. Use the corresponding command below. For flowing costume panels and streamers add `--silk` to the duel.

**Clothing revisions.** Retain the approved face, fitted figure and hair. For a crossed martial robe, choose [attire settings](references/humans.md#fit-the-outfit) per drawing. Set `yoke` when the shoulders carry a second color. Check the boots, belt clasp and shoulder plates from the front, side and back. Keep the collar, sleeves, short skirt, train and accessories independently editable. Add `--silk` to key the train in a duel. Describe any inferred rear panels.

**Human hair.** Preserve the fitted face and body during hair revisions. Follow [the groom settings](references/humans.md#fit-the-hair) to match the hairline, part and silhouette. Use `"groom": {}` for detailed hair. Add `--silk` to a duel with loose hair or a bun with `drape` for six hair bones and baked follow-through. Start at 20 curves per guide on Blender 4.0+, raise `groom.strands` for close-ups or set it to 0 for mesh-only hair.

**Eyes, skin and cloth.** Tune materials after the shape, hair and outfit are accepted. Start without `surface` and check a close-up. Set `surface.iris_color` from the artwork if the iris looks dull or the wrong hue, `catchlight` for reflections in the eyes, `skin_detail` for waxy or overly textured skin and `weave` for flat or overly rough fabric. Follow [the material settings](references/humans.md#match-the-eyes-skin-and-cloth) for ranges and for what reaches GLB.

```text
python "<skill-dir>/scripts/forge3d.py" image "person.png" --human --design "design.json" --output-dir "person-v1"
python "<skill-dir>/scripts/forge3d.py" duel "first.png" "second.png" --human --design "design.json" --output-dir "fight-v1" --video
```

**One swordsman or swordswoman.** Add `--sword` to a human image for a fitted blade and the clips Idle, Walk, Guard, Run and Combo at 30 fps. Hair, train and front panels follow every clip. Read [solo sword moves](references/motion.md#solo-sword-moves) before changing a stance or adding an attack. The sibling `generate3dmodel` skill supplies the sword.

```text
python "<skill-dir>/scripts/forge3d.py" image "person.png" --human --sword --design "design.json" --output-dir "person-moves"
```

**Two character images and a fight request.** Use both actual references in attachment order and keep the two skills installed side by side. The first fighter starts on the left and the second on the right. Run the pair through one command so both rigs, weapons and impacts share a timeline. For creatures or simple sprites use the following variant.

```text
python "<skill-dir>/scripts/forge3d.py" duel "first.png" "second.png" --output-dir "fight-v1" --video
```

Read [two-image duels](references/duels.md) for reference preparation, shape overrides, optional costumes and verification. Omit `--video` for assets alone. Check `duel.json` for the actual fit of each character. If the user supplies images, never run the no-image demo as a fallback.

**Character image.** Use the actual attachment or file. When the user requests a model from an image, proceed through modeling, rigging, animation and export automatically. Start with the image command, using a fresh output folder. For a first visual check, both automatic rigs have an Idle clip.

```text
python "<skill-dir>/scripts/forge3d.py" image "character.png" --output-dir "character-v1" --preview Idle
```

- For an ordinary biped without `--human`, expect a fitted 16-bone rig with Idle, Walk and Wave. Prefer `--shape biped` when the user needs those limbs animated independently. If the body shape is unclear or nonhuman, check the actual silhouette. Auto mode can fit a flexible spine with Idle and Sway instead.
- Read [image and rig fitting](references/fitting.md) for difficult references, unconventional anatomy, custom skeletons or unbound meshes. If the source is cropped, occluded or cluttered and a suitable image editor is available, prepare a separate isolated full-body reference preserving the character's identity. Keep the source intact and disclose any inferred parts. Otherwise describe what is missing and request a suitable reference only when needed.
- Read the returned `source.rig` and inspect the result. A single view estimates hidden depth and back colors. If details or motion suffer, refine the input, layout or motion before delivery. Never substitute a stock demo for the reference.

**Existing 3D model.** Inspect armatures, bound meshes, bone axes and actions. Preserve an existing rig. Choose it with `--rig` if several are present. For an unrigged asset use `bind`, which weights all visible meshes as one character. For articulated creatures fit a layout to the actual anatomy.

```text
python "<skill-dir>/scripts/forge3d.py" inspect "hero.glb"
python "<skill-dir>/scripts/forge3d.py" bind "creature.obj" --output-dir "creature-v1"
python "<skill-dir>/scripts/forge3d.py" build "hero.glb" --auto --output-dir "hero-v1"
```

**Original character from a brief.** Create a clean reference in the requested style or author the mesh in Blender. For a pipeline check or the courier robot, `python "<skill-dir>/scripts/forge3d.py" demo --output-dir "courier"` generates the original weighted robot and three actions.

**Built-in xianxia demo without images.** Install the sibling `generate3dmodel` skill for the two original human characters. The following command builds the entire Moonlit Duel scene. Use it for this demo or when adapting the choreography to its compatible rigs.

```text
python "<skill-dir>/scripts/forge3d.py" duel --output-dir "duel-v1"
```

Open `duel.blend` for the full camera, court and spells. Check the timeline markers at frames 1, 48 and 108, then inspect blade contacts at 17, 32 and 82. Deliver the scene, `duel.json` and the synchronized fighter-only `duel.glb`. For a new exchange, adapt [the choreography](scripts/duel/choreography.py) and [the effects](scripts/duel/spirits.py) in a project copy. For another skeleton, inspect the joint locations and retarget the poses and contact points before export.

## Author or reuse motion

For specific requested actions, read [the motion format](references/motion.md). Write keys for the inspected axes. Pass `--spec` to image, bind or build to replace the starter motions. `build --auto` makes general starter loops on arbitrary joint names. For a rig with complex constraints, bake layered motion to separate skeletal actions in a working copy as needed.

```text
python "<skill-dir>/scripts/forge3d.py" build "character-v1/animation.blend" --spec "moves.json" --output-dir "character-v2" --preview Walk
python "<skill-dir>/scripts/forge3d.py" build "hero.blend" --action Idle --loop Idle --action Attack --output-dir "selected"
```

## Review and deliver

1. Read `animation.json` for the skin, clip names, durations, joint motion and loop checks. Reopen the GLB with `inspect` or test in the target engine.
2. Check the silhouette, materials, joint bends, ground contacts and loop seam visually. Repeat `--preview NAME` for multiple clips. Use `--azimuth 90` for a side view of a character facing Blender −Y. Correct unexpected motion and rebuild in a new folder.
3. Deliver `animation.blend`, `animation.glb`, the timing manifest, any requested previews and editable motion or layout JSON. Explain loop settings, intended travel speed, inferred details and what was verified. In Blender, use the Action Editor to switch actions and adjust the playback range to the selected clip.
