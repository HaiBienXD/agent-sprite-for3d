![Agent Sprite For3D — One drawing. Three dimensions. Editable Blender rigs and animated GLB](docs/hero.webp)

<p align="center">
  <a href="#quick-start"><b>Quick start</b></a> &nbsp; · &nbsp;
  <a href="#battle-dress"><b>Battle dress</b></a> &nbsp; · &nbsp;
  <a href="#strand-hair"><b>Strand hair</b></a> &nbsp; · &nbsp;
  <a href="#full-body-rigs"><b>Full-body rigs</b></a> &nbsp; · &nbsp;
  <a href="#five-view-faces">Five-view faces</a> &nbsp; · &nbsp;
  <a href="#layered-characters">Layered characters</a> &nbsp; · &nbsp;
  <a href="#twin-moons">Two images → one duel</a> &nbsp; · &nbsp;
  <a href="#moonlit-duel">Moonlit Duel</a> &nbsp; · &nbsp;
  <a href="#bring-your-own-character">Your character</a> &nbsp; · &nbsp;
  <a href="docs/vi.md">Tiếng Việt</a> &nbsp; · &nbsp;
  <a href="LICENSE">MIT</a>
</p>

**Turn a character drawing into a textured 3D mesh, fit a skeleton and export animation clips in one command.** Keep the Blender file to edit the rig. Take the GLB into your game. Both skills run locally with Python and Blender, with or without an AI assistant.

## Battle dress

[![Gold cloud scrolls and a lotus clasp on pale silk beside crimson phoenix embroidery and a ruby buckle](examples/gnm/outfit-silk.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/orbit.mp4)

**[Edit the outfits in Blender](examples/gnm/wardrobe.blend)** · [Layer breakdown](examples/gnm/outfit-layers.webp) · [Front](examples/gnm/outfit-pair.webp) · [Back](examples/gnm/outfit-back.webp) · [360° turntable](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/orbit.mp4) · [Duel](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/duel.mp4) · [Animated GLB](examples/gnm/duel.glb)

Open the **Silk** collection to change the crossed collar, sleeves, flared skirt or long back panels. Expand **Metalwork** to swap the clasp, bracers, shoulder plates or boots. The raised embroidery follows the folds. Four bones let the long panels trail behind the waist as each fighter turns.

For a new martial robe, set `"attire": {"motif": "cloud", "folds": 1, "train": 0.86}` in the character’s [design](examples/gnm/design.json). Choose `flame` for the second embroidery pattern or set `train` to zero for the short silhouette. [Outfit settings](skills/generate3danimation/references/humans.md#fit-the-outfit) · [Render the collection](examples/gnm#edit-the-outfits)

## Strand hair

[![A full rotation of Tuyết Lan’s silver cascade and Hồng Liên’s high ponytail](examples/gnm/hair-turn.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/hair.mp4)

**[Comb individual strands in Blender](examples/gnm/hair.blend)** · [Full-resolution portrait](examples/gnm/hair.webp) · [Hairline detail](examples/gnm/hair-detail.webp) · [Hair controls](examples/gnm#shape-the-hair) · [Blender scene](examples/gnm/duel.blend) · [Sword fight in 1080p](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/duel.mp4) · [Animated GLB](examples/gnm/duel.glb)

This earlier studio study shows the original tunics. Tuyết Lan’s loose silver hair falls over her shoulders. Hồng Liên’s high ponytail follows her turns with a sharper swing. Both styles grow from guides fitted to the face. The close-up uses **77,888 individual curves** across the two characters. Open **hair.blend** to sculpt the strands in a still pose. In **duel.blend**, select **Fighter.A Strands** or **Fighter.B Strands** to change their density and thickness throughout the animation.

For your own drawing, add `"groom": {"strands": 32}` to a [human design](skills/generate3danimation/references/humans.md#fit-the-hair). Use `--silk` for the duel to animate the long hair. Each game rig carries six hair bones, textured locks and fine mesh wisps. The extra curves stay in Blender.

## Full-body rigs

<table>
<tr>
<td width="48%"><a href="https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/orbit.mp4"><img src="examples/gnm/orbit.webp" alt="The two dressed characters turning in the studio"></a></td>
<td width="52%"><a href="examples/gnm/tuyet-lan/figure.webp"><img src="examples/gnm/tuyet-lan/figure.webp" alt="Tuyết Lan in lotus armor and three views of the fitted body"></a><br><a href="examples/gnm/hong-lien/figure.webp"><img src="examples/gnm/hong-lien/figure.webp" alt="Hồng Liên in phoenix armor and three views of the fitted body"></a></td>
</tr>
</table>

**[Open the fitting room in Blender](examples/gnm/figure.blend)** · [360° turntable](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/orbit.mp4) · [Tuyết Lan GLB](examples/gnm/fighter-a.glb) · [Hồng Liên GLB](examples/gnm/fighter-b.glb)

The same character can go from a fitted training suit to embroidered battle dress. In **figure.blend**, expand either character in the Outliner and check **Battle dress** to add the outfit. The shoulders, torso and legs share a continuous surface. Each hand has 15 finger bones. Both characters retain their five-view faces.

Use `"anatomy": {}` inside a `--human` design for the fitted adult body. Adjust the [frame, muscle, waist and hip settings](skills/generate3danimation/references/humans.md#fit-the-body-before-the-outfit) per character. Set `"brocade": true` for silk panels and raised embroidery. The [bundled CC0 body data](skills/generate3danimation/assets/figure) works offline.

## Five-view faces

[![Tuyết Lan and Hồng Liên turn and blink in a close-up rendered from the fitted 3D heads](examples/gnm/turn.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/turn.mp4)

**[Watch the duel in 1080p](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/duel.mp4)** · [Open the Blender scene](examples/gnm/duel.blend) · [Animated GLB](examples/gnm/duel.glb) · [Tuyết Lan](examples/gnm/fighter-a.glb) · [Hồng Liên](examples/gnm/fighter-b.glb)

We generated five views of each swordswoman from the [original portraits](examples/human/portraits.png) and fitted two separate GNM heads. Each has a 2K skin texture, independently moving eyes and 68 facial shape keys. The studio shot above shows the original face study before the strand and outfit updates. In Blender, select **Fighter.A Portrait** and scrub to frame **23** to see Tuyết Lan blink. Hồng Liên follows at **25**.

[See the ten input images and rebuild the scene](examples/gnm) with the included head meshes. You only need the pretrained models to fit a new face. [GNM asset credits and license](examples/gnm/NOTICE.md).

## Layered characters

[![Tuyết Lan and Hồng Liên face off in a moonlit courtyard, trade sword blows and summon a flight of blades.](examples/human/duel.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/human/duel.mp4)

**[Watch the portrait-based version in 1080p](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/human/duel.mp4)** · [Edit in Blender](examples/human/duel.blend) · [Animated GLB](examples/human/duel.glb) · [Tuyết Lan](examples/human/fighter-a.glb) · [Hồng Liên](examples/human/fighter-b.glb)

[![Tuyết Lan and Hồng Liên glance at each other and blink in a close-up from their Blender rigs.](examples/human/gaze.webp)](examples/human)

**Watch the eyes lead the turn.** Set `"eye_rig": true` in a human [design](examples/human/design.json) for two modeled eyes that rotate inside the lids. In the duel, each fighter tracks her opponent. The close-up above is a separate studio take using those same bones. [See the full portraits and sword grip](examples/human/details.webp).

Tuyết Lan wears overlapping lotus petals. Hồng Liên wears gold phoenix feathers. Their armor moves with the upper arms so they can raise a sword without lifting the whole collar. Pause at **frame 17** for the grip and **108** for Tuyết Lan’s casting gesture.

Open the Blender scene and search the Outliner for **Fighter.A**. Hide her armor, take off the crown or change the hair. A complete rigged figure stays underneath. Each fighter has **15 separate meshes and 62 bones**, including three bones per finger and controls for each eye, eyelid, brow and the jaw. The long hair and streamers move together on the silk rig.

![Tuyết Lan shown as the same model with progressively more layers visible, from fitted base suit through hair, tunic and armor](examples/human/tuyet-lan.webp)

The `--human` builder measures a full-length front view and constructs the body around the joints. A vision assistant can write a [design file](examples/human/design.json) for each character’s proportions, hair and equipment. One drawing per person is enough to start. For the close-ups here, we also generated a [portrait sheet](examples/human/portraits.png) from the two drawings and aligned the eyes, nose, lips and chin to the modeled faces. [Compare the two versions](examples/human/before-after.webp).

```sh
python skills/generate3danimation/scripts/forge3d.py duel examples/twin-moons/tuyet-lan.png examples/twin-moons/hong-lien.png --human --design examples/human/design.json --silk --output-dir outputs/layered
```

Add `--video` to render. For one person, run `image hero.png --human --output-dir outputs/hero` with the animation skill for a 53-bone rig, or the modeling skill for separate unbound meshes. Start with a full-length front A-pose. Hidden anatomy and rear surfaces are estimates. Unusual clothing cuts and hairstyles may need further modeling.

**Already have five views or a fitted GNM head?** The optional [face workflow](skills/generate3danimation/references/face-workflow.md) reads a local neutral mesh, tiled color maps and optional expression controls. Use `"face": {"work":"head-a"}` in your design to attach the result. The fitting software and weights are separate. The video above uses the drawing and portrait route.

[Explore the layers and reproduce the renders](examples/human) · [Design fields and reference guide](skills/generate3danimation/references/humans.md)

## Twin Moons

[![Tuyết Lan and Hồng Liên collide in midair above a blossom court, then summon a formation of swords](examples/twin-moons/duel.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/twin-moons/duel.mp4)

**[1080p with sound](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/twin-moons/duel.mp4)** · [Edit the scene](examples/twin-moons/duel.blend) · [Animated pair](examples/twin-moons/duel.glb) · [Rig report](examples/twin-moons/duel.json)

<table>
<tr>
<td align="center"><img src="examples/twin-moons/tuyet-lan.png" width="180" alt="Tuyết Lan in white and azure"><br><b>Tuyết Lan</b><br><a href="examples/twin-moons/tuyet-lan.png">PNG</a> · <a href="examples/twin-moons/fighter-a.glb">Rigged GLB</a></td>
<td align="center"><img src="examples/twin-moons/hong-lien.png" width="180" alt="Hồng Liên in crimson and gold"><br><b>Hồng Liên</b><br><a href="examples/twin-moons/hong-lien.png">PNG</a> · <a href="examples/twin-moons/fighter-b.glb">Rigged GLB</a></td>
<td><b>These two drawings are the inputs.</b><br><br>Each fighter gets her own mesh, painted texture and fitted skeleton. The skill places a sword in each hand and adjusts the steps to bring both blades together.<br><br>Try the first impact at frame 17, sword flight at 64 and the shield at 148. Both fighters share one animation clip in the GLB. The petals, sword trails and spells live in Blender.</td>
</tr></table>

### Stage your own duel

Install Python 3.10+ and Blender with glTF export. From the repository root, replace the two paths below with your own images. Choose a new output folder for each run.

```sh
python skills/generate3danimation/scripts/forge3d.py duel examples/twin-moons/tuyet-lan.png examples/twin-moons/hong-lien.png --depth 1.2 --silk --output-dir outputs/twin-moons --video
```

- **Just the assets?** Leave off `--video`. The 1080p render with stereo effects requires FFmpeg with libx264 and AAC. Set `FFMPEG_BIN` if needed.
- **Preserve the costume?** Leave off `--silk`. It adds flowing sashes, head ribbons and a wraparound clothing texture for bipeds.
- **A creature versus a person?** Each image gets its own fit. A connected silhouette with no clear limbs hovers and commands a floating sword. Use `--shape free biped` to force this pairing. For two sword-wielding humanoids, use `--shape biped biped` and two front-facing A-poses with separated limbs.

[Two-image guide](skills/generate3danimation/references/duels.md) · [Source art and prompts](docs/artwork.md) · [How the choreography works](skills/generate3danimation/scripts/duel/choreography.py)

## Moonlit Duel

[![Two sword cultivators clash under the moon, fly on their blades, then summon thirteen swords against a glowing seal](examples/duel/duel.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/duel/duel.mp4)

**[Watch in 1080p with sound](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/duel/duel.mp4)** · [Editable scene](examples/duel/duel.blend) · [Both fighters in one animated GLB](examples/duel/duel.glb) · [Rebuild the film](examples/duel/README.md)

Two original sword cultivators meet in the Court of the Moon. Scrub to **frame 17** for the first clash, **64** for sword flight or **148** for the thirteen-blade formation. Both 23-bone characters are built in code, with separate controls for hair, robes and swords. The camera, arena and spells live in Blender. The GLB keeps both fighters in sync in a single `Duel` clip.

<details>
<summary><b>Download the individual fighters</b></summary>

<p align="center"><img src="examples/duel/characters.png" width="500" alt="Jade wears white and teal. Ember wears crimson and black."></p>

| Character | Poseable model | Game asset |
| --- | --- | --- |
| Jade · Thanh Ngọc | [Blender](examples/duel/jade/model.blend) | [GLB](examples/duel/jade/model.glb) |
| Ember · Xích Diệm | [Blender](examples/duel/ember/model.blend) | [GLB](examples/duel/ember/model.glb) |

</details>

## Quick start

Install Python 3.10+ and Blender with its glTF exporter. Clone this repository or [download the ZIP](https://github.com/HaiBienXD/agent-sprite-for3d/archive/refs/heads/main.zip). Open a terminal in the repository folder and try Pip.

```sh
python skills/generate3danimation/scripts/forge3d.py image examples/pip/pip.png --output-dir outputs/pip --preview Walk
```

| 1 · Drawing | 2 · Fitted skeleton | 3 · Walk | 4 · Wave |
| :---: | :---: | :---: | :---: |
| ![Pip the cat astronaut standing in an A-pose](examples/pip/pip.png) | ![Fitted joints overlaid on Pip](examples/pip/rig.png) | ![Pip walking](examples/pip/Walk.webp) | ![Pip waving](examples/pip/Wave.webp) |

**[Open Pip in Blender](examples/pip/animation.blend)** · [Animated GLB](examples/pip/animation.glb) · [Motion keys](examples/pip/motion.json) · [Timing and checks](examples/pip/animation.json)

Open `outputs/pip/animation.blend` and press Space. Switch actions in the Action Editor. In your engine, loop Idle and Walk, play Wave once and use the walk speed in `animation.json` for in-place travel. Pip moves at about **0.577 m/s**. Each run needs a fresh output directory.

### Use the skills with an assistant

Copy **both folders** in [skills](skills) side by side into your assistant's skills directory. Start a new session, attach the artwork and try one of these prompts. If your assistant can read files and run commands, you can also point it directly to the two instruction files.

| Skill | Try asking |
| --- | --- |
| [`$generate3dmodel`](skills/generate3dmodel/SKILL.md) | “Build a textured 3D model from this drawing. Give me the editable Blender mesh and a static GLB.” |
| [`$generate3danimation`](skills/generate3danimation/SKILL.md) | “Use my drawing to model, rig and animate this character. Check the joints, render a preview and export the Blender file and animated GLB.” |
| Two images | “Use $generate3danimation to rig both attached characters and stage a xianxia duel. Give me the video, Blender scene and animated GLB.” |
| Both skills | “Rebuild Moonlit Duel. Show me the first sword clash and export both fighters together.” |

No provider account, model weights, GPU or extra Python packages are required for the skills. Set `BLENDER_BIN` to a specific Blender executable if automatic discovery misses your installation.

## Bring your own character

| Starting point | What the tools do |
| --- | --- |
| A person with a clear face and separated limbs | Use `--human` for a body, separate garments, hair, facial controls and articulated fingers. |
| One front-facing figure with gaps under the arms and between the legs | Fit a 16-bone biped and generate Idle, Walk and Wave. Use `--shape biped` to require that fit. |
| A fish, ghost or other connected silhouette | Fit a flexible four-bone spine and generate Idle and Sway. Use `--shape free` to select this directly. |
| Unbound mesh | Bind the visible meshes to a spine or supply a [custom skeleton](skills/generate3danimation/references/fitting.md) with `--layout`. |
| Existing rig | Inspect joint axes and names. Generate starter loops, select existing actions or write [custom motion](skills/generate3danimation/references/motion.md) with `--spec`. |

Use one full-body subject on a transparent or plain contrasting background. Without `--human`, the image tool builds rounded geometry from the outline and maps the artwork to the front. **Thickness and back colors are estimates.** Adjust `--depth` and inspect the model from the side. Overlapping limbs, hidden details and complex creatures can need a custom layout, new reference views or hand modeling.

| Fin · flexible spine | Courier · mechanical joints |
| :---: | :---: |
| ![A turquoise whale swimming](examples/fin/Sway.webp) | ![A robot courier waving](examples/courier/Wave.webp) |
| [Drawing](examples/fin/fin.png) · [Blender](examples/fin/animation.blend) · [GLB](examples/fin/animation.glb) | [Blender](examples/courier/animation.blend) · [GLB](examples/courier/animation.glb) · [Walk](examples/courier/Walk.webp) |

<details>
<summary><b>More commands</b> · model only, rig a mesh, reuse a rig, build the duel</summary>

```sh
python skills/generate3dmodel/scripts/forge_model.py image examples/fin/fin.png --output-dir outputs/fin
python skills/generate3danimation/scripts/forge3d.py bind outputs/fin/model.glb --output-dir outputs/swim
python skills/generate3danimation/scripts/forge3d.py inspect examples/courier/animation.glb
python skills/generate3danimation/scripts/forge3d.py build examples/courier/animation.blend --action Walk --loop Walk --action Wave --output-dir outputs/selected
python skills/generate3danimation/scripts/forge3d.py build examples/duel/jade/model.glb --auto --output-dir outputs/jade
python skills/generate3danimation/scripts/forge3d.py duel --output-dir outputs/duel
```

The importer supports Blender, GLB, glTF and FBX. Unbound meshes can also use OBJ. For scenes with multiple rigs, select one with `--rig`. The dedicated duel command handles both fighters. Bake complex constraints and layered animation in a working copy before exporting. Independent props, dynamic cloth and morph animation need separate handling.

</details>

## Compatibility and checks

Tested on Windows with Blender **3.6.23**, **4.5.2** and **5.1.2**. The launchers inspect available exporter features. Other builds depend on their Python and glTF APIs. The included Blender files were saved in 4.5.2. Rebuild from source if your version cannot open them.

The animation exporter reads back the GLB and checks the skin, action names, timing, joint movement, transforms and loop closure. Run the integration suite with `python -m unittest discover -s tests -v`. Check contacts and silhouette in your target engine before shipping.

## License

The [MIT license](LICENSE) covers the skills, code, documentation and original examples, including the drawings, models, animation and film assets, to the extent of the rights held by the project. Keep the copyright and license notice with redistributed copies or substantial portions. You retain your rights in your own inputs. Check permissions for any third-party artwork you supply, since those images are embedded in the exports.

The fitted head assets under `examples/gnm` also include Google GNM geometry, UV layouts and expression data. Keep the [GNM notices](examples/gnm/NOTICE.md) and [Apache 2.0 license](examples/gnm/Apache-2.0.txt) with those assets.

The fitted body uses [MakeHuman graphics assets under CC0 1.0](skills/generate3danimation/assets/figure/README.md).

[Reference artwork and prompts](docs/artwork.md) · [Rig fitting](skills/generate3danimation/references/fitting.md) · [Motion format](skills/generate3danimation/references/motion.md) · [MIT license](LICENSE)
