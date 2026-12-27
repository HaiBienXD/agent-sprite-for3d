# Moonlit Duel

[![Jade and Ember fighting in the Court of the Moon](duel.webp)](https://raw.githubusercontent.com/HaiBienXD/agent-sprite-for3d/main/examples/duel/duel.mp4)

[1080p film with stereo effects](duel.mp4) · [Blender scene](duel.blend) · [Animated GLB](duel.glb) · [Frame markers](duel.json)

Open the scene and press Shift + Left Arrow to return to the start. The camera opens on the first clash. Use the timeline markers to jump between the three sequences. For the final lighting and glow, render a frame with F12.

| Frames at 24 fps | Sequence | What to change |
| --- | --- | --- |
| 1–47 | Crossing blades | Edit the approach and follow-through in `DUEL`. The two sword tips aim through shared contact points in `HITS`. |
| 48–107 | Sword flight | The Sword bone leaves the hand, carries its owner aloft, then snaps back for the midair clash. Change the ride window in `pose`. |
| 108–180 | Thirteen swords | `CAST` and `WARD` separate the attacker's motion from the defender's. The first projectiles reach the shield at frame 143. |

The film is 180 frames, or 7.5 seconds. Both fighters' first keys are at time zero in the GLB. The final pose lands at 179/24 seconds. Play the **Duel** clip once on the complete imported scene to preserve their positions and timing. The GLB includes the fighters, swords, hair and robe motion. The environment, camera, glow, spell effects and audio are separate.

## Build the source

Run from the repository root. These commands build both characters at rest and the animated scene independently.

```sh
python skills/generate3dmodel/scripts/forge_model.py cultivator --variant jade --output-dir outputs/jade
python skills/generate3dmodel/scripts/forge_model.py cultivator --variant ember --output-dir outputs/ember
python skills/generate3danimation/scripts/forge3d.py duel --output-dir outputs/duel
```

| Jade · Thanh Ngọc | Ember · Xích Diệm |
| :---: | :---: |
| [Poseable Blender file](jade/model.blend) · [GLB](jade/model.glb) | [Poseable Blender file](ember/model.blend) · [GLB](ember/model.glb) |

![Two original sword cultivators with their weapons at rest](characters.png)

- [Character construction](../../skills/generate3dmodel/scripts/cultivator.py) defines the human proportions, armor, costume layers, sword, hair, weights and skeleton. Both variants use the same joint conventions.
- [Choreography](../../skills/generate3danimation/scripts/duel/choreography.py) solves the legs and sword contacts. Adjust the [effects](../../skills/generate3danimation/scripts/duel/spirits.py) alongside the pose timings.
- [Camera and lighting setup](../../skills/generate3danimation/scripts/duel/scene.py) assembles the [arena](../../skills/generate3danimation/scripts/duel/arena.py) and sets the shot markers. [The exporter](../../skills/generate3danimation/scripts/duel/export_pair.py) verifies both travel tracks after writing the GLB.

## Render a new cut

Use a shell with Blender and FFmpeg on PATH. The following commands render the default 1280 × 720 scene, synthesize the [sound effects](foley.py) and combine the two tracks. For 1080p, set the resolution scale to 150% before rendering. To keep the original renders intact, use a new output folder for each cut.

```sh
blender -b --factory-startup --disable-autoexec outputs/duel/duel.blend -o //frames/duel_ -s 1 -e 180 -a
python examples/duel/foley.py outputs/duel/effects.wav
ffmpeg -framerate 24 -start_number 1 -i outputs/duel/frames/duel_%04d.png -i outputs/duel/effects.wav -c:v libx264 -crf 16 -pix_fmt yuv420p -c:a aac -b:a 224k -movflags +faststart outputs/duel/film.mp4
```

After changing poses in Blender, save a copy and export the edited performance from a fresh background session.

```sh
blender -b --factory-startup --disable-autoexec outputs/duel/edited.blend --python-exit-code 1 -P skills/generate3danimation/scripts/duel/export_pair.py -- outputs/duel/edited.glb
```

[Back to the skills](../../README.md)
