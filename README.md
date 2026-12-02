# Flood-depth pipeline — Red River of the North

Water-surface elevation (WSE) and flood depth, in NAVD88 metres, from Sentinel-1 RTC
imagery plus a DEM. Extent → boundary WSE → interpolated WSE surface → depth = WSE − DEM.

**Status:** `v0.2` — runs end to end on a small AOI. Mask -> FwDET -> uncertainty ->
gauge validation, with a manifest and per-scene QA gates. Verified deterministic.
Full-corridor runs need tiling or a scanning FwDET implementation (see `docs/TEST_RUN.md`).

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

# 1. Verify every declared input against its contract (rasterio needed for --grid)
python scripts\check_inputs.py --grid

# 2. Show the run plan without computing anything
python -m flooddepth.cli plan --config configs\red_river_2023.toml

# 3. End-to-end run on a small AOI (16 GB RAM friendly)
python -m flooddepth.cli run --config configs\red_river_2023.toml `
  --scenes near_crest --bbox -96.83 46.83 -96.74 46.89
```

Outputs land in `outputs\runs\{run_id}\`: `manifest.json`, `mask/`, `wse/`, `depth/`,
`validation/`, `qa/`.

> **16 GB / no GPU:** use `--bbox` on every development run. Nothing needs a GPU; the
> constraint is AOI size because `griddata` is the memory hotspot. Measured figures and
> the full-corridor options are in `docs/TEST_RUN.md`.

## Documentation

| Document | Contents |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Module layout, the adapter seam, data flow |
| [`docs/METHOD.md`](docs/METHOD.md) | The algorithm stage by stage, with formulas |
| [`docs/SUCCESS_CRITERIA.md`](docs/SUCCESS_CRITERIA.md) | Measurable pass/fail gates |
| [`docs/DATA_REQUIREMENTS.md`](docs/DATA_REQUIREMENTS.md) | Every input file, contract, and current status |
| [`docs/REPRODUCE.md`](docs/REPRODUCE.md) | Cold-start reproduction, step by step |
| [`docs/TEST_RUN.md`](docs/TEST_RUN.md) | Small-AOI test runs and the memory budget |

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
