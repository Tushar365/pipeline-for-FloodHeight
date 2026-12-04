# Data requirements

The complete input list, with the contract each file must satisfy. Paths are relative to
`flood-depth-pipeline\data\`. `scripts\check_inputs.py` asserts every row marked **required**.

## Tier 0 — to run end to end, minimum viable set

Six files/families. Nothing else is needed for a first depth raster.

| # | Need | Path pattern | Contract | On disk |
|---|---|---|---|---|
| 1 | SAR scene, VV+VH | `sentinel1\rtc20m\{scene}_{vv,vh}_seg{2,3,4_p1,4_p2,5,6_p1,6_p2}.tif` | float32 gamma-0, EPSG:32614, ~20 m, fill `-32768`, **no declared nodata** | 70 files / 725 MB, 5 scenes ✅ |
| 2 | DEM | `dem\dem10m\dem10m_redriver_fargo_oslo.tif` | float32, EPSG:4326, 20 m, nodata `-9999`, 100 % valid | ✅ |
| 3 | Flood-mask rule | `configs\red_river_2023.toml` → `[mask] vh_threshold_db` | scalar, per scene | ✅ (config) |
| 4 | Gauge WSE (validation) | `usgs_gauges\{site}_iv_63160_flood_window.rdb` | NWIS RDB, ft above NAVD88, col `*_63160` | 11 sites ✅ |
| 5 | Gauge position | `_logs\gauge_lonlat.json` | `{site: [name, lat, lon]}` | ✅ |
| 6 | Scene times | `sentinel1\scene_water_levels.json` | UTC + m NAVD88 per gauge per scene | ✅ |

That is enough for `s01 → s03 → s05 → s06`. `s02` and `s04` are optional corrections.

## Tier 1 — required for the full method

| Need | Path | Contract | Status |
|---|---|---|---|
| Permanent-water occurrence | `permanent_water\occurrence_..._50N...tif` | uint8 0–100, EPSG:4326, 0.00025° | ❌ **WRONG TILE** — on disk is `..._100W_40Nv1_4_2021.tif`, bounds `-100..-90, 30..40°N`; AOI is 46.6–48.3°N. Re-download the 50 °N tile. `s02` disabled until then. |
| Seasonality | `permanent_water\seasonality_..._50N...tif` | uint8 0–12, same grid | ❌ same defect |
| Landcover | `context\nlcd2021_landcover_reach.tif` | uint8, EPSG:5070, 30 m, nodata 0, classes 11/12 = water | ✅ covers reach (`-97.645..-96.34, 46.591..48.409`) |
| Mainstem centreline | `context\nhd_redriver_mainstem.geojson` | EPSG:4326 LineString, 194 features | ✅ |
| Flowlines (context) | `context\nhd_flowlines_reach.geojson` | EPSG:4326, 11 537 features | ✅ |
| GFM flood extent (cross-check) | `flood_extent\gfm\ENSEMBLE_FLOOD_2023{0426,0508}T*.tif` | uint8, EPSG:27705, 20 m, nodata 255, flood = classes 1–3 | ✅ 6 tiles, but only these 2 intersect the reach |

## Tier 2 — optional / degraded-mode

| Need | Path | Contract | Status |
|---|---|---|---|
| 1 m DEM | `dem\tiles\USGS_1M_14_x*.tif` | float32, **EPSG:26914**, 1 m, nodata `-999999` | ✅ **27 of 27 present (4.4 GB)**. Cross-check only: covers 21.1 % of the corridor and cannot improve a 20 m output grid |
| 1 m DEM plan | `dem\coverage_plan_corrected_2km.json`, `dem\remaining_tiles.json` | tile list + URLs | ✅ plan only |
| SAR segment 1 | `sentinel1\rtc_utm15\{scene}_{vv,vh}_seg1_utm15.tif` | **EPSG:4326**, 535x575, ~0.00027° | ⚠️ misnamed; different grid from `rtc20m\seg2`; cannot mosaic without resample. Hickson→Fargo only |
| Earlier SAR set | *deleted* | — | superseded by tc20m; removed in cleanup |
| AHPS crests | `hwm\ahps_2023_crest_reconciliation.json` | derived from USGS 63160 | ⚠️ **not independent truth** — Δ = 0.000 ft vs USGS |
| Snow assessment | `weather\snow_ice_assessment.json` | justifying the autumn reference date | ✅ not an estimator input |
| GHCN station data | `weather\*.csv.gz`, `ghcnd-*.txt` | — | ✅ not an estimator input |
| Meuse 2021 test site | `raw\meuse_2021\` | different reach, 831 MB | test fixture only |

## Not inputs

| Path | Why |
|---|---|
| `_tools\` (181 MB) | vendored `pylibs` for cp314 + ~110 one-off acquisition scripts. Importing from it breaks on Python 3.11/3.12. Use a real venv. |
| `pip-build-tracker-*`, `pip-install-*`, `pip-unpack-*`, `_tmp*` | empty locked pip debris (app-container SID); harmless |
| `hwm\stn_hwm_reach_subset.json` | `[]` — zero HWMs exist on this reach |
| `report\figures\*` | research report artefacts |

## Gaps that constrain what the pipeline may claim

1. **No high-water marks.** 39 826 STN marks filtered → 0 in the corridor; 334 flood events
   enumerated → none on this river. Validation ceiling is the 6 in-reach gauges.
2. **No independent crest source.** AHPS = USGS 63160. Do not count them twice.
3. **`rise` scene has no data north of ~47.85 °N** (Grand Forks, Oslo are fill). Config carries
   `valid_aoi_north` per scene.
4. **14 of 27 1 m DEM tiles missing** (2.69 GB). 10 m envelope is the operative DEM.
5. **DEM geoid model unresolved** (12B vs 18). NAVD88 is certain; the specific model is not.
   Recorded as a known unknown; affects absolute WSE at the centimetre level, not depth.
6. **GFM covers 2 of 6 dates.** Usable as IoU cross-check only.
7. **JRC licence for commercial reuse unclear** — flagged before any commercial use.

## Downloading the missing inputs

Only one is blocking:

```
# JRC Global Surface Water — 50N tile (occurrence + seasonality)
#   source: https://global-surface-water.appspot.com/download
#   tiles:  occurrence_100W_50Nv1_4_2021.tif
#           seasonality_100W_50Nv1_4_2021.tif
#   place in: data\permanent_water\
```

The 14 missing 1 m DEM tiles are listed with URLs in `dem\remaining_tiles.json` and
`dem\coverage_plan_corrected_2km.json` — optional, improves resolution only.

