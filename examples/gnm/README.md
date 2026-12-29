# Twin Moons · Five views per face

[![Tuyết Lan in silver and Hồng Liên in crimson, rendered from the Blender scene](duelists.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/turn.mp4)

**[Watch the close-up](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/turn.mp4)** · [Watch the duel](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/duel.mp4) · [Editable Blender scene](duel.blend) · [Animated pair](duel.glb) · [Rig report](duel.json)

## The ten references

The [original portraits](../human/portraits.png) guided five newly generated images for each fictional character. From left to right, the nose points left in profile, left at three quarters, forward, right at three quarters and right in profile. Each set estimates how a single portrait might look from other angles. Lighting, ears and hairlines can vary between views.

Each comparison shows generated references above and Blender renders below.

### Tuyết Lan

[![Silver-haired swordswoman with a sapphire forehead ornament in five views](tuyet-lan/views.webp)](tuyet-lan/views)

![The same five views of Tuyết Lan from the fitted Blender model](tuyet-lan/renders.webp)

[Five PNGs](tuyet-lan/views) · [Masks](tuyet-lan/masks) · [Fit details](tuyet-lan/fit.json) · [Rigged model](fighter-a.glb)

### Hồng Liên

[![Dark-haired swordswoman with a ruby forehead ornament in five views](hong-lien/views.webp)](hong-lien/views)

![The same five views of Hồng Liên from the fitted Blender model](hong-lien/renders.webp)

[Five PNGs](hong-lien/views) · [Masks](hong-lien/masks) · [Fit details](hong-lien/fit.json) · [Rigged model](fighter-b.glb)

## Edit the performance

Open [duel.blend](duel.blend) in Blender. Select **Fighter.A Portrait** or **Fighter.B Portrait** in the Outliner, then open **Object Data Properties → Shape Keys**. Both heads have 17,821 source vertices, 35,324 triangles and 68 expression controls. The duel animates a subset of the controls. For example, follow `eyes_closed_l` and `eyes_closed_r` across frames 20–28, or adjust `brow_lowerer_l` and `brow_lowerer_r` at the first sword clash on frame 17. Eye bones handle gaze independently. Hair, earrings, headpieces and costume layers are separate meshes.

The [GLB](duel.glb) contains both skinned fighters in one clip, with facial morph channels. The arena, camera cuts, magical effects and lighting are in the Blender scene. The two individual GLBs are rigged assets for posing. The [studio take](turn.mp4) uses an orbiting camera, rest poses and separate gaze choreography to show the shapes clearly.

## Rebuild from the included fits

From the repository root, use Python 3.10+ and Blender with glTF export. This scene was built with Blender 4.5.2. The [design](design.json) points to the compact fitted meshes, UVs, textures and expression deltas in this directory. This step runs offline without pretrained weights.

```sh
python skills/generate3danimation/scripts/forge3d.py duel examples/twin-moons/tuyet-lan.png examples/twin-moons/hong-lien.png --human --design examples/gnm/design.json --silk --output-dir outputs/gnm
```

Add `--video` for the fight. For the close-up, run the following from the repository root. Add `--optix` after `--turn` on a supported GPU. Replace `--turn` with `--angles` to render all ten stills shown above. Omit both to render only the two cover portraits.

```sh
blender -b --factory-startup --disable-autoexec examples/gnm/duel.blend --python-exit-code 1 -P examples/gnm/studio.py -- outputs/portraits --turn
ffmpeg -framerate 24 -i outputs/portraits/tuyet-lan-%03d.png -framerate 24 -i outputs/portraits/hong-lien-%03d.png -filter_complex hstack -c:v libx264 -crf 15 -pix_fmt yuv420p -movflags +faststart outputs/turn.mp4
```

## Fit the heads again from images

The original fit used Google GLR for landmarks, GMR for per-view estimates and GNM Head v4 for the neutral geometry. The frontal view has weight 2, each three-quarter view 1.5 and each profile 0.5. The skin atlas is 2048 × 2048. Hair masks exclude strands from the bake. Unseen regions use estimated skin color. The iris shader infers missing pigment from each calibrated disc. Neck geometry tapers inside the collar and overlaps the body, so extreme poses may need local adjustment.

Follow the [fitting guide](../../skills/generate3danimation/references/face-workflow.md) to install the external `face_workflow` package and its dependencies. Run the following in the fitting environment with a fresh output directory. For Hồng Liên, replace every `tuyet-lan` with `hong-lien`. For other characters, provide their own views, masks and eye measurements.

```sh
python skills/generate3danimation/scripts/fetch_gnm.py --models ../models
python skills/generate3danimation/scripts/prepare_face.py --workflow ../image-to-face-unity --models ../models --work ../cast/tuyet-lan --views examples/gnm/tuyet-lan/views/views.json --masks examples/gnm/tuyet-lan/masks --eyes examples/gnm/tuyet-lan/views/eyes.json --size 2048 --iris --openxr ../models/gnm_openxr_head.npz
```

To use both new fits, copy [design.json](design.json) into `../cast/` and point the duel command at that copy. The two folders must sit beside it. The published compact bundles omit the model weights, fitting code, identity coefficients and intermediate estimates. See [asset credits and license](NOTICE.md) for redistribution notices.
