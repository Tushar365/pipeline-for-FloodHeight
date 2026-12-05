# Validation results — what this pipeline can and cannot do

**This is the most important document in the repo.** It records the measurements that
constrain what the project may claim. Read it before quoting any number.

Date of measurements: run against the full 20.9 Mpx corridor, 2023-04-26 scene.

---

## 1. Headline: the satellite does not replace the gauges

The pipeline produces a water-surface elevation map. The question that matters is whether
that map works **where there are no gauges** — because that is the only reason to use
satellite data at all.

**It does not.** Measured three ways:

### Test A — leave-one-gauge-out, gauges vs satellite

| Held-out gauge | Actual | Gauge spline (5 others) | FwDET satellite | Winner |
|---|---:|---:|---:|---|
| Fargo | 271.24 m | 271.57 m | *no data* | gauge |
| Georgetown | 267.20 m | 267.10 m | *no data* | gauge |
| Halstad | 262.30 m | 262.39 m | *no data* | gauge |
| Thompson | 253.80 m | 253.23 m | *no data* | gauge |
| Grand Forks | 250.13 m | 250.87 m | 252.44 m | **gauge** |
| Oslo | 246.86 m | 244.33 m | *no data* | gauge |

- **Gauge spline: MAE 0.73 m**
- **FwDET: 2.31 m, scorable at only 1 of 6 gauges**

Five of six gauges fall *outside* the flood mask, because a gauge sits in the channel and
the mask covers the floodplain.

### Test B — gauges alone, no satellite data at all

A 1-D valley profile fitted only to gauge readings:

| Estimator | Data used | n | MAE |
|---|---|---:|---:|
| Gauge spline, all gauges | gauges only — no satellite, no DEM | 6 | **0.73 m** |
| Same spline, Thompson skipped | gauges only — no satellite, no DEM | 5 | **0.77 m** |
| FwDET (the written raster) | satellite mask + DEM | 1 | **5.10 m** |
| FwDET, spatial holdout | satellite mask + DEM | 8,334 px | **5.07 m** |

> **Correction (2026-12 audit).** An earlier version of this table had rows "Gauges alone
> 0.73 m" and "Full pipeline 0.76 m", implying two different methods. They are the **same
> estimator on different gauge subsets**: 0.73 m scores all 6 gauges, 0.77 m scores 5 because
> Thompson sits 447 m from the rasterised NHD line and `sample_raster_at` returns NaN there.
> Neither number contains satellite or DEM data. The "full pipeline" label was wrong.
>
> Also: `s04_channel` computes a gauge-anchored prior for this score but **`cli.py` writes
> `fw.wse` (pure FwDET)** — the prior is never written to a raster.

**The satellite contributes extent, not height.** The only rows that measure the satellite
are the two FwDET rows, and they are the worst in the table.

Even with only two anchors (Fargo and Oslo, 200 km apart), the gauge-only interpolation
scores **MAE 0.72 m** — better than FwDET's 2.31 m.

### Test C — spatial holdout on the flood edge (the fair test)

The only way to test the satellite method without gauges: block out an entire latitude
band of shoreline, rebuild the water surface from the remaining shoreline, and predict the
held-out band.

| Held-out band (UTM northing) | n pixels | Bias | **MAE** | Worst |
|---|---:|---:|---:|---:|
| 5197830–5219687 (south) | 2,096 | −6.03 m | **6.09 m** | 9.02 m |
| 5285257–5307113 (north) | 1,684 | −11.01 m | **11.04 m** | 18.13 m |
| 5307113–5328970 (far north) | 4,554 | −1.30 m | **2.40 m** | 12.87 m |

**2.4–11.0 m MAE per band, 5.07 m overall, over a gap in the shoreline.**

### Why

The FwDET assumption is that the water surface is smooth and near-flat. Over a 150 km reach
with a real longitudinal slope, backwater effects and channel geometry, that assumption
breaks down. Nearest-boundary assignment propagates one stretch of shoreline elevation
across features it cannot see.

The 0.73 m figure that looks good is **the gauges doing the work**, not the satellite.

---

## 2. What the pipeline is actually good for

| Capability | Status | Evidence |
|---|---|---|
| **Flood extent** | ✅ good | GFM mask reproduces the reported figures exactly (see §3) |
| **Water surface where gauges are dense (20–45 km)** | ✅ good | MAE 0.73 m, but gauge-driven |
| **Water surface on an ungauged reach** | ❌ **fails** | 2.4–11.0 m MAE per band, 5.07 m overall (Test C) |
| **Depth on the floodplain** | ⚠️ extent × DEM, inherits both errors | not independently validated |
| **Depth in the channel** | ❌ not possible | DEM holds the low-flow water surface, not the bed; no bathymetry |
| **Own SAR flood retrieval** | ❌ not possible here | proven below chance, see `DATA_DEFECTS.md` D3 |

### Correct way to describe the product

> A flood **extent** map from Copernicus GFM, combined with a gauge-anchored water-surface
> interpolation, giving floodplain water-surface elevation to ~0.75 m where gauges exist
> every 20–45 km. **It is not an ungauged height retrieval.**

Incorrect (and previously implied): "satellite-derived flood depth".

---

## 3. Extent reconciliation — resolved, no bug

An earlier note in this repo claimed the pipeline's extent disagreed with `FINAL_REPORT.md`
by 1.4–2.0×. **That was a comparison of two different bounding boxes, not a bug.**

| Date | Whole tile | Wide bbox | Tight reach | SAR corridor |
|---|---:|---:|---:|---:|
| 2023-04-26 | 2,273.9 km² | **662.8** ← report | 333.5 km² | 403.9 km² |
| 2023-05-08 | 727.3 km² | **225.6** ← report | 160.0 km² | 160.0 km² |

- `FINAL_REPORT.md` counted the **wide** bbox `(-97.60, 46.20, -96.35, 48.60)`.
- The pipeline counts the **SAR corridor** `(-97.31, 46.75, -96.60, 48.20)`.
- Recomputed wide-bbox values (662.8, 225.6) match the report to **0.1 km²**.

Both are correct. **Any quoted extent number must state its bounding box.**

---

## 4. What would change the verdict

| Requirement | Why it matters | Status |
|---|---|---|
| **Surveyed high-water marks** | the only true independent check; zero exist on this reach | outstanding — request from ND SWC / USACE St. Paul; see `GROUND_TRUTH.md` |
| **Calibrated hydrodynamic model** | independent estimate, different error structure | outstanding |
| **Bathymetry / channel cross-sections** | the only route to channel bed depth | outstanding |
| **Altimetry over the reach** | would give independent height | ❌ unsuitable here — ICESat-2 misses by 214 km; SWOT reach exists but 2023 swaths cover only the Fargo end (~20 of 151 km) and its node WSE is undated (`GROUND_TRUTH.md` §4.3) |
| **A flood mask that reaches the channel** | would let FwDET be scored at more gauges | ❌ SAR thresholding fails on this reach |

---

## 5. How to reproduce these results

```powershell
cd D:\projects\flood-depth-FH_D\0001\flood-depth-pipeline\data\pipeline--v.1
.\.venv\Scripts\python.exe -m flooddepth.cli run --config configs\red_river_2023.toml
```

Prints per-scene mask extent, FwDET range, channel prior leave-one-out, and gauge
comparison.

Reproduce Test C with:

```powershell
.\.venv\Scripts\python.exe scripts\validate_spatial_holdout.py
```

It rebuilds the held-out surface from the remaining shoreline and prints per-band and
OVERALL bias, MAE and worst case (current OVERALL: bias −4.45 m, MAE 5.07 m, worst 18.13 m).


