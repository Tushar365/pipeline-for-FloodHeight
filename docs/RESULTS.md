# Results — what this pipeline does, and what it cannot do

*One page, two minutes. Full evidence: [`VALIDATION_RESULTS.md`](VALIDATION_RESULTS.md).*

## The result in one sentence

**This is a flood extent product with a gauge-interpolated water surface. It reproduces six
USGS gauges to 0.73 m MAE (leave-one-gauge-out) where gauges exist every 20–45 km — but that
number is a gauge spline, and the satellite-derived raster it ships scores about 5 m.**

That is a statement about a *gauged* reach: the height comes from the gauges, and the
satellite supplies the extent. It is not a satellite height retrieval and it is not
independent validation.

## The critical caveat

**Where the shoreline has a gap and no gauge anchors it, the method degrades to 5.07 m MAE
(worst 18.13 m) over that gap.** The satellite gives us **where the water is — extent —
not how high it is** on this reach.

| Estimator | What it uses | n | MAE |
|---|---|---:|---:|
| Gauge spline, all scorable gauges | gauge stage only | 6 | **0.73 m** |
| Same spline, Thompson skipped ¹ | gauge stage only | 5 | **0.77 m** |
| **FwDET — the raster actually written** | satellite mask + DEM | 1 | **5.10 m** |
| **FwDET, spatial holdout** | satellite mask + DEM | 8,334 px | **5.07 m**, worst **18.13 m** |

¹ Thompson sits 447 m from the rasterised NHD line, so `sample_raster_at` returns NaN and
that fold is skipped. The 0.73 m and 0.77 m rows are therefore the **same estimator on
different gauge subsets**, not two methods.

> **Correction (2026-12 audit).** An earlier version of this table implied a "full pipeline"
> row at 0.76 m. There is no such method. `s04_channel` computes a gauge-anchored prior and
> scores it, but **`cli.py` writes `fw.wse` (pure FwDET)** — the prior never reaches a raster.
> The only rows that measure the satellite are the two FwDET rows, and they are the worst in
> the table.

The 0.73 m number is **the gauges doing the work**. GFM is good at drawing the flood edge;
FwDET then carries edge elevation across the floodplain. Where the edge is missing, nothing
constrains the surface and the error is metres, not centimetres. Reproduce the 5.07 m result
with `scripts/validate_spatial_holdout.py`.

## Three honest limits

**(a) There is no independent ground truth for this event.**
No surveyed high-water marks exist on this reach (nearest is 1,676 km away); ICESat-2 beams
miss it by 214 km; and although the Red River is a named SWOT reach, the 2023 SWOT swaths
cover only 46.60–47.04 N — roughly the first 20 km of the 151 km reach — and the public WSE
column is an undated multi-overpass median. Every accuracy figure above is internal
consistency, not truth. See [`GROUND_TRUTH.md`](GROUND_TRUTH.md) §4.3.

**(b) In-channel depth is flood *rise above baseflow*, not depth above the bed.**
The DEM is bare-earth lidar; near-infrared lidar does not penetrate water, so inside the
channel it holds the low-flow water surface. No bathymetry or channel cross-sections exist
in this dataset. Floodplain depth (WSE − bare-earth DEM) is meaningful; channel depth is not.

**(c) Our own SAR flood retrieval is not possible here.**
Amplitude thresholding, VV–VH ratio and change detection were swept and all scored below
chance (best precision 0.076 vs 0.094 chance); k-means finds only land-cover clusters. The
extent therefore comes from Copernicus GFM, an external operational product, not from our
Sentinel-1 stack. See [`DATA_DEFECTS.md`](DATA_DEFECTS.md) D3.

## What is in this repo, and where to look

| I want to… | Look at |
|---|---|
| Understand the result and its limits | **`docs/RESULTS.md`** (this page) |
| See the measurements behind every claim | `docs/VALIDATION_RESULTS.md` |
| Know which inputs are defective and what may be claimed | `docs/DATA_DEFECTS.md` |
| See what independent truth exists (and does not) | `docs/GROUND_TRUTH.md` |
| Follow the algorithm stage by stage | `docs/METHOD.md` |
| Understand the module layout and data flow | `docs/ARCHITECTURE.md` |
| Reproduce the run, checks and tests | `docs/REPRODUCE.md` |
| See a visual explanation | `notebooks/flood_depth_explained.ipynb` |
| Read the code | `src/flooddepth/` — `stages/s01…s06`, `sources/` adapters |
| Run the pipeline | `configs/red_river_2023.toml` |
| Check the spatial-holdout claim | `scripts/validate_spatial_holdout.py` |
| Check every input | `scripts/check_inputs.py --grid` |
| Confirm the run is deterministic | `outputs/runs/rr2023_v1/manifest.json` (input and output SHA-256) |

## What the product is

A **flood extent** map from GFM, combined with a **gauge-anchored water-surface
interpolation**, giving floodplain water-surface elevation in NAVD88 metres where gauges are
dense. Floodplain depth is `WSE − bare-earth DEM`. It is **not** an ungauged
satellite-derived flood-depth product.

The pipeline runs the full 20.9 Mpx corridor (Fargo to Oslo, 151 km) in about 135 s and is
deterministic. Two of the five configured scenes have GFM coverage (2023-04-26 and
2023-05-08); the other three are skipped.

## Reproduce

```powershell
$env:PYTHONPATH=''
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe scripts\check_inputs.py --grid
.\.venv\Scripts\python.exe -m flooddepth.cli run --config configs\red_river_2023.toml
.\.venv\Scripts\python.exe scripts\validate_spatial_holdout.py
```

Expected: 39 tests pass (this repository currently collects 39, including the
parametrised grid cases; an older note said 30); 16 pass / 2 warn / 0 fail input checks;
near-crest s04 MAE ≈ 0.766 m and s06 n = 1; spatial holdout OVERALL MAE ≈ 5.07 m.
