# Success criteria

Three tiers. **Tier 1 is verifiable today**, with no dependencies and no estimation code.
Tier 2 becomes verifiable when stages run. Tier 3 requires the full scene set and is the
scientific claim. A run is only "successful" if every Tier 1 and Tier 2 gate passes; Tier 3
is reported, not gated, on a per-scene basis.

---

## Tier 1 — input contract (verifiable now)

Each gate maps to an assertion in `scripts\check_inputs.py`.

| # | Gate | Pass condition | How checked |
|---|---|---|---|
| 1.1 | All required inputs present | 0 missing of the `required` set | file exists, size > 0 |
| 1.2 | All rasters open | 0 exceptions from `rasterio.open` | open + read 1 pixel + `profile` |
| 1.3 | CRS declared | every raster has a non-empty CRS | `ds.crs is not None` |
| 1.4 | CRS is the expected one | matches `InputSpec.crs` | `ds.crs.to_epsg() == spec.epsg` |
| 1.5 | Extent covers the AOI | intersection area / AOI area >= 0.99 | `transform_bounds` → shapely-free box math |
| 1.6 | Not degenerate | valid-pixel fraction > 0.0 and > 1 distinct value | sampled read |
| 1.7 | SAR scene coverage | per scene, all 7 segments present for VV and VH | filename inventory |
| 1.8 | SAR fill flagged | fill fraction per scene recorded; `rise` mark expected north of 47.85°N | pixel count of −32768 |
| 1.9 | Gauges parse | every `*_63160*.rdb` yields >= 1 numeric WSE row | RDB column parse |
| 1.10 | Gauge units confirmed | column header contains `NAVD 1988` and `feet` | header regex |
| 1.11 | Manifest checksums | sha256 of every required input recorded | streaming hash |

> Gate 1.5 as of the current data store **fails for `permanent_water\*`** (tiles are 30–40 °N,
> AOI is 46.6–48.3 °N) and **warns for `dem\dem10m\*_corridor.tif`** (31.9 % valid by design).
> Expected, documented, does not block the pipeline — permanent-water correction is disabled
> until the correct tile is fetched.

---

## Tier 2 — mechanical correctness of the output

> **Implemented and enforced (2026-12).** `src/flooddepth/qa.py` computes every gate below
> from data; `qa/{scene}_checks.json` and `qa/run_checks.json` record pass/fail/skip with a
> detail string, and **a failing gate makes `run` exit nonzero**. Gates that cannot be
> evaluated report `SKIP`, never `PASS`.
>
> Currently implemented: 2.1 grid conformance, 2.2 non-negative, 2.3 support, 2.4 fill
> leakage, 2.5 max depth, 2.6 component sanity, 2.7 gauge MAE (SKIPs below 3 comparable
> gauges), 2.12 run-level grid consistency. **2.8 / 2.9 / 2.10 are not yet implemented** and
> are marked below.

Gates on the produced rasters. Any failure is a bug, not an accuracy shortfall.

| # | Gate | Pass condition |
|---|---|---|
| 2.1 | Grid conformance | every output raster has the canonical transform, shape, and CRS (exact match) |
| 2.2 | Depth non-negative | `min(D[valid]) >= 0` |
| 2.3 | Depth support | `D` is non-nodata **only** where `M` is true (0 pixels outside `M`) |
| 2.4 | No fill leakage | no output pixel equals a fill sentinel (`-32768`, `-9999`, `-999999`) |
| 2.5 | Plausible range | `max(D) <= 15 m` on this reach; values above are flagged and counted |
| 2.6 | Estuary/edge filter | 0 connected components of `M` touching only the grid edge with no DEM-valid boundary |
| 2.7 | Gauge WSE agreement | `median(abs(W_gauge - median(W in 3x3 around gauge)))` <= 0.5 m |
| 2.8 | Temporal monotonicity  **NOT IMPLEMENTED** — needs cross-scene extent comparison at run level. | flooded area: `near_crest > falling_limb` (662.8 km² → 225.7 km² in GFM) |
| 2.9 | Extent agreement  **NOT IMPLEMENTED** — SKIPs by design when GFM is the mask source. | IoU(depth>0, GFM flood class 1–3) >= 0.60 **if the mask is independent of GFM**. Trivially satisfied when GFM *is* the mask source, so it is reported as `not_applicable` in that case. |
| 2.10 | Determinism  **NOT IMPLEMENTED** — determinism is verified manually, not by the run. | two runs with the same config + inputs produce bit-identical depth rasters |
| 2.11 | Reproducibility | `manifest.json` records config hash, code version, package versions, all input sha256, all output sha256 |

Gate 2.7 is the one that catches the whole class of errors this project has already hit: wrong
datum, feet-vs-metres, wrong tile, wrong CRS. It is intentionally the tightest mechanical gate.

---

## Tier 3 — accuracy (reported, per scene)

Truth set: **6 in-reach gauges** (Fargo, Georgetown, Halstad, Thompson, Grand Forks, Oslo),
scene-time NWIS 63160 converted ft → m. Spatially held-out folds; never random pixels.

| Metric | Target (floodplain, D < 1 m) | Target (deep, D ≥ 1 m) | Source of target |
|---|---|---|---|
| ME (bias) | `|ME| <= 0.10 m` | `|ME| <= 0.30 m` | reported ±0.15 / ±0.8 m bands |
| MAE | `<= 0.20 m` | `<= 0.60 m` | FwDET v2.0 literature |
| RMSE | `<= 0.30 m` | `<= 1.00 m` | FwDET v2.0 literature (0.8–1.9 m vs model reference) |
| P95 absolute error | `<= 0.50 m` | `<= 2.00 m` | derived |
| Coverage of the σ band | 80–95 % of residuals inside `±1.96σ` | same | calibration check |
| n | `>= 4` gauges per scene | — | 6 in-reach; `rise` loses 2 |
| **Channel prior, leave-one-gauge-out** | ME <= 0.3 m, MAE <= 2.0 m | **ME -0.29 m, MAE 0.77 m, n=5** | **diagnostic only — not written to the product** |
| **Ungauged shoreline gap (spatial holdout)** | MAE <= 2.0 m would make it usable ungauged | **MAE 5.07 m, worst 18.1 m - FAILS** | `scripts/validate_spatial_holdout.py` |

**Hard limits, stated up front rather than discovered later:**

- **Ungauged operation is not claimed.** The spatial-holdout test (5.07 m MAE) shows the
  surface cannot predict an unsampled shoreline. This pipeline requires gauges.
- **Channel BED depth is not claimed.** Near-infrared lidar does not penetrate water, so the
  DEM holds the low-flow water surface in-channel. The pipeline reports *flood rise above
  baseflow*, and no target is set for depth above the bed. Bathymetry does not exist here.
- **`rise` scene:** Grand Forks and Oslo are fill. n = 4 there at best, and no claim north of
  47.85 °N.
- **n = 6, not n ≈ 20.** HWMs do not exist on this reach (verified: `[]`). AHPS crests are the
  same measurement as USGS 63160, so they add no independent points. Any result claiming more
  independent validation points than 6 is wrong.
- **DEM resolution is 10 m, not 1 m,** outside the 12 held tiles. Manifest records which was used.

---

## Definition of "end to end"

A single command produces, for every configured scene:

```
outputs\runs\{run_id}\
├─ manifest.json                     # Tier 1 + 2.11
├─ mask\{scene}_mask.tif             # boolean flood mask
├─ wse\{scene}_wse.tif               # water-surface elevation, NAVD88 m
├─ depth\{scene}_depth.tif           # depth, m  (Tier 2.1-2.6)
├─ depth\{scene}_depth_sigma.tif     # uncertainty, m
├─ validation\{scene}_gauges.csv     # per-gauge residuals (Tier 2.7)
├─ validation\summary.csv            # Tier 3 metrics per scene
└─ qa\{scene}_checks.json            # every Tier 2 gate, pass/fail with values
```

`qa\{scene}_checks.json` is the artefact to read first — it is the pipeline grading itself.

