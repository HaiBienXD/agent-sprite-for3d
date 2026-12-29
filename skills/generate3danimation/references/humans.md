# Build a layered human from artwork

Use the actual reference to choose proportions and parts. A front-facing human takes the `--human` route. Its generator measures landmarks, fits a skeleton, then constructs the figure, separate head, hair, clothing and accessories. For adult proportions use the fitted training suit described below. The original sectional body remains available for stylized designs. The source supplies the portrait and garment paint. The ordinary silhouette generator remains available for sprites, creatures and simple volume studies.

## Work from proportions to details

1. Inspect each image separately. Identify head shape, hairstyle, hair color, body build, sleeves, belt, hem, shoes, earrings, headpiece, shoulder armor and any distinctive asymmetry. Preserve the original. Use a clean, full-length front A-pose with an unobstructed face, separated hands and a gap between the legs. A head at least 100 pixels wide is a good target. The detector rejects heads narrower than 30 pixels.
2. Use other views, if available, to resolve hidden details visually. The measurement command takes one front view per character. For overlapping limbs, a long skirt or an action pose, prepare a separate unobstructed modeling view when possible. Keep a list of inferred details.
3. Match the shoulders, waist and limbs before adding volume for clothing. Start with `build` for overall width and choose `anatomy` from the outline and pose. A rigid pauldron, full skirt or high bun can hide the true proportions. Infer the joints underneath them. Keep the character's head-to-body ratio, jaw angle and nose profile in mind. Adjust `jaw` and `bridge` separately. Add a portrait as described below when fine features matter.
4. Follow the hairline and the direction of the locks. The Hair mesh includes tapered locks and fine strands. Keep the collar, cuffs and shoulder plates clear of the face and fingers. Use gloves only if appropriate. Leave visible fingertips free to curl around a hilt.
5. Write a project-local `design.json` yourself. Use one object for a single character, or an array of two independent objects in input order for a duel. A blank object uses measurements and defaults. Keep the design with the deliverables so the user can regenerate it.

```json
{
  "hair": "bun",
  "hair_color": "#ece6f6",
  "drape": "cascade",
  "groom": {"part": -0.05, "volume": 1.04, "length": 0.98, "wave": 0.93, "seed": 174, "strands": 20},
  "crown": "lotus",
  "gem": "#2a99ed",
  "earrings": true,
  "armor": true,
  "belt": true,
  "hem": -0.07,
  "build": 0.97,
  "anatomy": {"frame": 0.1, "muscle": 0.35, "lean": 0.4, "waist": 1, "hips": 1},
  "brocade": true,
  "attire": {"motif": "cloud", "folds": 1.04, "train": 0.86}
}
```

| Field | What to choose |
| --- | --- |
| `hair` | `short`, `loose`, `bun` or `none`. Automatic fitting guesses short or bun. |
| `drape` | Optional `cascade` or `ponytail` with `hair` set to `bun`. |
| `groom` | Optional object. Use `{}` for a detailed groom on short, loose or bun hair. Omit for the original hairstyle. |
| `eye_rig` | Boolean. Enable for individually poseable globes and a modeled lash line. |
| `chin`, `cheeks` | Lower face length multiplier from 0.87 to 1.13 and cheek width from 0.92 to 1.08. Both default to 1. |
| `smile`, `tilt` | Lip corner lift from −0.10 to 0.14 and outer eye lift from −0.06 to 0.06, in half eye spacings. Tilt requires `eye_rig`. Both default to 0. |
| `hair_color`, `gem` | Six hexadecimal sRGB digits, optionally prefixed with #. Sample the middle tones, avoiding painted highlights. |
| `crown` | Defaults to `none`. Both `lotus` and `phoenix` require `hair` set to `bun`. |
| `earrings`, `armor`, `belt`, `gloves` | Booleans. Only the belt is enabled by default. The fingerless gloves belong to Bracers. Shoulder plates follow the crown motif. Without a crown, a gem with red above blue selects phoenix, otherwise lotus. |
| `hem` | Tunic length relative to the pelvis, from −0.18 to 0.08. Defaults to −0.05. Negative values extend downward. |
| `anatomy` | Optional object. Use `{}` for a continuous fitted adult training suit. Omitting it keeps the original sectional figure. |
| `brocade` | Optional boolean. Fits dyed silk, raised trim and embroidered motifs to the tunic, sleeves and panels. Defaults to false. |
| `attire` | Optional fitted martial robe. Use `{}` for automatic motif selection. Enables the adult body and brocade. Omit for the existing single-layer tunic workflow. |
| `surface` | Optional object for iris color, eye reflections, skin detail and cloth weave. Omit for the defaults. See [materials](#match-the-eyes-skin-and-cloth). |
| `build` | Width multiplier for trunk, limbs and garments from 0.85 to 1.18. Defaults to 1. |
| `jaw`, `bridge` | Lower face width from 0.89 to 1.12 and nose projection from 0.85 to 1.15. Both default to 1. |

## Fit the body before the outfit

The [unitard asset](../assets/figure/README.md) supplies continuous shoulder, armpit, pelvis, thigh and calf topology. The image supplies the landmarks. The launcher combines the shape targets, aligns the arms and legs with the measured skeleton and transfers the skin weights. The result has a short-sleeved base layer, covered feet, articulated hands and a separate portrait. The trousers follow the same leg topology. The builder adds clearance for the belt, bracers and boots. Cloth and armor use skeletal deformation. Extreme bends can still require edits.

| Inside `anatomy` | Range | Default | Adjustment |
| --- | --- | --- | --- |
| `frame` | 0–1 | 0.5 | Blend between the adult female and adult male source frames. Choose by the intended silhouette. |
| `muscle` | 0–1 | 0.25 | Blend from an average build toward stronger muscle definition. |
| `lean` | 0–1 | 0.25 | Blend from average to lighter mass within the chosen frame. |
| `waist` | 0.92–1.08 | 1 | Scale the middle of the torso. |
| `hips` | 0.92–1.08 | 1 | Scale the seat and upper thighs. |

These values describe the intended silhouette. The underlying proportions and rear surfaces are estimates from a single view. Preserve the original calibration of a fitted head. In rest position, hide the tunic, trousers, bracers and boots and look at the shoulder slope, elbow, hips and knee. Restore the separate layers to adjust their clearance. Keep the entire skill directory when installing, including `assets/figure`.

Use `brocade` for the court costume. It takes colors from the supplied image and uses the chosen crown motif or gem color to select cloud or flame embroidery. It does not trace arbitrary logos or clothing patterns.

## Fit the outfit

Use `attire` for a layered, cross-collar battle robe. Preserve the current head, hairstyle, measurements and body settings when revising clothes. Estimate the hem, how much slack is visible at the sleeves and knee, and how far the back panels fall. Pick a motif for each wearer independently. Sample colors from the actual artwork. When only the front is supplied, tell the user which details at the back were inferred.

| Inside `attire` | Range | What it controls |
| --- | --- | --- |
| `motif` | `cloud` or `flame` | Embroidery, clasp, sleeve and greave decoration. Defaults to the crown style or the gem's dominant warm or cool tone. |
| `folds` | 0–1.5 | Strength of the modeled fabric folds. Start at 1, lower for stiff fabric or raise for softer gathers. |
| `train` | 0–1 | Back panel length as a fraction of hip height. Default 0.78. Use 0 to omit the two panels. |
| `yoke` | Boolean | Contrast silk over the shoulders and upper chest, cut along the lapel. Defaults to false. Enable it only when the picture shows that second color. |

The optional `armor`, `belt` and `gloves` switches remain independent. Edit `Collar`, `Tunic`, `Sleeves`, `Skirt` and `Train` separately. The woven pattern and sewn thread use packed textures. The embroidery is filled, with a couched outline, and follows the folds and bone weights below it. Compare its size and placement with the picture at full-body distance first, then look for wire-like strands or cloth cutting through the thread up close. Change the facing and trim materials to recolor the lining and thread independently.

In a duel add `--silk` to bind the long panels to `Robe.L`, `Robe.R`, `RobeTip.L` and `RobeTip.R`. The hem follows changes of speed and direction several frames after the waist. Without that flag the back panels follow the pelvis. The skirt follows the thighs. On a deep crouch or high kick adjust the keys for clearance. The motion is skeletal and does not solve cloth collisions.

## Fit the hair

Preserve the approved head and body. Match the part and hairline first, then the volume around the temples, the knot and the fall of the longer locks. Choose `hair_color` from the midtones. Check the profile for clearance around the ears, earrings and collar. A single frontal view leaves the back of the hairstyle open to interpretation.

| Inside `groom` | Range | Default | Adjustment |
| --- | --- | --- | --- |
| `part` | −0.45–0.45 | 0 | Offset the part along the character's local X axis. |
| `volume` | 0.8–1.2 | 1 | Adjust scalp lift and lock thickness. |
| `length` | 0.6–1.25 | 1 | Scale the fall of long locks below the head. |
| `wave` | 0.1–1.55 | 1 | Adjust bends in the loose lengths and temple curls. |
| `seed` | Integer 0–65535 | 17 | Keep fixed to repeat the same fine variation. |
| `strands` | Integer 0–48 | 20 | Tapered Blender curves per guide column on combed surfaces. Set to 0 to disable the curves. |

In the rigged Blender file, select **Hair** and use the `Select Roots`, `Select Forelocks`, `Select Knot` and `Select Lengths` vertex groups available for that style. On Blender 4.0+, expand **Hair** and select its **Strands** child. The **Individual strands** Geometry Nodes modifier reads the mesh after skinning and generates tapered curves for Cycles. Set **Strands per guide** and **Radius** here. A viewport preview draws up to two curves per guide for posing. Render to see the full density. Move the underlying vertices while keeping the guide topology intact. The generator and the game export use the same skinned locks. Older Blender builds and GLB retain the mesh locks, fine mesh wisps, pigment texture and normal map.

For a duel with a detailed groom, use `--silk` with loose hair or a bun with a drape. The roots follow `Head`. Six hair bones control the center, left and right lengths in pairs, `Hair` and `HairTip` with the corresponding `.L` and `.R` suffixes. The [motion solver](../scripts/duel/hair_motion.py) bakes head movement and turns into independently delayed bends. Adjust the keys where long locks meet a raised shoulder or weapon.

## Optional face detail for close shots

One full-body drawing per character is sufficient. Without `portrait`, the face uses that drawing. If it is too small for a close shot, prefer an authorized, higher-resolution view of the same face. When image generation is available and appropriate, derive a close-up from the original and disclose which details were inferred. Preserve eye spacing, brow shape, complexion and identifying marks. Use a level front view with a relaxed closed mouth, diffuse light and no hair across the eyes. The launcher itself uses local files.

Add this field inside the character's design object. Measure each image separately. The example values belong to one face on a specific sheet.

```json
{
  "portrait": {
    "image": "portraits.png",
    "eyes": [307, 609, 393],
    "nose": 615,
    "lips": 714,
    "chin": 882
  }
}
```

- Use exactly these five fields. Save the PNG or JPEG alongside the design or in a subfolder. Use a relative path with no `..` components.
- Measure pixels from the top left of the entire image, with x increasing rightward and y downward. `eyes` holds the image-left pupil x, image-right pupil x and shared pupil y. The remaining values are y coordinates for the base of the nose, lip seam and bottom of the chin. Keep `0 < left < right < width` and `0 < eye row < nose < lips < chin <= height`.
- The landmarks align the portrait texture with the sculpted features. Each exported character embeds the whole source image. Use separate portraits if one character's file should exclude the other face.

## Articulated eyes or a fitted head

- To change gaze in close-up, add `"eye_rig": true` to the design for that person. The generator cuts eyelid openings, adds a lash line and models two globes. The color comes from the area below the pupils unless `surface.iris_color` is set. Keep this off for heavily stylized eyes or poor landmark fits. It defaults to false for compatibility.
- To use an existing result from `face_workflow`, follow [the five-view guide](face-workflow.md). Set `"face": {"work":"head-a"}` for that character and omit `portrait`, `jaw`, `bridge`, `chin`, `cheeks`, `smile`, `tilt` and `eye_rig`. This replaces the entire procedural portrait with the fitted head and binds its eye surfaces. Add the optional iris or expression products only when present. In a duel each character can use a different route.
- In either rigged case, `Eye.L` and `Eye.R` turn independently of `Head`. Local Z moves the gaze sideways and local X moves it vertically. Built-in solo clips include glances. Duel eyes follow the opposing character with limited travel. Custom motion JSON can supply its own eye rotations.

## Match the eyes, skin and cloth

Set `surface` last, once the face, body, hair and outfit are accepted. It changes materials only. Leave it out to start from the defaults, render one close-up in neutral light, then change one value at a time. Each character in a duel has its own settings.

| Inside `surface` | Range | Default | When to change it |
| --- | --- | --- | --- |
| `iris_color` | Six hexadecimal sRGB digits | Sampled from the image | Set it when the sampled iris looks gray, too dark or the wrong hue. This is common after five views are blended. |
| `catchlight` | 0–2 | 1 | Painted reflections in the eyes. Lower toward 0 when the scene lights already produce clear reflections. Raise slightly for flat game lighting or small eyes on screen. |
| `skin_detail` | 0–2 | 1 | Pores, blush and soft light under the skin. Lower to about 0.4 for smooth painted or stylized art, or when the source already shows strong makeup and texture. Raise to about 1.3 for a realistic close-up that looks waxy. Blush grows with it, so stop before the cheeks read as makeup. |
| `weave` | 0–2 | 1 | Thread relief and sheen on cloth. Lower for leather-like, plain or stiff fabric. Raise slightly when silk reads as flat plastic. |

- To choose `iris_color`, zoom into the original artwork and sample the middle of the iris, away from the pupil, the dark outer ring, the lash shadow and any highlight. Take several pixels and use the median. If the eye is too small or blurred to read, choose from the visible hue and tell the user it is an estimate.
- `iris_color` and `catchlight` need modeled irises, from `eye_rig` or a fitted head with `iris_detail`. A plain portrait keeps the eyes painted in the image.
- Sample each new character from its own artwork. The colors in the example pair belong to those two faces.
- The face, neck and hands share one skin tone. If a seam appears, correct the source colors or the head fit before changing `skin_detail`.
- Embroidery and piping are shaded as thread. Armor, clasps and jewelry stay polished metal. `weave` does not affect them.

Pores and blush on a fitted head, the weave of `brocade` or `attire` silk, sewn thread and the eyes are packed into textures and reach GLB. Light under the skin and the fine grain on hands, plain cloth, cords and procedural faces are Blender shader effects. They do not export. Judge a game asset from the GLB in the target engine, and a cinematic shot from a Cycles render.

## Choose an output

Run the animation skill on the **drawing** to retain all the joints. Use a fresh output directory.

```text
python "<skill-dir>/scripts/forge3d.py" image "hero.png" --human --design "design.json" --output-dir "hero-v1"
python "<skill-dir>/scripts/forge3d.py" duel "a.png" "b.png" --human --design "pair.json" --silk --output-dir "duel-v1"
```

The solo rig has 53 bones. It includes a jaw, paired lids and brows, and three bones on every digit. Idle and Wave include blinks. Each duelist has 54 bones with the sword, or 60 with the extra cloth and ribbon controls from `--silk`. Both articulated-eye routes add two bones. Detailed long hair in a silk duel adds four side controls to the two existing hair bones, bringing the total to 66 with articulated eyes. A solo with `--sword` hangs the train from four links per leaf, `Robe`, `RobeMid`, `RobeLow` and `RobeTip`, the front of a tailored skirt from `Apron` and a `Flap` on each side, and shoulder plates from `Pauldron`. That makes 78 bones with every option. Speech and cloth simulation require further authoring.

For a static model with no skeleton use the sibling model skill with the same single-character design. To keep independent poseable characters from a duel use its two fighter GLBs. For one poseable character use the animation skill and open the armature in rest position.

## Finish the pose and materials

- In Blender, isolate Body, Portrait and any Globe.L/R objects and inspect the front, side and rear. A plain fitted base suit covers the torso and legs. Turn Hair, Tunic, Trousers, Boots, Bracers and optional accessories back on one at a time. Check the temples, chin, neck, wrists, hem and boot tops. The generator approximates missing surfaces and wraps visible fabric artwork around the rear. Some painted ornamentation may remain on the clothes.
- This is a stylized human construction kit. For another hairstyle, garment cut, helmet or signature object beyond the options, model that part separately in a project copy. Use [hair guides](../scripts/human_hair.py), [tailoring sections](../scripts/human_body.py) and [ornament geometry](../scripts/human_jewelry.py) as starting points. Fit the part to the measured rig, bind rigid pieces to the relevant bone and match flexible weights to the underlying limb. Keep each piece separately selectable. Do not silently substitute an unrelated preset or a silhouette if the requested features are missing.
- For a natural stance, shift weight onto one leg, offset the shoulders against the hips and give each finger a slightly different curl. Aim the head toward the opponent. Let the wrist follow the forearm through recovery. In the duel, the grip is visible at frame 17, the open hand at 60 and the casting fingers at 130.
- Use a broad, off-axis light to reveal the cheekbones and the nose in three-quarter view. Preserve the softer skin highlights and sharper reflections on the eyes, lips and metal. Allow for the extra geometry, texture memory and draw calls in the target engine.
- Report which elements came from measurement, which were designed, and any remaining intersections or inferred details. Keep both the source and the project file for later corrections.
