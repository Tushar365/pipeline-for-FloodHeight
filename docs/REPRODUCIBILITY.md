# Reproducibility manifest — exactly what data is required

Generated after the Phase 2 cleanup. This is the authoritative list.

**Current `data\` total: 6.30 GB** (was 8.63 GB before cleanup).
**Minimal set to reproduce the product: 1.26 GB.**

---

## 1. REQUIRED to reproduce the output (1.26 GB)

These are the only files the pipeline reads on a full run.

| # | Path | Size | Contract |
|---|---|---:|---|
| 1 | `sentinel1\rtc20m\` | 725.0 MB | 70 tiles, 5 dates × VV/VH × 7 segments, float32, EPSG:32614, fill `-32768` (undeclared) |
| 2 | `sentinel1\rtc_utm15\` | 23.5 MB | 10 tiles, Hickson→Fargo seg1, **EPSG:4326** despite the name |
| 3 | `dem\dem10m\dem10m_redriver_fargo_oslo.tif` | 361.3 MB | float32, EPSG:4326, nodata `-9999`, 91.8 % valid |
| 4 | `permanent_water\*_50N*.tif` | 98.0 MB | 2 tiles (occurrence + seasonality), EPSG:4326, 100 % AOI overlap |
| 5 | `context\nlcd2021_landcover_reach.tif` | 24.5 MB | uint8, EPSG:5070, 30 m, nodata 0 |
| 6 | `context\nhd_redriver_mainstem.geojson` | 1.1 MB | EPSG:4326 LineStrings, 194 features |
| 7 | `usgs_gauges\` | 60.6 MB | 11 × `*_iv_63160*.rdb` + datum audit + hydrograph summary |
| 8 | `flood_extent\gfm\` | 1.1 MB | 6 tiles, uint8 EPSG:27705, nodata 255; valid in-reach on 2 of 6 |
| 9 | `_logs\gauge_lonlat.json` | 2 KB | gauge positions |
| 10 | `sentinel1\scene_water_levels.json` | 3 KB | scene UTC + gauge WSE |

Everything above is asserted by `scripts/check_inputs.py --grid` (18 checks, 0 fail).

---

## 2. VERIFICATION-ONLY, not needed to reproduce (4.7 GB)

Removing these does not change any output, but removes the ability to *check* the outputs.

| Path | Size | Purpose | Keep? |
|---|---:|---|---|
| `dem\tiles\` | 4,743 MB | 27 × 3DEP 1 m bare-earth tiles. Proves the 10 m DEM is bare earth (median diff **0.014 m**). | **Keep** — it is the only independent DEM check |
| `hwm\` | 84 MB | USGS STN archive + AHPS crests. Documents that **zero HWMs exist** on this reach. | Keep — provenance of the validation ceiling |
| `weather\` | 51 MB | GHCN-Daily. Justifies the autumn 2022 reference date (2023 pre-crest scenes all snow-covered). | Keep — provenance of a scene-selection decision |
| `context\nhd_flowlines_reach.geojson` | 40 MB | 11,537 flowlines | Optional |
| `context\nhd_waterbodies_reach.geojson` | 9.5 MB | 4,962 waterbodies | Optional |
| `context\govunits_*.geojson` | 5.2 MB | Admin boundaries | Optional |
| `report\` | 24 MB | Research figures + PDF | Keep — the write-up |
| `_logs\` | 0.6 MB | Download ledger, inventories, SHA-256 | **Keep** — acquisition provenance |

---

## 3. DELETED in Phase 2 (2.33 GB freed)

| Removed | Size | Evidence |
|---|---:|---|
| `altimetry\` | 824 MB | 6 ATL13 granules. Opened and inspected: **nearest beam 214 km from Fargo**, most 425–432 km. No beam crosses the reach. |
| `raw\meuse_2021\` | 831 MB | Different river, different country (Meuse/Limburg 2021). Never read by any code. |
| `sentinel1\rtc\` | 461 MB | Superseded 20 m retry set; no code path reads it. |
| `permanent_water\*_40N_*` | 84 MB | Bounds `30–40 °N`; the AOI is `46.6–48.25 °N`, i.e. **0 % overlap**. Replaced by the `50N` tiles. |
| `_tools\pylibs\` + `_pip\` | 186 MB | Vendored libraries built for **CPython 3.14**; they actively break imports under 3.12. The repo uses its own `.venv`. |
| **Total** | **2.33 GB** | |

### Preserved from `_tools\`

The 113 acquisition scripts (`get_dem.py`, `get_rtc.py`, `get_gfm.py`, …) are the
**provenance record of how every input was obtained**. Copied to
`archive\acquisition_scripts\` (0.2 MB) before deletion. The vendored libraries they were
run against are gone, but the scripts document URLs, parameters and verification logic.

---

## 4. Known-unremovable residue

Empty, locked directories owned by an app-container SID (`S-1-4-884...`). Zero files, zero
bytes. `icacls`, `takeown`, `Remove-Item -Force` all fail. Cosmetic only:

- `raw\meuse_2021\_tmp\`, `_tmp2\` and children
- `pip-install-if0ga1s7\`, `pip-ephem-wheel-cache-*\`, `pip-unpack-*\`, `pip-build-tracker-*\`
- `_tools\` (partially)

---

## 5. To reproduce from scratch

```powershell
cd D:\projects\flood-depth-FH_D\0001\flood-depth-pipeline\data\pipeline--v.1
$env:PYTHONPATH=''   # .venv/Lib/site-packages/flooddepth.pth makes the package importable

# verify the required set is intact
.\.venv\Scripts\python.exe scripts\check_inputs.py --grid     # expect 16 pass / 2 warn / 0 fail
.\.venv\Scripts\python.exe -m pytest tests -q                 # expect 39 pass

# reproduce
.\.venv\Scripts\python.exe -m flooddepth.cli run --config configs\red_river_2023.toml
```

Outputs land in `outputs\runs\rr2023_v1\` with a `manifest.json` recording every input's
SHA-256, the config hash and package versions. Two runs produce bit-identical depth rasters.

### Re-acquiring the deleted verification data

| Deleted | How to get it back |
|---|---|
| `altimetry\` | `python scripts/fetch_altimetry.py --atl13` (needs `.env` credentials — but see §6) |
| `raw\meuse_2021\` | not needed; unrelated site |
| `sentinel1\rtc\` | superseded; do not re-acquire |
| `permanent_water\*_40N_*` | do not re-acquire; wrong hemisphere of the tile grid |
| `_tools\pylibs\` | do not re-acquire; use `.venv` |

---

## 6. Two standing caveats

1. **No independent height validation exists for this reach.** ICESat-2 beams do not cross it
   (nearest 214 km), and the 2023 SWOT swaths reach only the Fargo end (~20 of 151 km)
   with no dated node series. Every accuracy figure is **gauge-internal**
   (leave-one-gauge-out), not truth-referenced. Correct statement:
   *"consistent with the gauge network to about 0.75 m MAE"* — a gauge-spline diagnostic, not
the written FwDET raster (which scores about 5 m).
2. **In-channel depth is flood rise above baseflow, not depth above the bed.** Near-infrared
   lidar does not penetrate water, so the DEM holds the low-flow surface inside the channel.
   Bathymetry does not exist in this dataset.

