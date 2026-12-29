# Use a fitted head with a layered human

Use this route for a character with an existing `face_workflow` directory of results or five consistent views. Keep the [full-body front drawing](humans.md) for the body, hair and clothes. If you have only that drawing, the standard `--human` workflow works without extra software.

Commands below run from the repository root. Keep character files in a private sibling folder, here `../cast/`. Use a separate work folder per character. **If you already have a fitted head, skip to step 3.**

## 1. Fit a neutral head

Run [prepare_face.py](../scripts/prepare_face.py) with the external project's Python environment. The script executes the `face_workflow` package in the trusted, unpacked directory you pass as `--workflow`. The project, dependencies and weights are supplied separately. Follow its `docs/dependencies.md` for Python 3.12, the pinned Google GNM source, LiteRT and numerical dependencies. Place the matching Head v4 PCA, camera-aware GMR and light GLR files under `../models/` as `gnm_head.npz`, `gmr/model.tflite`, `glr/model.tflite` and `glr/metadata.json`.

Use the optional downloader to fetch the five matching [GNM](https://huggingface.co/google/gnm-v4), [GLR](https://huggingface.co/google/glr-v4) and [GMR](https://huggingface.co/google/gmr-v4) assets directly from Google's Hugging Face repositories, including the OpenXR variant. Allow about 2 GB for a fresh download. It verifies size and SHA-256 before use, reuses matching files and leaves differing files in place. You still need the separate fitting environment for new subjects.

```sh
python skills/generate3danimation/scripts/fetch_gnm.py --models ../models
```

Prepare five separate square images at least 256 px wide. Keep framing, expression and lighting consistent. Keep hair clear of the eyes and ears. L and R describe the direction of the nose on screen. Save this as `../cast/views.json` with image paths relative to that file.

```json
{
  "version": 1,
  "views": {
    "Front": "a/front.png",
    "ThreeQuarter-L": "a/left45.png",
    "ThreeQuarter-R": "a/right45.png",
    "Profile-L": "a/left90.png",
    "Profile-R": "a/right90.png"
  }
}
```

Optional `Shallow-L`, `Shallow-R`, `Chin-Up` and `Chin-Down` images are held out of the fit. Use a new work folder.

```sh
python skills/generate3danimation/scripts/prepare_face.py --workflow ../image-to-face-unity --work ../cast/head-a --views ../cast/views.json --models ../models
```

The result at `head-a/consensus/face-v1.npz` is sufficient for untextured geometry. It estimates the shape from the supplied views. Keep the work folder intact for later stages.

## 2. Add optional color and expression controls

For each of the five views, prepare reviewed 512 × 512 masks matching the normalized images in `head-a/refs/`. For example, `../cast/masks/Front/person.png` marks the subject in white and `../cast/masks/Front/hair.png` marks hair to exclude in white. In `../cast/eyes.json` use the external project's version 1 annotation format with `image_size` 512. Measure `center_px` and `radius_px` for each iris, `image_left` and `image_right`, from the top-left origin of `refs/Front.png`. Remove the example flag.

```sh
python skills/generate3danimation/scripts/prepare_face.py --workflow ../image-to-face-unity --work ../cast/head-a --resume --masks ../cast/masks --eyes ../cast/eyes.json --size 1024 --iris
python skills/generate3danimation/scripts/prepare_face.py --workflow ../image-to-face-unity --work ../cast/head-a --resume --models ../models --openxr ../models/gnm_openxr_head.npz
```

The first command bakes color and optionally adjusts iris pigment without changing the mesh. Omit `--iris` to keep the original eye maps. The second command uses the matching OpenXR variant for expression offsets. Each stage refuses to replace existing products.

## 3. Build the character

Save this example as `../cast/design.json` after both optional stages. For geometry alone use `{"face":{"work":"head-a"}}`.

```json
{
  "face": {
    "work": "head-a",
    "controls": true,
    "iris": true,
    "iris_detail": true,
    "neck_fit": true,
    "scale": 1.0,
    "offset": [0, 0, 0]
  }
}
```

- `work` resolves inside the design folder. Leave out `portrait`, `jaw`, `bridge`, `chin`, `cheeks`, `smile`, `tilt` and `eye_rig` when using `face`. Adjust `scale` from 0.75 to 1.25 and `offset` along Blender X, Y and Z by up to 0.10 m per axis to fit the neck and hair.
- [face_bundle.py](../scripts/face_bundle.py) reads the neutral NPZ and automatically uses baked skin and eye maps from `textures/` when present. `iris` selects both adjusted maps in `iris_textures/`. `controls` loads `rig/head-controls.npz`. Both flags default to false. Keep maps, controls and receipts with the head that produced them.
- `iris_detail` requires `iris` and a calibrated UV disc for each eye. It uses the measured color and radius to synthesize a pupil, iris fibers and the part hidden behind the eyelids. Set [`surface.iris_color`](humans.md#match-the-eyes-skin-and-cloth) when the blended views have dulled the measured color. Leave it off to preserve the original eye textures. The source maps remain unchanged on disk.
- `neck_fit` shapes the lower neck to pass under a layered collar, narrows the body underneath and blends the neck between the Head and Chest bones. Leave it off to keep the full fitted neck patch. Both options default to false.

```sh
python skills/generate3dmodel/scripts/forge_model.py image ../cast/a.png --human --design ../cast/design.json --output-dir ../cast/static-a
python skills/generate3danimation/scripts/forge3d.py image ../cast/a.png --human --design ../cast/design.json --output-dir ../cast/solo-a
python skills/generate3danimation/scripts/forge3d.py duel ../cast/a.png ../cast/b.png --human --design ../cast/pair.json --silk --output-dir ../cast/duel
```

For the duel, `pair.json` holds two designs in image order, for example `[{"face":{"work":"head-a"}},{"face":{"work":"head-b"}}]`. The static model has no armature. In a rigged export, pose `Head`, `Eye.L` and `Eye.R` independently. Jaw, brow and eyelid weights are approximate. For a duel with the OpenXR controls, the builder keys blinks and combat expressions on the Portrait shape keys. The eye bones still track the other fighter independently. Select the Portrait mesh in Blender to edit the expressions. Facial motion capture requires separate animation input. Only the head mesh receives the scale and offset adjustment. The hair, earrings and garments still use the full-body measurements. The neck is an overlapping join, so a particular head can require local sculpting or retargeting before close-up shots.

Keep private views and weights out of public examples. Review the terms for the source images and model-derived assets before sharing the exported geometry and embedded textures.
