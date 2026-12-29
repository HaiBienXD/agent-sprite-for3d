<h1 align="center">Agent Sprite For3D</h1>

<p align="center">Turn character art into editable Blender rigs and animated GLB files.</p>

<p align="center">
  <a href="#quick-start"><b>Quick start</b></a> &nbsp; · &nbsp;
  <a href="examples/gnm">Twin Moons</a> &nbsp; · &nbsp;
  <a href="skills/generate3dmodel/SKILL.md">Modeling</a> &nbsp; · &nbsp;
  <a href="skills/generate3danimation/SKILL.md">Animation</a> &nbsp; · &nbsp;
  <a href="docs/vi.md">Tiếng Việt</a>
</p>

[![Tuyết Lan and Hồng Liên clash beneath the moon, take flight and summon a ring of swords. Watch Twin Moons in 1080p.](examples/gnm/duel.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/duel.mp4)

<p align="center">
  <a href="https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/duel.mp4"><b>Watch with sound · 1080p</b></a> &nbsp; · &nbsp;
  <a href="examples/gnm/duel.blend">Blender scene</a> &nbsp; · &nbsp;
  <a href="examples/gnm/duel.glb">Animated GLB</a>
</p>

## Twin Moons

Two drawings became a 7.5-second sword fight. Tuyết Lan and Hồng Liên each have a 66-bone rig and 68 facial controls. Open the Blender scene at frame **17** to edit the first blade clash. The GLB keeps both fighters in sync in one clip. The courtyard, cameras and spells stay in Blender.

[![Crossed silk collars, cloud and phoenix embroidery, and jeweled belts on the two fighters](examples/gnm/outfit-silk.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/orbit.mp4)

| Explore | Open |
| --- | --- |
| Character rigs | [Tuyết Lan](examples/gnm/fighter-a.glb) · [Hồng Liên](examples/gnm/fighter-b.glb) · [360° view](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/gnm/orbit.mp4) |
| Clothing and armor | [Wardrobe](examples/gnm/wardrobe.blend) · [Layer breakdown](examples/gnm/outfit-layers.webp) · [Back view](examples/gnm/outfit-back.webp) |
| Face, body and hair | [Fitting room](examples/gnm/figure.blend) · [Facial controls](examples/gnm#edit-the-performance) · [Hair guides](examples/gnm#shape-the-hair) |

## Quick start

Install Python 3.10+ and Blender with glTF export. [Download the project](https://github.com/HaiBienXD/agent-sprite-for3d/archive/refs/heads/main.zip) or clone it, then run this command from the repository root. Choose a fresh output directory each time.

```sh
python skills/generate3danimation/scripts/forge3d.py duel examples/twin-moons/tuyet-lan.png examples/twin-moons/hong-lien.png --human --design examples/gnm/design.json --silk --output-dir outputs/gnm
```

Open `outputs/gnm/duel.blend` and press **Space**, or import `duel.glb` into your engine. Add `--video` to render the fight with sound using FFmpeg. The [included fits](examples/gnm#rebuild-from-the-included-fits) work offline. Fitting new faces from several views needs [additional tools and weights](skills/generate3danimation/references/face-workflow.md).

## Bring your own character

Use a full-length front view with the arms clear of the torso and the legs apart. For two new characters, supply both images in order. Use your own [design settings](skills/generate3danimation/references/humans.md) for the face, hair, body and clothing. The sample design includes the faces of the two showcased fighters.

```sh
python skills/generate3dmodel/scripts/forge_model.py image hero.png --human --output-dir outputs/model
python skills/generate3danimation/scripts/forge3d.py image hero.png --human --output-dir outputs/hero
python skills/generate3danimation/scripts/forge3d.py duel hero.png rival.png --human --silk --output-dir outputs/fight
```

To use an assistant, install both [skill folders](skills) side by side. Start a new session, attach your drawings and try this prompt.

> Use $generate3danimation to build these two characters, rig them and stage a xianxia duel. Keep their costumes editable and export the Blender scene and animated GLB.

For creatures, sprites, existing rigs and custom skeletons, see [other workflows](docs/workflows.md). The command-line tools run locally without an AI account. Set `BLENDER_BIN` or `FFMPEG_BIN` to select a specific executable.

## License

[MIT](LICENSE) covers the code, documentation and original examples. Keep the [GNM notices](examples/gnm/NOTICE.md) and [Apache 2.0 license](examples/gnm/Apache-2.0.txt) with the fitted heads. The [MakeHuman body assets](skills/generate3danimation/assets/figure) are CC0. Your own artwork remains yours.

[Source artwork](docs/artwork.md) · [Earlier demos](docs/archive.md)
