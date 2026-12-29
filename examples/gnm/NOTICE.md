# Twin Moons head models and third-party notices

Tuyết Lan and Hồng Liên are fictional characters. The Blender and GLB files in this example include fitted head geometry and UV coordinates derived from [Google GNM Head v4.0](https://huggingface.co/google/gnm-v4). The accompanying renders show the modified characters.

## Sources and modifications

- [Google GLR v4.0](https://huggingface.co/google/glr-v4) estimated facial landmarks in five generated views of each character.
- [Google GMR v4.0](https://huggingface.co/google/gmr-v4) estimated head parameters from each view.
- [Google GNM](https://github.com/google/GNM) supplied the head model, UV layout and OpenXR expression basis. This project combined the view estimates into a neutral head for each character, baked its own color textures, aligned the heads to the bodies and attached them to the character rigs. The fitted necks taper into the collars. The example includes per-character expression offsets derived from the OpenXR variant and procedural detail over calibrated iris textures.

The example contains no pretrained model weights or external `face_workflow` source code. Google does not sponsor or endorse this project.

## Body geometry

The fitted training suit and trousers derive from the [MakeHuman MPFB core assets](../../skills/generate3danimation/assets/figure/README.md), released under [CC0 1.0](../../skills/generate3danimation/assets/figure/CC0.md). The builder combines adult shape targets, refits the joints to the drawing and maps the weights to the duel rig. The character's face, articulated hands, hair and accessories are separate from that source.

## Licenses

**Google GNM, GMR and GLR** — Copyright 2026 Google LLC. Google publishes these releases under the Apache License, Version 2.0. The GNM-derived head geometry, UVs and expression offsets are distributed separately from the project's [MIT-licensed code and original assets](../../LICENSE).

The [included upstream license file](Apache-2.0.txt) contains the full Apache License and Google's additional MIT notice for tongue animation meshes adapted from work by Salvador Medina, copyright 2022. Keep these notices with copies of the fitted head assets.
