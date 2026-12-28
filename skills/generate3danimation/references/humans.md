# Build a layered human from artwork

Use the actual reference to choose proportions and parts. A front-facing human takes the `--human` route. Its generator measures landmarks and builds new cross sections around a skeleton, a separate head, hair, clothing and accessories. The source supplies the portrait and garment paint. The ordinary silhouette generator remains available for sprites, creatures and simple volume studies.

## Read the drawing before building

1. Inspect each image separately. Identify head shape, hairstyle, hair color, body build, sleeves, belt, hem, shoes, earrings, headpiece, shoulder armor and any distinctive asymmetry. Preserve the original. Use a clean, full-length front A-pose with an unobstructed face, separated hands and a gap between the legs. A head at least 100 pixels wide is a good target. The detector rejects heads narrower than 30 pixels.
2. Use other views, if available, to resolve hidden details visually. The measurement command takes one front view per character. For overlapping limbs, a long skirt or an action pose, prepare a separate unobstructed modeling view when possible. Keep a list of inferred details.
3. Write a project-local `design.json` based on what you see. Use one object for a single character, or an array of two independent objects in input order for a duel. A blank object uses measurements and defaults. Leave absent accessories off. Keep the design with the deliverables so the user can regenerate it.

```json
{
  "hair": "bun",
  "hair_color": "#ece6f6",
  "crown": "lotus",
  "gem": "#2a99ed",
  "earrings": true,
  "armor": true,
  "belt": true,
  "hem": -0.07,
  "build": 0.97
}
```

| Field | What to choose |
| --- | --- |
| `hair` | `short`, `loose`, `bun` or `none`. Automatic fitting guesses short or bun. |
| `hair_color`, `gem` | Six hexadecimal sRGB digits, optionally prefixed with #. Sample the middle tones, avoiding painted highlights. |
| `crown` | `none`, `lotus` or `phoenix`. The two mounts fit the bun. |
| `earrings`, `armor`, `belt` | Booleans. Only the belt is enabled by default. |
| `hem` | Tunic length relative to the pelvis, from −0.18 to 0.08. Negative values extend downward. |
| `build` | Width multiplier for trunk, limbs and garments from 0.85 to 1.18. |

## Choose an output

Run the animation skill on the **drawing** to retain all the joints. Use a fresh output directory.

```text
python "<skill-dir>/scripts/forge3d.py" image "hero.png" --human --design "design.json" --output-dir "hero-v1"
python "<skill-dir>/scripts/forge3d.py" duel "a.png" "b.png" --human --design "pair.json" --silk --output-dir "duel-v1"
```

The solo rig has 53 bones. It includes a jaw, paired lids and brows, and three bones on every digit. Idle and Wave include blinks. Each duelist has 54 bones with the sword, or 60 with the extra cloth and ribbon controls from `--silk`. The hairstyle follows the head. The ribbon bones animate the streamers. Face paint supplies iris and lip color. Small lid and jaw movements work through skeletal weights. Independent gaze, speech and cloth simulation require further authoring.

For a static model with no skeleton use the sibling model skill with the same single-character design. To keep independent poseable characters from a duel use its two fighter GLBs. For one poseable character use the animation skill and open the armature in rest position.

## Match details and verify

- In Blender, isolate Body and Portrait and inspect the front, side and rear. A plain fitted base suit covers the torso and legs. Turn Hair, Tunic, Trousers, Boots, Bracers and optional accessories back on one at a time. Check the temples, chin, neck, wrists, hem and boot tops. The generator approximates missing surfaces and wraps visible fabric artwork around the rear. Some painted ornamentation may remain on the clothes.
- This is a stylized human construction kit. For another hairstyle, garment cut, helmet or signature object beyond the options, model that part separately in a project copy. Use [hair guides](../scripts/human_hair.py), [tailoring sections](../scripts/human_body.py) and [ornament geometry](../scripts/human_jewelry.py) as starting points. Fit the part to the measured rig, bind rigid pieces to the relevant bone and match flexible weights to the underlying limb. Keep each piece separately selectable. Do not silently substitute an unrelated preset or a silhouette if the requested features are missing.
- Check shoulder rotation and wrist clearance through the action. Inspect the grip at frame 17, the open hand at 60 and the casting fingers at 130. For each fighter compare the exported mesh names with `sources[].parts` in `duel.json`. Reopen the GLB in the target engine, check materials, and budget for texture size and draw calls.
- Report which elements came from measurement, which were designed, and any remaining intersections or inferred details. Keep both the source and the project file for later corrections.
