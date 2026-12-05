# Method

Target quantity: **water-surface elevation (WSE)** in NAVD88 metres, and **depth** = WSE − DEM.
FwDET v2.0 (Cohen et al. 2019) with the two v2.0 additions the CSIRO reference implementation
lacks: a cost-raster barrier and a coastal filter.

> **Validity limit, measured.** This method needs gauges. With a gap in the sampled
> shoreline, surface error rises to **5.07 m MAE** (worst 18.1 m); with the 6 gauges in
> place it is 0.73 m. See `VALIDATION_RESULTS.md` and
> `scripts/validate_spatial_holdout.py`. Do not present the 0.73 m figure as an ungauged
> retrieval accuracy.

## 0. Notation

| Symbol | Meaning |
|---|---|
| `M` | boolean flood mask on the canonical grid |
| `Z` | bare-earth DEM on the canonical grid (m, NAVD88) |
| `∂M` | boundary cells of `M` |
| `W` | water-surface elevation field (m, NAVD88) |
| `D` | water depth = `W − Z`, clipped at 0 |

## 1. Flood mask (`s01_mask`)

> **On this reach the mask does NOT come from SAR thresholding.** VV and VH are
> statistically identical over flood and dry land (VV −8.9 vs −9.1 dB), so no threshold
> can separate them; see `docs/DATA_DEFECTS.md` D3 for the four tests that establish this.
> The default is `[mask].method = "gfm"`, i.e. the Copernicus EMS GFM extent, recorded as
> an external product in the manifest. The method below is kept for reaches where the
> SAR retrieval does work.



Input: VV and VH gamma-0 backscatter for one scene.

```
valid = (VV > 0) & (VH > 0)          # both polarities; rejects the -32768 fill
M_raw = valid & (VH < t_vh)          # default t_vh = -17 dB, configurable per scene
M     = open(M_raw, disk=1)          # remove single-pixel speckle
```

VV is retained for the `s05` cross-check (`VV < -12 dB` should agree with `VH` on >85% of `M`).
Thresholds are **per-scene config values**, not constants — the snow assessment in the manifest
shows all 2023 pre-crest scenes were snow-covered, so a database-derived threshold will not
transfer between dates.

- `rise` scene: restrict to `lat < 47.85` — north of that is fill (verified: `rise_vv_seg5` is
  0.7 % `-32768`; `final_gauge_coverage.json` marks GrandForks/Oslo `FILL`).
- GFM extent (`flood_extent\gfm\*.tif`, classes 1–3) is an **independent cross-check only**,
  available for 2 of 6 dates.

## 2. Remove permanent water (`s02_watermask`)

```
M_flood = M & ~(JRC_occurrence >= 50%) & ~(NLCD in {11, 12})
```

Rationale: false positives concentrate on permanent river/lake surfaces. This is the
"permanent water correction" stage present in the reference implementation.

> **Status: working.** The correct JRC `50N` tiles were fetched (100 % AOI overlap) and
> `[permanent_water].enabled = true`. Measured on the 2023-04-26 scene: 3.0 % of flood
> pixels removed as permanent water, a further 1.2 % as non-floodable land cover.

## 3. Boundary WSE (`s03_fwdet` part 1)

```
∂M   = M & ~erode(M)                       # 1-pixel inner boundary
Zb   = Z[∂M]                               # boundary elevations = WSE samples
```

The boundary is *inside* the water mask, so `Zb` approximates the water surface where it meets
land. Per v2.0 we add a **cost-raster barrier**: boundary cells adjacent to a permanent-water
or steep-slope pixel are excluded, because there the "shoreline" is the channel bank, not the
flood edge.

## 4. Interpolate the WSE surface (`s03_fwdet` part 2)

```
W = interpolate(Zb at ∂M, method='linear', fill=NaN) over the full grid
```

- `linear` (default), `nearest` + Gaussian smoothing, are both supported; the method is recorded
  in the manifest.
- Cells that remain `NaN` after interpolation are **outside the flood**, and are set to nodata
  rather than extrapolated. Extrapolating is what produces the "depth in every low spot"
  artefact.
- v2.0 **coastal filter**: drop connected components of `M` that touch the grid edge without
  also touching a DEM-valid boundary (disconnected-water removal).

## 5. Depth

```
D = max(W - Z, 0)
D[~M] = NaN
D[Z == DEM_nodata] = NaN
```

## 6. Channel prior (`s04_channel`) — **validated but NOT in the product**

> **Read this first.** `s04_channel` builds a gauge-anchored channel water surface and scores
> it leave-one-gauge-out. **That surface is never written to any raster.** `cli.py` writes
> `fw.wse` (pure FwDET) to `wse/` and `depth/`. The module exists to measure how well a
> channel prior *would* do; it is not wired into the output. Numbers quoted below are
> diagnostics, not product accuracy.

**Problem.** FwDET estimates the water surface from the floodplain edge. Gauges sit in the
river channel, which a floodplain mask does not cover: with GFM as the mask, all 5 in-reach
gauge pixels fell outside it. Interpolating the surface near the river from the far flood
edge is what produced the +2.3 to +6.9 m FwDET-vs-gauge residuals.

**Method.**

```
river  = rasterise(NHD mainstem) on the canonical grid
prior  = interp(gauge WSE, by latitude) over river pixels   # along-channel proxy
```

Latitude is the along-channel coordinate because the reach runs essentially north–south
(Fargo 46.86 °N → Oslo 48.19 °N) over 151 km, so the error is small relative to gauge spacing.

**Validation is leave-one-gauge-out.** Each gauge is predicted from the others only.
**n = 5, not 6**: Thompson sits 447 m from the rasterised NHD line, so `sample_raster_at`
returns NaN and that fold is skipped. (It was 6 before the bounds fix; the audit caught the
difference between 0.73 m over 6 gauges and 0.76 m over 5.)

**Interpolation choice.** A water-surface profile is smooth, so a straight line between
gauges 20–45 km apart is the wrong model. Measured leave-one-out across all 5 scenes:

| Scene | linear MAE | **spline MAE** | linear max err | **spline max err** |
|---|---:|---:|---:|---:|
| autumn2022_reference | 3.761 | **3.440** | 9.21 | **5.20** |
| rise | 2.777 | **2.005** | 7.04 | **2.89** |
| near_crest | 1.484 | **0.728** | 4.04 | **2.54** |
| falling_limb | 1.487 | **0.658** | 5.29 | **2.54** |
| post_flood | 2.212 | **1.375** | 6.69 | **2.01** |

A natural cubic spline beats linear on every date. `s04` defaults to `interp = "spline"`.

**Diagnostic score** (held out, spline, 5 folds — *not* product accuracy):

| Scene | n folds | ME | MAE | RMSE |
|---|---:|---:|---:|---:|
| near_crest 2023-04-26 | 5 | −0.29 m | 0.77 m | 1.20 m |
| falling_limb 2023-05-08 | 5 | −0.60 m | 0.74 m | 1.18 m |

**This number contains no satellite and no DEM data.** It is a spline through gauge WSE.
It is the same estimator as the "gauges alone" row in `VALIDATION_RESULTS.md`, scored on
a different gauge subset — the two are **not** a method comparison. Do not present 0.73 m
or 0.77 m as pipeline accuracy.

**Remaining limitation.** Even if wired in, this anchors the *surface*, not the bed.
`D = WSE − DEM` still needs a bare-earth DEM (see D1).

## 6b. Channel depth — what the number actually means

Near-infrared lidar does not penetrate water, so `Z` inside the channel is the **low-flow
water surface on the DEM acquisition date**, not the bed. Therefore:

```
in-channel D = flood WSE − low-flow WSE = flood RISE above baseflow
```

At Fargo on 2023-04-26 that is 271.24 − 267.72 = 3.52 m of flood rise. It is **not** 3.52 m
of water depth. There is no bathymetry in this dataset (no cross-sections, no rating-curve
bed geometry), so bed depth cannot be computed from these inputs by any method.
Outside the channel the DEM is ordinary bare earth and `D` is a real depth.

Two options for real bed depth, both needing new data:

| Option | Mechanism | Status |
|---|---|---|
| A. Gauge-anchored channel | set `W` in-channel to the scene-time gauge WSE (bilinear along the mainstem) | planned, `s04` |
| B. Bathymetry raster | add a bed-elevation correction if one is ever acquired | not available |

If neither is enabled, `s04` writes channel cells as **nodata** and the uncertainty band widens
to ±0.8 m there. We do not silently report an unvalidated channel depth.

## 7. Uncertainty (`s05`)

Depth-dependent, from the measured error structure:

```
σ(D) = 0.15 m                 for D < 1.0 m
σ(D) = 0.15 + (0.65/9)·(D-1)  for 1.0 <= D < 10 m
σ(D) = 0.80 m                 for D >= 10 m
```

Published as `{scene}_depth_sigma.tif` and summarised per class (shallow / mid / deep,
channel / floodplain) in the validation CSV. A single MAE is explicitly **not** reported.

## 8. Validation (`s06_validate`)

Truth = scene-time gauge WSE from NWIS parameter **63160** (feet above NAVD88; ×0.3048).
AHPS crests are **not** truth — they reproduce USGS 63160 to 0.000 ft, i.e. they are the same
measurement. HWMs do not exist on this reach (`stn_hwm_reach_subset.json` is `[]`), so the
ceiling is **n = 6 in-reach gauges**, not n ≈ 20.

```
for each spatial fold f:                 # folds are blocks along the river, not random pixels
    fit  : any bias correction / channel interpolation on folds != f
    score: residual = W_gauge - W_predicted at gauges in fold f
```

Reported per scene: n, ME, MAE, RMSE, P95 |error|, and a per-depth-class breakdown.
Random-pixel CV is forbidden: neighbouring pixels are not independent and it inflates scores.

## 9. Reference implementation to lift

`flood-depth-research\code\water-depth-estimation\hydrological_connectivity\processing\fwdet_task.py`
(one file, standard scientific Python). What to change when lifting:

| Reference | Change |
|---|---|
| Hard-coded `EPSG:3577` | parameterise CRS; we use EPSG:32614 |
| `gdal`/`WarpedVRT` per call | warp once to the canonical grid, reuse |
| `np.ma` masked arrays throughout | explicit `valid` boolean; masked arrays leak through `np.where` |
| No cost raster, no coastal filter | add both (§3, §4) |
| Writes COG with `nodata=nan` | write `nodata=-9999`; NaN nodata is unreadable in QGIS/ArcGIS |
| Reads whole DEM per tile | windowed reads; 1 m tiles are 10 012 x 10 012 |

Not reused: the `mdb_fwdet` dask/S3 layer, `.env` config, MDB region hard-coding.


