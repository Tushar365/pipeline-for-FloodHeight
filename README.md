# Flood-depth pipeline — Red River of the North

Water-surface elevation (WSE) and flood depth, in NAVD88 metres, from Sentinel-1 RTC
imagery plus a DEM. Extent → boundary WSE → interpolated WSE surface → depth = WSE − DEM.

**Status:** `v0.5` — runs end to end on the **full 20.9 Mpx corridor in ~131 s** with a
fast EDT-based FwDET, manifest and per-scene QA gates, verified deterministic.

**Read [`docs/DATA_DEFECTS.md`](docs/DATA_DEFECTS.md) before trusting any depth value.**

Current state: extents come from GFM (2 of 6 dates), the channel water surface is
gauge-anchored and leave-one-gauge-out validated (**MAE 0.76 m**), runs are deterministic,
and the DEM is verified bare-earth against an independent product (median difference
0.014 m).

**No independent height validation exists for this reach.** ICESat-2 beams do not cross it
(nearest 214 km) and SWOT coverage is unconfirmed — see `docs/HOW_TO_GET_WATER_HEIGHT.md`
Part 3. Every accuracy figure here is **gauge-internal**, not truth-referenced. The honest
statement is "consistent with the gauge network to 0.76 m MAE", not "accurate to 0.76 m".

**Read the semantics carefully.** Near-infrared lidar does not penetrate water, so the DEM
holds the *low-flow water surface* in the channel. In-channel the pipeline therefore reports
**flood rise above baseflow**, not depth above the bed. Bed depth is not recoverable — no
bathymetry exists in this dataset. This is documented in `docs/DATA_DEFECTS.md` D1
(which also retracts an earlier, incorrect diagnosis of mine).

## Where this lives

```
flood-depth-pipeline\
├─ data\                     <- read-only input store (DEM, SAR, gauges, ...)
│  └─ pipeline--v.1\         <- THIS repo
└─ pipeline--v.1\            <- locked by sandbox ACL; unusable
```

> **Caveat:** the intended location `flood-depth-pipeline\pipeline--v.1\` is owned by an
> app-container SID and denies writes (`icacls` fails too). This repo was therefore
> initialised at `data\pipeline--v.1\`. Move it up one level when you have permission:
> `Move-Item data\pipeline--v.1 ..\pipeline--v.1`. All paths in the config are relative,
> so the move only requires editing `repo_root` depth in `configs\red_river_2023.toml`.

## Quick start

```powershell
cd D:\projects\flood-depth-FH_D\0001\flood-depth-pipeline\data\pipeline--v.1
$env:PYTHONPATH = "$PWD\src"
#.venv is already created with numpy/scipy/rasterio/pytest
.\venv\Scripts\python.exe -m pytest tests -q      # 30 tests

# 1. Verify every declared input against its contract (rasterio needed for --grid)
python scripts\check_inputs.py --grid

# 2. Show the run plan without computing anything
python -m flooddepth.cli plan --config configs\red_river_2023.toml

# 3. End-to-end run. Full corridor is ~150 s / <2 GB.
python -m flooddepth.cli run --config configs\red_river_2023.toml

#    ...or restrict to one scene / a small AOI while developing
python -m flooddepth.cli run --config configs\red_river_2023.toml `
  --scenes near_crest --bbox -96.83 46.83 -96.74 46.89
```

Outputs land in `outputs\runs\{run_id}\`: `manifest.json`, `mask/`, `wse/`, `depth/`,
`validation/`, `qa/`.

> **16 GB / no GPU:** the full corridor now runs in ~150 s and under 2 GB, because FwDET
> uses a Euclidean distance transform instead of `griddata`. No GPU is used or needed.
> See `docs/TEST_RUN.md`.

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
.\venv\Scripts\python.exe scripts\repair_env.py
```

## Documentation

| Document | Contents |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Module layout, the adapter seam, data flow |
| [`docs/METHOD.md`](docs/METHOD.md) | The algorithm stage by stage, with formulas |
| [`docs/SUCCESS_CRITERIA.md`](docs/SUCCESS_CRITERIA.md) | Measurable pass/fail gates |
| [`docs/DATA_REQUIREMENTS.md`](docs/DATA_REQUIREMENTS.md) | Every input file, contract, and current status |
| [`docs/REPRODUCE.md`](docs/REPRODUCE.md) | Cold-start reproduction, step by step |
| [`docs/TEST_RUN.md`](docs/TEST_RUN.md) | Run times, memory budget, small-AOI testing |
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
