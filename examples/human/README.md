# Twin Moons · Layered edition

[Portrait pair](duelists.webp) · [Watch the duel](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/human/duel.mp4) · [Blender](duel.blend) · [Animated GLB](duel.glb) · [Tuyết Lan](fighter-a.glb) · [Hồng Liên](fighter-b.glb)

![Portraits, sword grip at frame 17 and casting hand at frame 130](details.webp)

## Eyes in motion

![The eyes lead a head turn, followed by a staggered blink and a return to center.](gaze.webp)

Each eye is an independently weighted globe. In Pose Mode, select `Eye.L` or `Eye.R`. Rotate around local Z to look sideways or local X to look up and down. In the film the two gaze directions come from the opponent's position. The studio shot above stages a slower glance to make the motion easy to see.

## From the drawing to a close-up

The original full-length [Tuyết Lan](../twin-moons/tuyet-lan.png) and [Hồng Liên](../twin-moons/hong-lien.png) drawings establish the body proportions, wardrobe colors and embroidery. The head mesh has a modeled brow, eye sockets, cheekbones, nose, lips and chin. The optional [portrait sheet](portraits.png) adds finer painted features. It was generated from the original drawings, so details missing from those drawings are interpretations.

![Tuyết Lan in the previous edition on the left and the updated edition on the right](before-after.webp)

The earlier version is on the left. The right shows the articulated eyes, longer hair, adjusted facial proportions and updated studio lighting. Both images are renders of the 3D model. The iris color is estimated from the portrait. The new geometry includes a lash line, an inner rim and separate eye surfaces. For an independently reconstructed head, see the [optional multi-view workflow](../../skills/generate3danimation/references/face-workflow.md).

## Inside the models

Each row shows the same underlying meshes as the costume is assembled. The first figure wears a plain foundation suit. Next come hair, trousers and boots, then the tunic and bracers. The last figure relaxes the arms and fingers and adds shoulder armor, belt, crown and earrings. Open the scene and filter the Outliner by `Fighter.A` or `Fighter.B` to edit the pieces. The sword and streamers have their own meshes and controls.

### Tuyết Lan · [Source drawing](../twin-moons/tuyet-lan.png)

![Four stages of Tuyết Lan’s model](tuyet-lan.webp)

### Hồng Liên · [Source drawing](../twin-moons/hong-lien.png)

![Four stages of Hồng Liên’s model](hong-lien.webp)

## Animation and game use

Open the Blender timeline at frames **1** and **108** for the two close-ups or **17**, **32** and **82** for sword contact. The animated GLB carries both characters and the synchronized motion. The courtyard, camera, particles and magical effects stay in Blender. The individual GLBs keep each skeleton ready to pose.

These are high-detail meshes for close-ups, around 175k and 181k source vertices respectively. Budget for seams and material splits on export. For a crowd or mobile game, create lower-detail meshes and bake the small ornaments. The two models share a portrait sheet. Use individual portrait files if separate exports must only contain one character’s artwork.

## Rebuild

From the repository root, run the following command with Blender and Python 3.10 or later. The optional film render needs FFmpeg.

```sh
python skills/generate3danimation/scripts/forge3d.py duel examples/twin-moons/tuyet-lan.png examples/twin-moons/hong-lien.png --human --design examples/human/design.json --silk --video --output-dir outputs/layered
```

To render the layer studies and finger close-ups separately, use a background Blender session.

```sh
blender -b --factory-startup --disable-autoexec outputs/layered/duel.blend -P examples/human/studio.py -- outputs/studies
```

To render the separate gaze study, run the following from the same directory.

```sh
blender -b --factory-startup --disable-autoexec outputs/layered/duel.blend -P examples/human/studio.py -- outputs/gaze --gaze
ffmpeg -framerate 16 -start_number 0 -i outputs/gaze/gaze-%03d.png -vf scale=1080:-2 -c:v libwebp_anim -quality 82 -loop 0 outputs/gaze.webp
```

[Design choices](design.json) · [Supported fields and limits](../../skills/generate3danimation/references/humans.md) · [Parts and timing](duel.json) · [MIT license](../../LICENSE)
