# Image and rig fitting

## Image input

Use an isolated character on transparent or solid contrasting background, with margin on all sides. The helper reads Blender-supported images, including PNG and JPEG. Transparent PNG is the most reliable. Work from the full-resolution local file. The original image is packed as a texture in the outputs.

The image route follows a connected silhouette, builds rounded front and rear surfaces, then assigns the visible artwork to the front and estimates rear colors. `--depth 0.7` makes a thinner model. The default is 1 and the range is 0.1–3. These are stylized approximations. A single view cannot recover hidden anatomy, the far side of an outfit or exact cross-sections. Check the sides and back.

| Reference | Choice | Motion |
| --- | --- | --- |
| Upright, facing the camera, with visible neck, hands and feet | `--shape biped` requires gaps between the legs and under both arms. Aim for a relaxed A-pose. | Idle, Walk and Wave. Check the stance foot against `speed_mps`. |
| Fish, ghost, soft toy or other connected shape | `--shape free` fits a four-bone chain along the longest dimension. | Idle and Sway, with motion delayed toward the tip. |
| Wings, branching limbs, tails or another custom skeleton | Use `--layout` and optionally `--spec`. | Provide keys matching the layout to move parts independently. |

Auto mode tries the biped and falls back to the spine. If arms overlap the torso, feet touch or a large prop hides a joint, change the pose on a working copy. A busy background, shadows or several subjects can prevent clean separation. Very thin details can merge or disappear at mesh resolution. Preserve recognizable clothing, palette and face. For a side-view quadruped, a profile can support a tail and visible legs. Use separated views or model the hidden limbs explicitly when independent locomotion is needed.

## Skeleton layout

Use this path for arbitrary proportions or anatomy. `image` with a custom layout uses one continuous silhouette. `bind` accepts unskinned meshes from OBJ, GLB, glTF, FBX or Blender. Limit the input scene to the intended character. The tool fits all visible meshes together. Exclude the environment in a working copy. For an existing rig use `build` instead.

```text
python "<skill-dir>/scripts/forge3d.py" image "fish.png" --layout "skeleton.json" --output-dir "fish-v1"
python "<skill-dir>/scripts/forge3d.py" bind "creature.glb" --layout "skeleton.json" --spec "motion.json" --output-dir "creature-v1"
```

Each head and tail is `[x, y, z]` in the combined world bounding box. Zero is the minimum on that axis, one the maximum. For a picture, X increases rightwards, Z increases upwards and Y runs from front to back. Position the bones inside the silhouette, usually near Y = 0.5. Define parents before children. Bone names are arbitrary and unique. For a fish facing left, a minimal `skeleton.json` could be

```json
{
  "bones": [
    {"name": "Body", "head": [0.1, 0.5, 0.5], "tail": [0.55, 0.5, 0.45]},
    {"name": "Tail", "parent": "Body", "head": [0.55, 0.5, 0.45], "tail": [0.9, 0.5, 0.7]}
  ]
}
```

Use the joint positions and orientations of the actual subject. Weights are distributed among up to four nearby bone segments. Check nearby disconnected parts and adjust weights in the editable copy when needed. The default motion bends the skeleton gently. For other movement, inspect the generated rig and use its exact names in [a motion spec](motion.md).
