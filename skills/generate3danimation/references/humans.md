# Build a layered human from artwork

Use the actual reference to choose proportions and parts. A front-facing human takes the `--human` route. Its generator measures landmarks and builds new cross sections around a skeleton, a separate head, hair, clothing and accessories. The source supplies the portrait and garment paint. The ordinary silhouette generator remains available for sprites, creatures and simple volume studies.

## Work from proportions to details

1. Inspect each image separately. Identify head shape, hairstyle, hair color, body build, sleeves, belt, hem, shoes, earrings, headpiece, shoulder armor and any distinctive asymmetry. Preserve the original. Use a clean, full-length front A-pose with an unobstructed face, separated hands and a gap between the legs. A head at least 100 pixels wide is a good target. The detector rejects heads narrower than 30 pixels.
2. Use other views, if available, to resolve hidden details visually. The measurement command takes one front view per character. For overlapping limbs, a long skirt or an action pose, prepare a separate unobstructed modeling view when possible. Keep a list of inferred details.
3. Match the shoulders, waist and limbs before adding volume for clothing. Use `build` for the figure. Keep the character's head-to-body ratio, jaw angle and nose profile in mind. Adjust `jaw` and `bridge` separately. Add a portrait as described below when fine features matter.
4. Follow the hairline and the direction of the locks. The Hair mesh includes tapered locks and fine strands. Keep the collar, cuffs and shoulder plates clear of the face and fingers. Use gloves only if appropriate. Leave visible fingertips free to curl around a hilt.
5. Write a project-local `design.json` yourself. Use one object for a single character, or an array of two independent objects in input order for a duel. A blank object uses measurements and defaults. Keep the design with the deliverables so the user can regenerate it.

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
| `crown` | Defaults to `none`. Both `lotus` and `phoenix` require `hair` set to `bun`. |
| `earrings`, `armor`, `belt`, `gloves` | Booleans. Only the belt is enabled by default. The fingerless gloves belong to Bracers. Shoulder plates follow the crown motif. Without a crown, a gem with red above blue selects phoenix, otherwise lotus. |
| `hem` | Tunic length relative to the pelvis, from −0.18 to 0.08. Defaults to −0.05. Negative values extend downward. |
| `build` | Width multiplier for trunk, limbs and garments from 0.85 to 1.18. Defaults to 1. |
| `jaw`, `bridge` | Lower face width from 0.89 to 1.12 and nose projection from 0.85 to 1.15. Both default to 1. |

## Optional face detail for close shots

One full-body drawing per character is sufficient. Without `portrait`, the face uses that drawing. If it is too small for a close shot, prefer an authorized, higher-resolution view of the same face. When image generation is available and appropriate, derive a close-up from the original and disclose which details were inferred. Preserve eye spacing, brow shape, complexion and identifying marks. Use a level front view with a relaxed closed mouth, diffuse light and no hair across the eyes. The launcher itself uses local files.

Add this field inside the character's design object. Measure each image separately. The example values belong to one face on a specific sheet.

```json
{
  "portrait": {
    "image": "portraits.png",
    "eyes": [305, 612, 395],
    "nose": 612,
    "lips": 718,
    "chin": 878
  }
}
```

- Use exactly these five fields. Save the PNG or JPEG alongside the design or in a subfolder. Use a relative path with no `..` components.
- Measure pixels from the top left of the entire image, with x increasing rightward and y downward. `eyes` holds the image-left pupil x, image-right pupil x and shared pupil y. The remaining values are y coordinates for the base of the nose, lip seam and bottom of the chin. Keep `0 < left < right < width` and `0 < eye row < nose < lips < chin <= height`.
- The landmarks align the portrait texture with the sculpted features. Each exported character embeds the whole source image. Use separate portraits if one character's file should exclude the other face.

## Choose an output

Run the animation skill on the **drawing** to retain all the joints. Use a fresh output directory.

```text
python "<skill-dir>/scripts/forge3d.py" image "hero.png" --human --design "design.json" --output-dir "hero-v1"
python "<skill-dir>/scripts/forge3d.py" duel "a.png" "b.png" --human --design "pair.json" --silk --output-dir "duel-v1"
```

The solo rig has 53 bones. It includes a jaw, paired lids and brows, and three bones on every digit. Idle and Wave include blinks. Each duelist has 54 bones with the sword, or 60 with the extra cloth and ribbon controls from `--silk`. The hairstyle follows the head. The ribbon bones animate the streamers. Face paint supplies iris and lip color. Small lid and jaw movements work through skeletal weights. Independent gaze, speech and cloth simulation require further authoring.

For a static model with no skeleton use the sibling model skill with the same single-character design. To keep independent poseable characters from a duel use its two fighter GLBs. For one poseable character use the animation skill and open the armature in rest position.

## Finish the pose and materials

- In Blender, isolate Body and Portrait and inspect the front, side and rear. A plain fitted base suit covers the torso and legs. Turn Hair, Tunic, Trousers, Boots, Bracers and optional accessories back on one at a time. Check the temples, chin, neck, wrists, hem and boot tops. The generator approximates missing surfaces and wraps visible fabric artwork around the rear. Some painted ornamentation may remain on the clothes.
- This is a stylized human construction kit. For another hairstyle, garment cut, helmet or signature object beyond the options, model that part separately in a project copy. Use [hair guides](../scripts/human_hair.py), [tailoring sections](../scripts/human_body.py) and [ornament geometry](../scripts/human_jewelry.py) as starting points. Fit the part to the measured rig, bind rigid pieces to the relevant bone and match flexible weights to the underlying limb. Keep each piece separately selectable. Do not silently substitute an unrelated preset or a silhouette if the requested features are missing.
- For a natural stance, shift weight onto one leg, offset the shoulders against the hips and give each finger a slightly different curl. Aim the head toward the opponent. Let the wrist follow the forearm through recovery. In the duel, the grip is visible at frame 17, the open hand at 60 and the casting fingers at 130.
- Use a broad, off-axis light to reveal the cheekbones and the nose in three-quarter view. Preserve the softer skin highlights and sharper reflections on the eyes, lips and metal. Allow for the extra geometry, texture memory and draw calls in the target engine.
- Report which elements came from measurement, which were designed, and any remaining intersections or inferred details. Keep both the source and the project file for later corrections.
