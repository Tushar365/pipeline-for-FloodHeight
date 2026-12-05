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
- **Relevance here:** not pursued — it fixes the mask, not the height, and the extent gap is
  already filled by GFM (see `DATA_DEFECTS.md` D3).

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

**CORRECTED 2026-12-02.** An earlier version of this section claimed 10 ICESat-2 granules
and 20 SWOT granules "over the reach". **That was wrong.** Both claims came from trusting
NASA CMR's bounding-box match, and for these products the granule envelope is enormous:

- an **ICESat-2 ATL13 granule is a ~2,800 km along-track strip** (e.g. `lat 27.0–59.5,
  lon −99.4–−94.7`). Its bbox overlaps the reach even when no beam comes near it.
- a **SWOT RiverSP granule carries a continent-scale BoundingRectangle**
  (e.g. `35.5–57.7 N, −100.4–−89.3 E`).

A bbox match therefore says nothing about whether the instrument looked at this river.

### ICESat-2 — VERIFIED: does not sample this reach

Checked by opening the granules and reading every beam's `segment_lat` / `segment_lon`.
Nearest approach to Fargo (46.861 N, −96.783 E), per beam, for the 2023-04-14 granule:

| Beam | Nearest approach to Fargo |
|---|---:|
| gt3r | **214 km** |
| gt3l | 214 km |
| gt2l | 221 km |
| gt2r | 425 km |
| gt1r | 429 km |
| gt1l | 432 km |

**No beam crosses the reach.** Six granules (764 MB) were downloaded and are useless for
this river. ICESat-2's beams simply did not pass over this reach during the 2023 flood
window.

### SWOT — reach exists, but the 2023 swath covers only the Fargo end

SWOT's bbox match is uninformative (continent-scale rectangles), and so is searching the
GranuleUR: it contains cycle/pass/continent, not a river reach ID. The correct query was
run in 2026-12 against the public SWORD v17c reach/node products that back the RiverSP
granules.

**Result:** the Red River of the North is a named mainstem SWOT/SWORD river, 23 contiguous
reaches from Fargo to Oslo (`71226800041` … `71226500181`), 1,475 nodes, 1,089 of them with
non-null `wse_obs_p50`. But the **2023 swath polygons cover only 46.60–47.04 N** — the
Fargo end, roughly the first 20 km of the 151 km reach; Oslo is never inside a 2023 swath.
The public node column is a multi-overpass median, not a dated series, so it cannot be
matched to the 2023-04-26 scene.

SWOT therefore cannot serve as the independent height layer for this event. Full detail:
`GROUND_TRUTH.md` §4.3.

### The honest position

**No independent satellite height observation is confirmed to exist over this reach for the
2023 flood.** The 6 USGS gauges remain the best available check, and they are level 2 in the
evidence hierarchy (Part 4b), not level 1.

This is a genuine limitation of the data landscape, not of the pipeline. It means:

- the water-surface product **cannot be validated against an independent height sensor**
  with the data currently available;
- any accuracy figure quoted is **gauge-internal** (leave-one-gauge-out), not truth-referenced;
- the honest uncertainty statement is "consistent with the gauge network to about 0.75 m MAE",
  not "accurate to 0.75 m" — and that figure comes from a gauge spline, not from the written
  FwDET raster, which scores about 5 m.

### What would change this

1. **Check the full ICESat-2 archive** (not just 2023) for any beam crossing the reach — useful
   for datum consistency, not for this event's crest.
2. ~~Query SWOT by river reach ID.~~ **Done — see above.** The reach exists, but the 2023
   swath is Fargo-end only and the aggregate WSE is undated. Avenue closed for this event.
3. **Surveyed high-water marks** — verified zero exist on this reach.
4. **A calibrated hydrodynamic model** — independent estimate, different error structure.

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

1. ~~**Acquire ICESat-2 ATL13** for the 2023-04-14 and 2023-05-06 granules.~~
   **ATTEMPTED AND FAILED** - six granules were downloaded (764 MB) and every beam
   inspected; the nearest beam to Fargo is **214 km** away. No beam crosses this reach.
   See Part 3. The granules were deleted.
2. ~~**Acquire SWOT RiverSP Node/Reach** for the 2023-04 passes.~~ **CHECKED AND RULED OUT**
   — the reach exists, but the 2023 swaths cover only 46.60–47.04 N (the Fargo end, ~20 of
   151 km) and the public node WSE is an undated all-overpass median. See Part 3.
3. **Compare both against the 6 USGS gauges** at matching times. That is a genuine
   independent validation of both the satellite height retrievals and the gauge datum
   arithmetic — the first time this project would have a height check that is not
   circular.
4. **Feed both into `s04_channel`** as additional anchors, replacing the pure
   latitude interpolation. (Not achievable here: no altimetry covers this reach.)

5. **Only then** decide whether a hydraulic model (family D) is worth it.

### What this does NOT solve

- **Bed depth.** Bathymetry is still required. Altimetry measures the *surface*, which is
  exactly what family B is good at and exactly what it cannot see below.
- **2 of 6 scenes with GFM extent.** That is a mask problem (family C), independent of
  height.
- **Spatial completeness.** ICESat-2 is a line; SWOT revisits every ~21 days in this
  orbit phase. Neither gives a seamless daily map. Interpolation (Layer 3) is unavoidable.

---

## Part 4b — What "ground truth" means here, and why nothing quite qualifies

This is the part most easily glossed over. Every validation number in this project is a
comparison between two *estimates*, not between an estimate and truth.

### The gauges are not truth

USGS parameter **63160** is "stream water level elevation above NAVD 1988" — it is a
**point measurement inside the channel**, at a specific instrument. Three things follow:

1. **It is a point, not an area.** FwDET produces a *floodplain* surface. Comparing them
   compares two different physical quantities.
2. **It is in the channel.** Measured distances from each gauge to the NHD mainstem on our
   grid:

   | Gauge | Distance to river centreline |
   |---|---:|
   | Fargo | 0 m |
   | Halstad | 0 m |
   | Grand Forks | 0 m |
   | Oslo | 60 m |
   | Georgetown | 72 m |
   | Thompson | **447 m** |

   At Thompson the gauge is 447 m from the channel as mapped by NHD — so even the *location*
   of "the river" disagrees between two national datasets by ~400 m.
3. **Its datum is a local artefact, not a physical reference.** 63160 is derived as
   `00065 (local gage datum) + datum_offset`. The audit shows those offsets are exact
   constants (stdev ~1e-14 ft at some sites), i.e. **the datum is a bookkeeping offset, not
   an independently surveyed elevation.** A 1 ft error in the datum shifts every "truth"
   value by 0.305 m, silently.

### The measured disagreement

FwDET (satellite-derived) vs gauges, 2023-04-26, at the 3 gauges that fall inside the flood
mask:

| Gauge | gauge WSE | FwDET WSE | difference |
|---|---:|---:|---:|
| Grand Forks | 250.13 | 244.45 | **−5.68 m** |
| Drayton | 242.41 | 255.78 | **+13.36 m** |
| Pembina | 239.20 | 253.94 | **+14.73 m** |

Bias +7.5 m, MAE 11.3 m, n = 3. This is **not** a usable validation — and the reason is
instructive: at Drayton and Pembina the FwDET surface is the *floodplain* water surface at
~254–256 m while the gauge reads the *channel* stage at ~239–242 m. A 14 m difference on a
flat river is not an error, it is two different surfaces being subtracted.

**This is exactly why the gauge-anchored channel stage (`s04`) was necessary**, and why its
own validation is leave-one-gauge-out (MAE 0.77 m, diagnostic only) rather than
satellite-vs-gauge.

### The hierarchy of what counts as evidence

| Level | Source | Independent of our pipeline? | Status here |
|---|---|---|---|
| **1. Surveyed field measurement** | RTK-GNSS water edge, ADCP discharge, surveyed HWM | yes | **none available** (zero HWMs exist) |
| **2. In-situ instrument, datum-surveyed** | USGS gauge with independently levelled datum | mostly | available, but datum is a bookkeeping offset |
| **3. Independent satellite height** | ICESat-2 ATL13, SWOT RiverSP | yes — different sensor, different physics | **not usable here** — ICESat-2 misses by 214 km; the 2023 SWOT swath is Fargo-end only and undated (see Part 3) |
| **4. Hydrodynamic model** | HEC-RAS / LISFLOOD-FP output | no — model, not observation | not available |
| **5. Another version of our own product** | FwDET vs FwDET | no | useless as validation |

The honest position: this project currently sits at **level 2 at best**, and only for the
6 points where gauges exist. Everything in between is interpolation.

### Integrating ICESat-2 would move it to level 3

This is the concrete value of the altimetry data identified in Part 3. Two ATL13 granules
bracket the crest:

- **2023-04-14T00:01:13** — four days after the rise, before crest
- **2023-05-06T12:36:51** — ten days after crest, on the recession

These measure water surface height by photon timing — a **different sensor with different
physics** from both the SAR mask and the gauge stage. Agreement between ICESat-2 and the
gauge-anchored surface would be genuine cross-validation. Disagreement would be
informative, not something to explain away.

### What would actually be "truth"

In descending order of value, and none of it is currently in hand:

1. **Surveyed high-water marks** (RTK-GNSS mud lines, debris lines) on the floodplain —
   the classic validation dataset. **Zero exist on this reach.**
2. **A hydrodynamic model calibrated to this event** — not truth, but an independent
   estimate with different error structure.
3. **ICESat-2 / SWOT** — independent measurement, sparse.
4. **Crowdsourced / news-report flood depths** — low precision, but genuinely independent.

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

