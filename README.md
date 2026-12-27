![Agent Sprite For3D — One drawing. Three dimensions. Editable Blender rigs and animated GLB](docs/hero.webp)

<p align="center">
  <a href="#quick-start"><b>Quick start</b></a> &nbsp; · &nbsp;
  <a href="#moonlit-duel">Xianxia demo</a> &nbsp; · &nbsp;
  <a href="#bring-your-own-character">Your character</a> &nbsp; · &nbsp;
  <a href="docs/vi.md">Tiếng Việt</a> &nbsp; · &nbsp;
  <a href="LICENSE">MIT</a>
</p>

**Turn a character drawing into a textured 3D mesh, fit a skeleton and export animation clips in one command.** Keep the Blender file to edit the rig. Take the GLB into your game. Both skills run locally with Python and Blender, with or without an AI assistant.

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
| Both skills | “Rebuild Moonlit Duel. Show me the first sword clash and export both fighters together.” |

No provider account, model weights, GPU or extra Python packages are required for the skills. Set `BLENDER_BIN` to a specific Blender executable if automatic discovery misses your installation.

## Bring your own character

| Starting point | What the tools do |
| --- | --- |
| One front-facing figure with gaps under the arms and between the legs | Fit a 16-bone biped and generate Idle, Walk and Wave. Use `--shape biped` to require that fit. |
| A fish, ghost or other connected silhouette | Fit a flexible four-bone spine and generate Idle and Sway. Use `--shape free` to select this directly. |
| Unbound mesh | Bind the visible meshes to a spine or supply a [custom skeleton](skills/generate3danimation/references/fitting.md) with `--layout`. |
| Existing rig | Inspect joint axes and names. Generate starter loops, select existing actions or write [custom motion](skills/generate3danimation/references/motion.md) with `--spec`. |

Use one full-body subject on a transparent or plain contrasting background. The image tool builds rounded geometry from the outline and maps the artwork to the front. **Thickness and back colors are estimates.** Adjust `--depth` and inspect the model from the side. Overlapping limbs, hidden details and complex creatures can need a custom layout, new reference views or hand modeling.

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

[Reference artwork and prompts](docs/artwork.md) · [Rig fitting](skills/generate3danimation/references/fitting.md) · [Motion format](skills/generate3danimation/references/motion.md) · [MIT license](LICENSE)
