# Twin Moons · Layered edition

[Watch the duel](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/human/duel.mp4) · [Blender](duel.blend) · [Animated GLB](duel.glb) · [Tuyết Lan](fighter-a.glb) · [Hồng Liên](fighter-b.glb)

![Portraits, sword grip at frame 17 and casting hand at frame 130](details.webp)

## Inside the models

Each row shows the same rest mesh with more layers visible. The first figure wears a plain foundation suit. Next come hair, trousers and boots, then the tunic and bracers. The last figure adds shoulder armor, belt, crown and earrings. Open the scene and filter the Outliner by `Fighter.A` or `Fighter.B` to edit the pieces. The sword and streamers have their own meshes and controls.

### Tuyết Lan · [Source drawing](../twin-moons/tuyet-lan.png)

![Four stages of Tuyết Lan’s model](tuyet-lan.webp)

### Hồng Liên · [Source drawing](../twin-moons/hong-lien.png)

![Four stages of Hồng Liên’s model](hong-lien.webp)

## Rebuild

From the repository root, run the following command with Blender and Python 3.10 or later. The optional film render needs FFmpeg.

```sh
python skills/generate3danimation/scripts/forge3d.py duel examples/twin-moons/tuyet-lan.png examples/twin-moons/hong-lien.png --human --design examples/human/design.json --silk --video --output-dir outputs/layered
```

To render the layer studies and finger close-ups separately, use a background Blender session.

```sh
blender -b --factory-startup --disable-autoexec outputs/layered/duel.blend -P examples/human/studio.py -- outputs/studies
```

[Design choices](design.json) · [Supported fields and limits](../../skills/generate3danimation/references/humans.md) · [Parts and timing](duel.json) · [MIT license](../../LICENSE)
