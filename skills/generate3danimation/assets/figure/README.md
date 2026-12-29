# Fitted adult figure

The [MakeHuman community](https://static.makehumancommunity.org/about/license.html) publishes the core MPFB graphics data under [CC0 1.0](CC0.md). The original base mesh credits Data Collection AB, Joel Palmius and Jonas Hauquier. This project uses the graphics assets only. The figure builder and compiler are written for this repository.

[Source snapshot](https://github.com/makehumancommunity/mpfb2/tree/30c159e4632ce72a6c0c6ec9650987cf432608cc/src/mpfb/data) · [Upstream asset license](https://github.com/makehumancommunity/mpfb2/blob/30c159e4632ce72a6c0c6ec9650987cf432608cc/LICENSE.ASSETS.md)

## Contents

`unitard.npz` contains the 2,674 vertices and 2,650 quads of the **helper-tights** surface. This is an opaque, whole-body training suit with openings at the neck and wrists. It includes eight combinations of adult proportions, their joint positions and corresponding weights. The archive omits the original head, hands and all other mesh groups. Dimensions use metres with Z up and −Y forward.

[human_figure.py](../../scripts/human_figure.py) interpolates the cage and joints, maps them to the reference skeleton, fits the wrists and neckline, subdivides the suit and derives the trousers from the legs. The normal hand and head builders complete the figure.

## Rebuild the archive

The shipped file is ready to use. To regenerate it, check out the linked MPFB revision separately. From this directory run the command below with NumPy installed. The compiler reads only local files.

```sh
python compile_suit.py /path/to/mpfb2/src/mpfb/data
```

The inputs are `3dobjs/base.obj`, the `rig.game_engine.json` and `weights.game_engine.json` files in `rigs/standard`, and the adult frame, muscle and weight targets in `targets/macrodetails`. The three base variants are averaged equally for each frame before adding the universal offsets. The launcher mixes these shapes using the measurements and settings in the [human design guide](../../references/humans.md).
