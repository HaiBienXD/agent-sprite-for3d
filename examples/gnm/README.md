# Twin Moons · Battle dress, strand hair and five-view faces

[![Detail of the crossed collars, raised thread, gemstone belts, flame embroidery and cloud scrolls](outfit-silk.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/orbit.mp4)

**[Open the wardrobe](wardrobe.blend)** · [Turntable](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/orbit.mp4) · [Fight in 1080p](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/duel.mp4) · [Blender animation](duel.blend) · [Animated GLB](duel.glb)

## Edit the outfits

| Front | Back |
| --- | --- |
| [![Tuyết Lan wears a lotus clasp. Hồng Liên wears a phoenix clasp.](outfit-pair.webp)](outfit-pair.webp) | [![Separate embroidered back panels and contrasting linings](outfit-back.webp)](outfit-back.webp) |

[![Both outfits build up from the training suit to the embroidered tunic, then the sash and train, then the armor](outfit-layers.webp)](wardrobe.blend)

The two [full-length drawings](../twin-moons) give the front silhouette and colors. The back panels, lining and hidden layers are inferred. The cloud design pairs pale jacquard with indigo satin. The flame design traces a phoenix in raised gold across a crimson lapel. Each outfit follows its own fitted body.

| Open | Use it for |
| --- | --- |
| [wardrobe.blend](wardrobe.blend) | Edit a posed, dressed pair in a lit studio. In **Silk**, select **Collar**, **Tunic**, **Sleeves**, **Skirt** or **Train**. **Metalwork** holds the shoulder armor, bracers, belt and boots. |
| [figure.blend](figure.blend) | Fit the garments in a neutral A-pose. Enable **Battle dress** in the Outliner. |
| [duel.blend](duel.blend) | Edit the actual performance. In Pose Mode, adjust **Robe.L** and **Robe.R** for the back panels, **RobeTip.L** and **RobeTip.R** for the delayed sweep of the hem. |
| [fighter-a.glb](fighter-a.glb) and [fighter-b.glb](fighter-b.glb) | Pose the individual characters in a game engine. The [pair](duel.glb) includes the fight. |

Each Blender file is independent. The embroidery and piping carry local skin weights. The short panels flex with the thighs. In a silk duel the long panels react to lunges and turns using four keyed bones. Check clearance when changing a deep crouch or a high kick.

Use [attire settings](../../skills/generate3danimation/references/humans.md#fit-the-outfit) in [design.json](design.json) for new artwork. Set `train` to 0 to match a short robe, or adjust it up to 1 for a longer sweep. The studio commands below start from the root of this repository. Leave off `--optix` to render on the CPU.

```sh
blender -b --factory-startup --disable-autoexec examples/gnm/duel.blend --python-exit-code 1 -P examples/gnm/wardrobe.py -- outputs/outfits --workshop
blender -b --factory-startup --disable-autoexec examples/gnm/duel.blend --python-exit-code 1 -P examples/gnm/wardrobe.py -- outputs/outfits --optix
blender -b --factory-startup --disable-autoexec examples/gnm/duel.blend --python-exit-code 1 -P examples/gnm/wardrobe.py -- outputs/outfits --optix --layers
ffmpeg -framerate 1 -i outputs/outfits/layer-%d.png -vf scale=850:850 -c:v libwebp_anim -quality 88 -loop 0 outputs/outfit-layers.webp
blender -b --factory-startup --disable-autoexec examples/gnm/duel.blend --python-exit-code 1 -P examples/gnm/wardrobe.py -- outputs/turn --optix --orbit
ffmpeg -framerate 24 -i outputs/turn/orbit-%03d.png -c:v libx264 -crf 15 -pix_fmt yuv420p -movflags +faststart outputs/orbit.mp4
```

## Hair study

The original hair portraits below retain the outfits from that stage of the project.

[![Tuyết Lan and Hồng Liên with individually shaded strands in Blender](hair.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/hair.mp4)

**[Watch the hair turntable](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/hair.mp4)** · [Sculpt the strands](hair.blend) · [Watch the duel](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/duel.mp4) · [Editable duel](duel.blend) · [Animated pair](duel.glb) · [Rig report](duel.json)

## Shape the hair

[![Hairline and temple strands rendered directly from the editable curve study](hair-detail.webp)](hair.blend)

The part follows the forehead and temples of each fitted head. Short fibers soften the hairline and frame the jaw. Tuyết Lan wears her silver hair in a wide cascade. Hồng Liên gathers her dark hair into a high ponytail. The long hair uses three pairs of bones per character. Each pair reacts to changes in head speed and direction, with the tips following a little later. These are keyed motions. Adjust them by hand for collisions in new poses.

| To edit | Open | What to select |
| --- | --- | --- |
| Individual curves | [hair.blend](hair.blend) | Select **Tuyết Lan • Strands** or **Hồng Liên • Strands**. Use the Comb brush in Sculpt Mode. This frozen studio pose has 36,448 and 41,440 native hair curves respectively. Edits stay in the portrait. |
| Shape at rest | [figure.blend](figure.blend) | Select **Fighter.A Hair** or **Fighter.B Hair**. In Edit Mode use the vertex groups **Select Roots**, **Select Forelocks**, **Select Knot** or **Select Lengths**. Move points without changing topology. |
| An animated hairstyle | [duel.blend](duel.blend) | Edit the same guide groups in the duel. On the **Strands** child, change **Strands per guide** and **Radius** in **Individual strands**. Each frame samples the posed mesh. Render in Cycles for the full density. |
| Hair in a game | [duel.glb](duel.glb) | The skinned locks, tapered mesh wisps, color and normal maps travel with the fighters. The extra Blender curves stay in the source project. |

In [design.json](design.json), `groom.strands` sets the number of curves per guide column. The still uses 32. The viewport uses at most two per column and the moving studio shot uses up to twelve. The [settings table](../../skills/generate3danimation/references/humans.md#fit-the-hair) covers the part, volume, length, wave and seed. The curve layer uses Geometry Nodes on Blender 4.0 or newer. This scene was made in Blender 4.5.2.

### Render and sculpt

Run from the project root. Leave off `--optix` for CPU rendering. Use new output directories to keep earlier edits.

```sh
blender -b --factory-startup --disable-autoexec examples/gnm/duel.blend --python-exit-code 1 -P examples/gnm/hair_studio.py -- outputs/salon --sculpt
blender -b --factory-startup --disable-autoexec examples/gnm/duel.blend --python-exit-code 1 -P examples/gnm/hair_studio.py -- outputs/portrait --optix
blender -b --factory-startup --disable-autoexec examples/gnm/duel.blend --python-exit-code 1 -P examples/gnm/hair_studio.py -- outputs/spin --optix --orbit
ffmpeg -framerate 24 -i outputs/spin/hair-%03d.png -c:v libx264 -crf 15 -pix_fmt yuv420p -movflags +faststart outputs/hair.mp4
```

## From training suit to battle dress

[![A full rotation of both dressed characters](orbit.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/orbit.mp4)

**[Edit both bodies in Blender](figure.blend)** · [Watch the turntable](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/orbit.mp4) · [Fit settings](design.json)

The fitting room opens with both fighters in an unanimated A-pose. Expand a character in the Outliner and check **Battle dress** to show the matching outfit. Toggle **Hair** separately to inspect the shoulders. For the rig, enable viewport overlays, select `Fighter.A` or `Fighter.B` and enter Pose Mode. The complete duel, including swords, streamers and animation, stays in [duel.blend](duel.blend).

![Tuyết Lan with lotus armor and three views in a training suit](tuyet-lan/figure.webp)

![Hồng Liên with phoenix armor and three views in a training suit](hong-lien/figure.webp)

The body starts from the [CC0 MakeHuman unitard](../../skills/generate3danimation/assets/figure). Each character's frame, muscle and waist settings are independent. Shoulder placement, arm direction, scale and hip spacing use the original full-body drawings. The torso and legs are continuous under the tunic. Hands and the fitted GNM heads attach separately. Hidden anatomy is estimated. The trousers share the leg weights and the tunics carry raised embroidery. The clothes are skinned meshes, so a deep bend can still need a local adjustment.

### Render your own figure study

Run from the repository root after rebuilding the duel. Use a new output directory. Omit `--optix` for CPU rendering. Use `--workshop` to save the fitting room, `--orbit` for the 120-frame rotation or neither to render the two figure sheets.

```sh
blender -b --factory-startup --disable-autoexec outputs/gnm/duel.blend --python-exit-code 1 -P examples/gnm/figure.py -- outputs/figures --workshop
blender -b --factory-startup --disable-autoexec outputs/gnm/duel.blend --python-exit-code 1 -P examples/gnm/figure.py -- outputs/figures --optix --orbit
ffmpeg -framerate 24 -i outputs/figures/orbit-%03d.png -c:v libx264 -crf 15 -pix_fmt yuv420p -movflags +faststart outputs/orbit.mp4
```

## The ten references

The [original portraits](../human/portraits.png) guided five newly generated images for each fictional character. From left to right, the nose points left in profile, left at three quarters, forward, right at three quarters and right in profile. Each set estimates how a single portrait might look from other angles. Lighting, ears and hairlines can vary between views.

Each comparison shows generated references above and Blender renders below. The facial studies show the original hair and neckline from the first GNM build. The new full-body rigs keep those head fits and use the updated clothing shown above.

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

Add `--video` for the fight. For the original face camera setup, run the following from the repository root. Add `--optix` after `--turn` on a supported GPU. Replace `--turn` with `--angles` to render the ten face angles with the current mesh hairstyle. Omit both to render only the two cover portraits.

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
