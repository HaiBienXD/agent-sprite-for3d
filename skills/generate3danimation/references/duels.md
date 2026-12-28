# Two drawings on one stage

Start with one file per fighter. Inputs can have different dimensions, styles and body plans. Keep the originals. If the request specifies who summons the formation, put that character first.

For two people, follow [layered humans](humans.md) and add `--human --design "pair.json"`. Pass two designs in input order. The two-image command checks every exported layer against its character's armature.

## Prepare each reference independently

- Inspect the complete silhouette and the background. Use transparent PNG or a plain contrasting background. Preserve the distinct face, palette, clothing and proportions. Avoid shadows joined to the feet, detached objects, other characters, swords already in hand and scenery.
- For a figure with arms and legs, aim for an upright front view with a visible neck, relaxed fists near hip height and open space around both arms and between the legs. Choose `--shape biped biped` to require two hand-held weapons.
- For a portrait, long skirt, overlapping limbs or a busy background, use an available image editor to make a separate full-body rigging reference from that specific image when appropriate. Keep A and B separate. Preserve recognizable features, reveal each limb and remove the background. Describe which parts were inferred. If the missing details cannot be recovered to the requested fidelity, ask for a clearer view.
- Other silhouettes can use a flexible spine and a floating spirit weapon. They turn and bend while hovering. A single profile retains its original painted side. For independent wings, legs or tentacles, plan a custom rig and retarget the choreography in Blender.

## Build and review

Pass the two paths together. The skill uses the sibling `generate3dmodel` scripts for swords and optional cloth. No fixed character names or online model provider are needed.

```text
python "<skill-dir>/scripts/forge3d.py" duel "a.png" "b.png" --output-dir "fight-v1"
python "<skill-dir>/scripts/forge3d.py" duel "a.png" "b.png" --shape biped auto --depth 1.2 --silk --video --output-dir "fight-v2"
```

1. With no override, each input independently picks a biped or spine. To force one side, supply **two** values to `--shape`, each of `auto`, `biped` or `free`. Check both entries in `duel.json` under `sources`. If a human gets a floating sword unintentionally, fix that reference before accepting the result.
2. Adjust `--depth` between 0.1 and 3 for both meshes. A single image supplies the visible texture. Side and rear surfaces are estimates. For an embellished xianxia costume, `--silk` adds blue and red trailing panels and head ribbons to bipeds, and repeats the painted clothing around their backs. Leave it off to keep the original costume.
3. Use `--video` for the 1080p MP4 with stereo effects. The encoder needs FFmpeg with H.264 via libx264 and AAC. It checks `FFMPEG_BIN`, PATH and the optional imageio-ffmpeg package. If unavailable, deliver the editable assets first and explain the missing encoder. Rendering may take time on CPU.
4. Reopen `duel.blend` and inspect the identities, grips, feet and silhouettes at the locks (17, 32, 82), flight (64) and shield impact (148). The camera, light, spells and scenery are editable. The linked single clip in `duel.glb` drives both fighters over the same time interval. Play it once on the complete imported scene. Each of `fighter-a.glb` and `fighter-b.glb` is a separate rigged model at rest.
5. Deliver the scene, paired GLB, two models, timing manifest and any requested film. Reference art is embedded in the outputs. Tell the user about any reconstruction, costume or shape assumptions.
