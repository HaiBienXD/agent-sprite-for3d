# Other workflows

[Project home](../README.md) · [Twin Moons](../examples/gnm) · [Earlier demos](archive.md)

| Starting point | What the tools do |
| --- | --- |
| A person with a clear face and separated limbs | Use `--human` for a body, separate garments, hair, facial controls and articulated fingers. |
| A person who carries a sword | Add `--sword` to `--human` for Idle, Walk, Guard, Run and Combo with moving hair and cloth. See [Tuyết Lan's moves](../examples/gnm#sword-moves). |
| One front-facing figure with gaps under the arms and between the legs | Fit a 16-bone biped and generate Idle, Walk and Wave. Use `--shape biped` to require that fit. |
| A fish, ghost or other connected silhouette | Fit a flexible four-bone spine and generate Idle and Sway. Use `--shape free` to select this directly. |
| Unbound mesh | Bind the visible meshes to a spine or supply a [custom skeleton](../skills/generate3danimation/references/fitting.md) with `--layout`. |
| Existing rig | Inspect joint axes and names. Generate starter loops, select existing actions or write [custom motion](../skills/generate3danimation/references/motion.md) with `--spec`. |

Use one full-body subject on a transparent or plain contrasting background. Without `--human`, the image tool builds rounded geometry from the outline and maps the artwork to the front. **Thickness and back colors are estimates.** Adjust `--depth` and inspect the model from the side. Overlapping limbs, hidden details and complex creatures can need a custom layout, new reference views or hand modeling.

## Commands

Run from the repository root. Use a new output directory for each run. Here are examples for a simple biped, static model, unbound mesh, existing rig and procedural duel.

```sh
python skills/generate3danimation/scripts/forge3d.py image examples/pip/pip.png --output-dir outputs/pip --preview Walk
python skills/generate3dmodel/scripts/forge_model.py image examples/fin/fin.png --output-dir outputs/fin
python skills/generate3danimation/scripts/forge3d.py bind outputs/fin/model.glb --output-dir outputs/swim
python skills/generate3danimation/scripts/forge3d.py inspect examples/courier/animation.glb
python skills/generate3danimation/scripts/forge3d.py build examples/courier/animation.blend --action Walk --loop Walk --action Wave --output-dir outputs/selected
python skills/generate3danimation/scripts/forge3d.py build examples/duel/jade/model.glb --auto --output-dir outputs/jade
python skills/generate3danimation/scripts/forge3d.py duel --output-dir outputs/duel
```

The importer supports Blender, GLB, glTF and FBX. Unbound meshes can also use OBJ. For scenes with multiple rigs, select one with `--rig`. The dedicated duel command handles both fighters. Bake complex constraints and layered animation in a working copy before exporting. Independent props, dynamic cloth and morph animation need separate handling.

## Mixing characters

For a creature and a person, run the [two-image duel](../skills/generate3danimation/references/duels.md) without `--human`. Use `--shape free biped` to give the first character a flexible spine and the second a humanoid skeleton.

```sh
python skills/generate3danimation/scripts/forge3d.py duel examples/fin/fin.png examples/pip/pip.png --shape free biped --output-dir outputs/mixed
```

## Compatibility and checks

Earlier builds ran on Windows with Blender **3.6.23**, **4.5.2** and **5.1.2**. The current Twin Moons scene was built in **4.5.2**. Individual hair curves require Blender 4.0 or newer. The launchers inspect available exporter features. Other builds depend on their Python and glTF APIs. The included Blender files were saved in 4.5.2. Rebuild from source if your version cannot open them.

The animation exporter reads back the GLB and checks the skin, action names, timing, joint movement, transforms and loop closure. Run the integration suite with `python -m unittest discover -s tests -v`. Check contacts and silhouette in your target engine before shipping.
