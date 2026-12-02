# How to get flood water HEIGHT from satellite — research findings

The question: *from a satellite image of a flood, how do you obtain the water surface
height?* This document separates the problem into its four genuinely different families,
states what each can and cannot deliver, and records which data actually exists over this
reach (verified via NASA CMR, not assumed).

**Scope note.** "Water height" is ambiguous and the ambiguity is where most projects go
wrong. Three different quantities are routinely conflated:

| Quantity | Symbol | Meaning | How hard |
|---|---|---|---|
| **Water surface elevation** | WSE | absolute height of the water surface above a datum (e.g. NAVD88 metres) | needs a datum-tied observation |
| **Water depth** | D = WSE − Z_bed | thickness of the water column | needs WSE **and** bed elevation |
| **Flood rise** | WSE − Z_lowflow | how far the water rose above its baseline | needs WSE and a wet-season reference surface |

A satellite measures **extent** directly and **elevation** only indirectly. There is no
sensor that simply reports "the water is 4.3 m deep here." Everything below is a way of
recovering elevation from something else.

---

## Part 1 — The four approaches

### A. Optical / SAR imagery + DEM → FwDET (what this project does)

**Inputs:** a flood extent mask + a bare-earth DEM.
**Idea:** the water surface is nearly flat. Sample the DEM along the flood edge (where the
water meets dry land, so DEM ≈ water surface) and interpolate that surface inland. Depth is
then WSE − DEM.

- **Used by:** FwDET (Cohen et al. 2019), the CSIRO implementation in
  `flood-depth-research/code/`, and this pipeline's `s03_fwdet`.
- **Delivers:** relative depth over the floodplain.
- **Cannot deliver:** anything inside the channel (the DEM is the water surface there, so
  depth collapses to ~0), and it inherits the *mask's* errors one-for-one.
- **Accuracy:** 0.8–1.9 m RMSE against hydrodynamic models (Travert 2026 review).
- **Cost:** free; needs only a mask and a DEM.

This family is **only as good as the mask**. Our own measurements this week: when the mask
is wrong, the depth is wrong by exactly as much.

### B. Satellite radar altimetry → direct WSE (the true height measurement)

**Inputs:** a radar altimeter track (ICESat-2, SWOT, Sentinel-3/6, Jason).
**Idea:** the altimeter measures range to the surface and, with a precise orbit, gives an
absolute ellipsoidal/orthometric height directly. **This is the only satellite family that
measures height rather than inferring it.**

- **ICESat-2 (ATL13):** photon-counting lidar, ~10 m along-track, designed for *inland
  water*. Gives water surface height per water body. Great vertical accuracy
  (~10 cm), but it is a **narrow swath** — a line, not a map. Opportunistic sampling.
- **SWOT (KaRIn):** the purpose-built mission. Two-dimensional swath (~50–120 km) with
  ~10 cm height precision over water, and products that already assemble river
  **nodes** (virtual stations) and **reaches** with width, slope, and WSE. This is the
  single most relevant sensor for this task.
- **Sentinel-3/6, Jason:** nadir altimeters, coarse (~300 m footprint) and built for open
  ocean; marginal over a 100 m river, but usable on wide floods.

**Delivers:** absolute WSE, and from repeat passes, WSE time series.
**Cannot deliver:** spatial coverage between swaths; nothing where the swath misses.
**Best used for:** *calibrating and validating* the interpolated surface from family A, or
anchoring a hydraulic model.

### C. InSAR / SAR change detection → extent, not height

**Idea:** coherence loss between two SAR acquisitions indicates surface change (water).
Amplitude change works when water is specular and unvegetated.

- **Delivers:** better *extent*, specifically under vegetation where amplitude fails.
- **Cannot deliver:** height at all. It is still a horizontal measurement.
- **Relevance here:** this was the untested avenue when amplitude thresholding failed
  (see `DATA_DEFECTS.md` D3). It fixes the mask, not the height.

### D. Hydraulic / statistical models → height where no sensor looks

**Idea:** given discharge at gauges plus channel geometry and roughness, solve the
backwater profile (HEC-RAS, LISFLOOD-FP, or a simple normal-depth solver). Or regress
observed WSE against terrain attributes (HAND, geomorphic predictors).

- **Delivers:** continuous WSE and depth everywhere, including inside the channel.
- **Needs:** bathymetry/cross-sections and roughness — the things satellites cannot see.
- **Best used for:** interpolating *between* altimetry and gauge observations, which is
  exactly the gap in this project (gauges are 19–45 km apart).

---

## Part 2 — What the literature says works

From the two papers already in `flood-depth-research/papers/`:

**Cohen et al. 2019 (FwDET v2.0)** — family A. The method is robust to DEM choice and
needs no calibration, but it is explicitly a *floodplain* depth estimator. Two v2.0
additions matter and both are now implemented in this pipeline: a **cost-raster barrier**
(do not let a boundary elevation propagate across a river) and a **coastal filter** (drop
water bodies that have no valid elevation support).

**Travert et al. 2026** — a 26 × 48 × 19 configuration experiment across SAR preprocessing,
flood mapping and depth estimation. Three findings that bear directly on this task:

1. **Stage 1 (speckle filtering) and Stage 2 (flood mapping) dominate the final error.**
   Depth-estimation method choice is a small effect by comparison. Fix the mask first.
2. **No single configuration wins everywhere** — performance is site- and scene-dependent,
   which is why a hard-coded global threshold is not defensible.
3. **Ensemble/uncertainty reporting is recommended** over a single deterministic map.

**The consistent message across both:** the dominant error in satellite-derived flood depth
is **the flood extent mask**, not the depth algorithm and not the DEM.

This is corroborated by our own numbers this week. Error budget on this reach, measured:

| Source | Contribution |
|---|---|
| Gauge spacing / interpolation | **~1.8 m MAE** (dominant) |
| DEM vertical accuracy | 0.01–0.22 m |
| SAR geolocation | 0 m (verified: darkest river alignment at zero offset) |
| ft→m datum conversion | 0.000 m |

---

## Part 3 — What data ACTUALLY exists over this reach

Verified by querying NASA CMR for the bounding box `-97.25,46.6,-96.65,48.25`.

### ICESat-2 ATL13 — Inland Surface Water

| | |
|---|---|
| Granules over reach, Mar–Jun 2023 | **10** |
| Includes | **2023-04-14**, **2023-05-06** |
| Product | `ATL13_*.h5` — water surface height per water body |
| Access | NSIDC, Earthdata login (free) |

This brackets the 2023-04-26 crest. **Two independent height measurements across the flood
event already exist and are not being used.**

### SWOT River Single-Pass (Reach + Node)

| | |
|---|---|
| Granules over reach, Mar–Jul 2023 | **20** (Reach), plus matching Node products |
| Dates | 2023-03-29 through 2023-04-12 (and further into 2024) |
| Products | `SWOT_L2_HR_RiverSP_{Reach,Node}` — WSE, width, slope per river reach |
| Access | PO.DAAC, Earthdata login |

SWOT's Rech/Node products are **already-assembled virtual stations**: they give water
surface elevation along the river without you having to process the pixel cloud.

### Not available

- **Sentinel-3 SRAL / Sentinel-6**: no inland-water collections indexed for this bbox.
  Ocean-designed, ~300 m footprint — not useful on a ~100 m river.
- **High-water marks**: zero on this reach (verified previously). Not a satellite product
  but the classic validation source, and it does not exist here.

---

## Part 4 — The recommended method for this task

The strongest approach is **not** any single family. It is a three-layer stack, and this
project already has two of the three layers working:

```
Layer 1  EXTENT      flood mask              -> GFM (working) or SAR/InSAR (needs work)
Layer 2  HEIGHT      absolute WSE anchors    -> ICESat-2 ATL13 + SWOT RiverSP  <-- MISSING
Layer 3  SURFACE     interpolate between      -> gauge-anchored profile (working)
                     anchors, then subtract
                     bare-earth DEM            -> FwDET/EDT (working)
```

**Why this ordering matters.** Right now the pipeline derives height *only* from the flood
mask edge (family A). That means the height is a pure interpolation of terrain, with no
independent height observation anywhere except 6 gauges 20–45 km apart. Adding Layer 2
converts the problem from "interpolate the terrain" to "interpolate between **measured**
water surfaces" — which is a fundamentally better-posed problem.

Concretely, the next step for this task is:

1. **Acquire ICESat-2 ATL13** for the 2023-04-14 and 2023-05-06 granules over the reach.
   Extract per-water-body `ht_ortho` (orthometric height) along the river.
2. **Acquire SWOT RiverSP Node/Reach** for the 2023-04 passes. These give WSE at virtual
   stations along the channel.
3. **Compare both against the 6 USGS gauges** at matching times. That is a genuine
   independent validation of both the satellite height retrievals and the gauge datum
   arithmetic — the first time this project would have a height check that is not
   circular.
4. **Feed both into `s04_channel`** as additional anchors, replacing the pure
   latitude interpolation. Expect the 1.76 m MAE to fall substantially, because the gaps
   between gauges get filled by independent measurements.
5. **Only then** decide whether a hydraulic model (family D) is worth it.

### What this does NOT solve

- **Bed depth.** Bathymetry is still required. Altimetry measures the *surface*, which is
  exactly what family B is good at and exactly what it cannot see below.
- **2 of 6 scenes with GFM extent.** That is a mask problem (family C), independent of
  height.
- **Spatial completeness.** ICESat-2 is a line; SWOT revisits every ~21 days in this
  orbit phase. Neither gives a seamless daily map. Interpolation (Layer 3) is unavoidable.

---

## Part 5 — Honest limitations of each family, in one table

| Family | Gives absolute WSE? | Spatial coverage | Needs | Main failure mode |
|---|---|---|---|---|
| A. Imagery + DEM (FwDET) | no — relative only | **full** | mask + bare-earth DEM | inherits mask error; blind in channel |
| B. Altimetry (ICESat-2, SWOT) | **yes** | lines / swaths only | precise orbit + water detection | sparse; misses the swath |
| C. InSAR / SAR change | no | full | repeat passes, coherence | vegetation decorrelation; no height |
| D. Hydraulic model | yes | full | discharge + bathymetry + roughness | needs the data satellites cannot see |

**No family gives dense, absolute, operational water height on its own.** The published
systems that appear to do so are all stacks of A + B + D.

---

## Part 6 — Reproducing these findings

The availability claims above came from NASA CMR, and can be re-checked with:

```python
# ICESat-2 ATL13 over the reach, flood window
GET https://cmr.earthdata.nasa.gov/search/granules.json
    ?collection_concept_id=C3565574351-NSIDC_CPRD
    &bounding_box=-97.25,46.6,-96.65,48.25
    &temporal=2023-03-01T00:00:00Z,2023-06-30T00:00:00Z

# SWOT River Single-Pass Reach
    ?collection_concept_id=C3233944997-POCLOUD   (same bbox/temporal)

# SWOT River Single-Pass Node
    ?collection_concept_id=<Node collection>
```

No authentication is needed to *search*; downloading does require a free Earthdata login.

## References

1. Cohen, S. et al. (2019). The Floodwater Depth Estimation Tool (FwDET v2.0) for improved
   remote sensing analysis of coastal flooding. *NHESS* 19, 2053–2065.
   `papers/Cohen_2019_FwDET_v2_NHESS.pdf`
2. Travert, C. et al. (2026). Evaluating the effects of preprocessing, method selection, and
   hyperparameter tuning on SAR-based flood mapping and water depth estimation.
   *NHESS* 26, 2387–2413. `papers/Travert_2026_SAR_flood_mapping_NHESS.pdf`
3. SWOT Level 2 River Single-Pass Vector Data Product, Version D. PO.DAAC.
   `SWOT_L2_HR_RiverSP_D`
4. ATLAS/ICESat-2 L3A Along Track Inland Surface Water Data, Version 007. NSIDC. `ATL13`
