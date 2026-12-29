# Local pose keys

`inspect` accepts .blend, .glb, .gltf and .fbx files. For each armature, check the bound meshes, parent chain, head and tail positions, and `axes`. Those three vectors give each bone's rest X, Y and Z directions in armature space. The bone points along local +Y. Imported rigs can have different rest axes even when the names match. Use the input file you inspected for the build.

## Minimal example

This nod fits the demo courier's `Head` bone. Save it as `nod.json` and run it against a demo build.

```json
{
  "fps": 24,
  "clips": [
    {
      "name": "Nod",
      "frames": 24,
      "loop": true,
      "bones": {
        "Head": {
          "rotation": [[0, 0, 0, 0], [6, -4, 0, 0], [11, 16, 0, 0], [18, -2, 0, 0], [24, 0, 0, 0]]
        }
      }
    }
  ]
}
```

```text
python "<skill-dir>/scripts/forge3d.py" build "courier/animation.blend" --spec "nod.json" --preview Nod --output-dir "courier-nod"
```

## Timing and transforms

- Each unique clip name becomes an action. Frame numbers are integers. At 24 fps a 1 s cycle has keys from 0 through 24 inclusive. The GLB includes the closing pose for interpolation. The looping PNG preview plays 0–23. One-shots include their final pose.
- Each channel is an increasing array of `[frame, x, y, z]` keys with explicit start and end. Use `rotation` for local XYZ degrees relative to rest and `location` for local offsets in Blender units. Either or both may be present. Use intermediate keys for turns beyond 180°. The helper converts keys to the bone's Blender rotation mode.
- Unspecified joints start at rest. A channel used by one clip is reset in the others to prevent pose leakage. For repeated motion, match the seam pose and the approach and departure velocities. Use `loop: false` when the root finishes at a different position.
- For travel, key an unconnected root or use in-place motion. On the courier, `"Root": {"location": [[0, 0, 0, 0], [24, 0, 0, 1]]}` moves one meter along world −Y in the neutral scene. An optional numeric clip field `speed_mps` records in-place travel speed for the engine. It does not move the rig.
- The manifest records engine playback intent. Set looping in the engine. When exporting existing actions, `--loop` verifies matching endpoints and records that intent. The exporter samples each action at the scene frame rate and shifts its start to zero in the GLB.
- For new actions the spec sets the output scene fps. Source actions in the editable copy keep their frame numbers. A same-name action is preserved under a `Source.` prefix. Existing NLA playback on the rig is disabled in the copy. Only the requested actions are included in the GLB.
- Use a working copy for rigs with driven controls, linked libraries or animation on non-skeletal objects. Ensure the deformation you want survives export. If a channel appears static, check for a connected child, a locked control or a constraint overriding the keyed pose.

## Solo sword moves

`image --human --sword` solves Idle, Walk, Guard, Run and Combo for the fitted proportions. Guard, Idle, Walk and Run loop in place. Walk and Run record their ground speed in `speed_mps`. Move the character at that speed in the engine or the feet will slide. Combo plays once, starts and ends in Guard and advances the `Root` by about two meters through three linked cuts and a full turn. It can start straight from the first frame of Guard. Blend back into Guard over about 0.3 s, because the train is still falling when the body has settled.

[swordplay.py](../scripts/swordplay.py) holds the poses. Change a stance or cut there, in a project copy:

- `GUARD` and `IDLE` are single poses. `COMBO` lists keys for each control as `[frame, values]`. Frames are at 30 fps.
- `foot.R` and `foot.L` place the ball of the foot as sideways, ahead, lift, heading and heel pitch. In `steps`, give the lift-off and landing frames of each step. A planted foot stays fixed in the world.
- `hand.R` and `hand.L` are measured from the middle of the collar as sideways, ahead and up. Keep a cutting hand well in front so that the arm can extend.
- `blade` is a heading and elevation. Heading 0 points ahead, positive turns left, and an elevation above 90 tips the blade back over the shoulder. Let the blade trail the hand into a cut. `elbow.R` is a preference. The solver circles the elbow and rolls the forearm to suit the blade over the whole clip.

Hair and cloth are keyed after the clips by [human_flow.py](../scripts/human_flow.py). It also runs on your own `--spec` for an armed character, so leave out hair and cloth bones to have them follow. A chain that you key yourself is left alone. `speed_mps` on an in-place clip supplies the headwind. The panels avoid the legs, each other and the floor. This is a chain simulation without collisions against the arms or the sword.

Check each new attack from the front, the side and behind. Look at the wrist in the fastest frames, the pommel against the skirt, and the panels through a turn or a deep lunge.
