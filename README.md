# Flood-depth pipeline — Red River of the North

Water-surface elevation (WSE) and flood depth, in NAVD88 metres, from Sentinel-1 RTC
imagery plus a DEM. Extent → boundary WSE → interpolated WSE surface → depth = WSE − DEM.

> **Start here: [`docs/RESULTS.md`](docs/RESULTS.md)** — the one-page, two-minute summary of
> what this pipeline does, what it cannot do, and where to look next.

**Status:** `v0.5` — runs end to end on the **full 20.9 Mpx corridor in ~135 s** with a
fast EDT-based FwDET, manifest and per-scene QA gates, verified deterministic.

**Read [`docs/DATA_DEFECTS.md`](docs/DATA_DEFECTS.md) before trusting any depth value.**

**Read [`docs/VALIDATION_RESULTS.md`](docs/VALIDATION_RESULTS.md) before quoting a number.** It
records the measurements that limit what this project may claim.

### What this is

A flood **extent** map from Copernicus GFM, combined with a gauge-anchored water-surface
interpolation, giving floodplain water-surface elevation to about **0.73 m** where gauges
exist every 20-45 km.

### What this is NOT

**It is not an ungauged satellite height retrieval.** Measured three ways:

| Test | Result |
|---|---|
| Gauges alone, no satellite at all | MAE **0.73 m** |
| s04 channel prior, held out — *a gauge spline, not the written raster; 5 folds* | MAE **0.77 m** |
| Satellite surface with a shoreline gap (spatial holdout) | MAE **5.07 m**, worst 18.1 m |

The satellite contributes **extent**, not height. The 0.73 m and 0.77 m rows are the **same
estimator** (a cubic spline through gauge WSE) on different gauge subsets — they are not two
methods, and neither contains satellite or DEM data. The written `wse/` and `depth/` rasters are
pure FwDET; the channel prior in `s04` is scored but never written. Where a whole shoreline band is withheld, the surface degrades to 2.4–11.0 m MAE
per band, 5.07 m overall (`scripts/validate_spatial_holdout.py`).

Also: **no independent height validation exists for this reach.** ICESat-2 beams miss it by
214 km, and the 2023 SWOT swaths reach only the Fargo end (46.60–47.04 N, roughly the
first 20 km of the 151 km reach) with no dated node series. Every accuracy figure is
gauge-internal, not truth-referenced. See [`docs/GROUND_TRUTH.md`](docs/GROUND_TRUTH.md) §4.3.

In-channel depth is *flood rise above baseflow*, not depth above the bed.

## Report

**[Red_River_Flood_Height_Report.pdf](docs/Red_River_Flood_Height_Report.pdf)** — 7-page illustrated research report with method, results and limitations.

## Understand it visually

Open **[`notebooks/flood_depth_explained.ipynb`](notebooks/flood_depth_explained.ipynb)**.
Five steps, a picture at each: where the water is, how high the ground is, how the water
surface is measured at the flood edge, how depth is a subtraction, and whether it agrees
with the river gauges.

**This project uses a virtual environment, and the notebook requires it.** That is normal
Python practice, and `.vscode/settings.json` already points VS Code at it. In VS Code:
select the kernel **`.venv`** (top-right). The first cell verifies it and refuses to run on
any other interpreter, telling you what to do.

```powershell
# create the environment (once)
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe numpy scipy rasterio matplotlib pytest ipykernel

# make the package importable from it
.\.venv\Scripts\python.exe scripts\repair_env.py
```

## Documentation

| Document | Contents |
|---|---|
| [`docs/RESULTS.md`](docs/RESULTS.md) | **One-page, non-specialist summary of the result and its limits** |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Module layout, the adapter seam, data flow |
| [`docs/METHOD.md`](docs/METHOD.md) | The algorithm stage by stage, with formulas |
| [`docs/SUCCESS_CRITERIA.md`](docs/SUCCESS_CRITERIA.md) | Measurable pass/fail gates |
| [`docs/DATA_REQUIREMENTS.md`](docs/DATA_REQUIREMENTS.md) | Every input file, contract, and current status |
| [`docs/REPRODUCE.md`](docs/REPRODUCE.md) | Cold-start reproduction, step by step |
| [`docs/TEST_RUN.md`](docs/TEST_RUN.md) | Run times, memory budget, small-AOI testing |
| [`docs/VALIDATION_RESULTS.md`](docs/VALIDATION_RESULTS.md) | **Measured limits: what the pipeline can and cannot do** |
| [`docs/GROUND_TRUTH.md`](docs/GROUND_TRUTH.md) | **Ground truth: what exists, what was checked, and how to request it** |
| [`docs/DATA_DEFECTS.md`](docs/DATA_DEFECTS.md) | **Input defects and what may/may not be claimed** |
| [`docs/GAP_AUDIT.md`](docs/GAP_AUDIT.md) | **What is missing, what was fixed, what is deliberately not done** |
| [`docs/HOW_TO_GET_WATER_HEIGHT.md`](docs/HOW_TO_GET_WATER_HEIGHT.md) | **Research: how to obtain flood water height from satellite, and what data exists here** |
| [`docs/CREDENTIALS.md`](docs/CREDENTIALS.md) | Earthdata Login setup for altimetry downloads (`.env`) |
| [`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md) | **Exactly which data is required (1.26 GB) vs verification-only, and what was deleted** |

## Design rules

1. **One canonical grid.** EPSG:32614, 20 m, aligned to the SAR `seg*` tiles. Every other
   raster is warped *to* it. Never resample the SAR stack.
2. **Stages talk only to adapters.** `stages/*` import from `sources/*`, never from a file
   path. Adding a site = adding a config, not editing stages.
3. **Contracts fail fast.** A wrong CRS, wrong tile or all-fill scene must raise before any
   estimation runs. Silently plausible wrong output is the failure mode we are designing against.
4. **Validation inputs are never estimator inputs.** Gauges are read in `s06_validate` only.
5. **Every run is reproducible.** Manifest records input SHA-256, config hash, package
   versions, and output SHA-256.

## Licence / provenance

Inputs: Sentinel-1 RTC (CC-BY-4.0, via ASF), 3DEP (public domain), USGS NWIS (public domain),
JRC Global Surface Water (non-commercial terms unclear — flagged), NLCD (public domain),
NHD (public domain), GFM (Copernicus EMS). See `docs/DATA_REQUIREMENTS.md` for per-layer notes.






