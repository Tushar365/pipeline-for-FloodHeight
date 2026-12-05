# Getting ground truth — what exists, what doesn't, and how to obtain it

**Status:** no ground truth exists in this dataset. This document records what was checked,
what was found, what to request, and how to use it when it arrives.

Last updated: 2026-12 (SWOT reach-ID check run).

---

## 1. The problem in one paragraph

Every accuracy figure in this project is **gauge-internal** — leave-one-gauge-out. That
measures internal consistency, not correctness. To claim accuracy you need an observation
that is independent of both the pipeline and the gauge datum chain. Seven candidates were
checked. None is independent truth for this reach: four do not exist here at all, one
(AHPS crests) is the same gauge measurement, one (NWIS peak crests) is a useful partial
that validates arithmetic only, and one (SWOT) exists as a reach but samples only the Fargo
end and its public WSE column is undated.

---

## 2. What was checked

| Source | Available? | Independent of our pipeline? | Verdict |
|---|---|---|---|
| **USGS STN high-water marks** | ❌ **0 in reach** | yes | 39,826 national marks downloaded; nearest is **1,676 km** away (Pennsylvania) |
| **ICESat-2 ATL13 altimetry** | ❌ no | yes | 6 granules downloaded, every beam inspected: nearest beam to Fargo **214 km**, most 425–432 km |
| **SWOT RiverSP altimetry** | ⚠️ **partial** | yes | the reach exists in the prior river database (SWORD IDs `71226800041` … `71226500181`) and its nodes carry observed WSE, but the 2023 swaths cover only 46.60–47.04 N — roughly the first 20 km of the 151 km reach (§4.3) |
| **NWS AHPS crests** | ✅ 5 crests | **no** | derived from USGS 63160; Δ = 0.000 ft at all 5 — the same measurement |
| **Hydrodynamic model** | ❌ none in dataset | yes | would need to be requested from USACE |
| **NWIS annual peak-flow crest** | ✅ **6 gauges** | **partially** | see §3 — validates arithmetic, not physics |
| **Bathymetry / cross-sections** | ❌ none | yes | the only route to channel bed depth |

---

## 3. What was found: NWIS annual peak-flow crests

`nwis.waterdata.usgs.gov/nwis/peak` publishes, per gauge and year, the annual peak in
**gage height (feet above the local datum)**, derived from the field-measured crest.

Reproduce with:

```powershell
.\.venv\Scripts\python.exe scripts\fetch_peak_crests.py
```

Verified output for 2023:

| Gauge | Crest date | Stage (ft) | Datum (m) | Crest WSE (m) | Our 26 Apr WSE | Δ |
|---|---|---:|---:|---:|---:|---:|
| Fargo | 2023-04-22 | 29.75 | 262.95 | 272.02 | 271.24 | −0.78 |
| Georgetown | 2023-04-23 | 45.39 | 253.67 | 267.50 | 267.20 | −0.31 |
| Halstad | 2023-04-23 | 34.41 | 252.15 | 262.64 | 262.30 | −0.34 |
| Thompson | 2023-04-24 | 53.38 | 237.68 | 253.95 | 253.80 | −0.15 |
| Grand Forks | 2023-04-24 | 40.80 | 237.74 | 250.18 | 250.13 | −0.05 |
| Oslo | 2023-04-24 | 36.27 | 235.83 | 246.89 | 246.86 | −0.03 |

### What this proves

Every difference is **negative**, and the magnitude shrinks smoothly from Fargo (−0.78 m)
to Oslo (−0.03 m). The crest occurred 1–4 days *after* the satellite pass, so the water was
still rising — negative differences in that pattern are exactly what timing predicts.

So this **corroborates the datum arithmetic**: stage × 0.3048 + local datum → NAVD88 is
consistent across two independently published USGS products, and the scene-time values are
below the crest by a plausible amount.

### What this does NOT prove

**It is not ground truth.** Same agency, same local datum chain, same underlying stage
record. A datum error would cancel rather than be exposed. Do not describe it as validation
of the water-surface retrieval — it validates a unit conversion.

This is the same trap as `DATA_DEFECTS.md` D1, where a derived quantity was treated as an
independent one. Naming it correctly matters more than the number.

---

## 4. How to get real ground truth

### 4.1 Surveyed high-water marks — the gold standard

Someone surveys mud lines, debris lines or seed lines left on the floodplain after the peak,
using RTK-GNSS. Typical accuracy 2–5 cm. **This is the only thing that would let you claim
accuracy rather than consistency.**

**Who to ask:**

- **ND State Water Commission** (Bismarck) — they publish the biennial report already in
  `hwm/`, so the relationship exists
- **USACE St. Paul District** — maintains Red River survey and HEC-RAS data

**Ask for exactly this:**

> "2023 Red River of the North high-water marks, Fargo to Oslo reach (river mile ~50–145),
> surveyed elevations in NAVD88. Point locations with elevation and date."

Also worth asking in the same message:

> "Channel cross-sections or bathymetry for the same reach, and any 2023-calibrated
> HEC-RAS model output."

### 4.2 Why HWMs are the right fit here

HWMs sit **on the floodplain** — exactly where FwDET operates, and exactly where our current
validation fails. Today 5 of 6 gauges are in the channel and fall *outside* the flood mask,
so FwDET can only be scored at one point.

HWMs would be 2-D points on the flooded surface, so they could be used directly:

```python
# today: gauges along the channel (1-D)
prior = build_channel_prior(river, grid, gauge_points, cfg={"interp": "spline"})

# with HWMs: hold out points across the floodplain (2-D) and score
# the FwDET surface the way scripts/validate_spatial_holdout.py already does
```

### 4.3 SWOT by river reach ID — **RUN** (2026-12); reach exists, 2023 swath is partial

**The bbox query was the wrong method, and so was looking for a reach ID in the GranuleUR.**
This section records what the correct query found.

#### What the filenames actually contain

CMR collection `SWOT_L2_HR_RiverSP_D` (`C3233944997-POCLOUD`) has reach and node
sub-collections (`C3233942283-POCLOUD`, `C3233942282-POCLOUD`). A granule is named

```
SWOT_L2_HR_RiverSP_Reach_<cycle>_<pass>_<continent>_<start>_<end>_<pge>_01[_swot]
```

So the identifier in the UR is **cycle/pass/continent, not a river reach ID**. Across the
5,296 Reach granules in the 2023-03-01 → 2023-07-31 window, **zero GranuleURs contain an
11-digit reach ID**, and the only additional CMR attribute is `TILE`. The bounding
rectangle is the satellite swath's envelope, not the river's.

Therefore a name search in the granule catalogue is impossible. The reach identity lives
**inside** the granules (the RiverSP shapefile's `reach_id` attribute, populated from the
Prior River Database, PRD/SWORD). We resolved it without downloading granules, via the
public SWORD v17c reach and node services that back the SWORD Explorer:

- reach geometry + per-reach attributes:
  `https://pub-ceb2c39205d5401cac3cf448cff9518d.r2.dev/tiles/na_reaches_002.pmtiles`
  (PMTiles vector tiles; attributes `reach_id`, `river_name`, `wse`, `wse_obs_p50`,
  `width`, `swot_obs`, …)
- per-reach node profiles:
  `https://pub-ceb2c39205d5401cac3cf448cff9518d.r2.dev/nodes/hb<first two digits>/<reach_id>.json`

#### The reach does exist, as a named SWOT reach

The Red River of the North is a **mainstem** SWOT/SWORD river. Between Fargo
(46.86 N, −96.78 W) and Oslo (48.19 N, −97.14 W) it is 23 contiguous mainstem reaches:

| Segment | Reach IDs (downstream → upstream) |
|---|---|
| Fargo to Oslo | `71226800041`, `71226800031`, `71226800021`, `71226800011`, `71226700141`, `71226700131`, `71226700121`, `71226700111`, `71226700101`, `71226700091`, `71226700081`, `71226700071`, `71226700061`, `71226700051`, `71226700041`, `71226700031`, `71226700021`, `71226700011`, `71226500221`, `71226500211`, `71226500201`, `71226500191`, `71226500181` |

(The `712265…`/`712267…`/`712268…` prefix is the SWORD basin/continent code; the remaining
digits are the reach sequence. The Wahpeton–Fargo and Oslo–Falcon stretches continue with
other SWORD IDs.)

- **Node/station count:** 1,475 nodes over those 23 reaches; **1,089 nodes (74 %) carry a
  non-null `wse_obs_p50`** (the SWOT-observed median WSE aggregated over all qualifying
  overpasses).
- **Are WSE values present for Mar–Jul 2023?** **Granules exist; per-granule values were not
  opened.** CMR lists pass-011 Reach/Node granules for the reach on ~100 dates in the window
  (e.g. 2023-03-29, 2023-04-26, 2023-07-09). Each would carry per-pass `wse` / `wse_sm` at
  the Fargo end. The public aggregate product confirms non-null `wse_obs_p50` on 1,089 of
  1,475 nodes, but that column is a **multi-overpass median**, not a per-date series, and the
  node profiles carry no pass timestamps. So the public aggregate cannot be matched to the
  2023-04-26 scene, and per-granule values were not read (search-only task, no download).
- **Does the 2023 satellite swath actually cover the whole reach?** **No.** We checked the
  actual swath polygons (public ISO metadata, `gml:posList`) for one granule from each of
  the **47 distinct NA pass numbers** present in the window. Only **pass 011** crosses the
  Fargo–Oslo reach, and only from **46.60 N to 47.04 N** — i.e. the Fargo end. Fargo itself
  (46.86 N) is inside; the swath ends about **20 km north of Fargo**, so it samples roughly
  the first **20 km** (13 %) of the 151 km reach. Every pass-011 granule sampled from
  2023-03-29 through 2023-07-09 gives the same partial footprint. Oslo (48.19 N) is never
  inside a 2023 swath. (One other pass, 244 on 30 Jul 2023, clips the river only north of
  Oslo at 48.41–48.43 N, outside this reach.) Example granules:
  `SWOT_L2_HR_RiverSP_Reach_502_011_NA_20230426T024437_20230426T025310_PGD0_01_swot`
  (the 2023-04-26 overpass) and `..._475_011_NA_20230330T070244_...`.
- **Is there an observation hole inside the part SWOT does cover?** Yes. The aggregate node
  data have **zero** non-null `wse_obs_p50` on the three reaches around Georgetown–Halstad
  (`71226700101`, `71226700111`, `71226700121`, 47.14–47.39 N) and only 7/83 and 57/93 on
  the two around Thompson. The aggregate is built from all SWOT overpasses, not just 2023,
  so this is a gap in the database, not only in the 2023 swath.

#### Verdict — avenue closed for this event

The prior river database that defines SWOT reaches (SWORD) **does** contain the Red River
of the North as a named mainstem reach, so the earlier "is there a named reach?" question
is answered **yes**. (Whether a specific protected 2023 granule contains rows for it cannot
be confirmed without opening it; the swath-polygon check above shows it can only be at the
Fargo end.) But for the **2023 flood window** its swaths cover only the Fargo end
(~20 of 151 km), and the public node product gives only an all-overpass median without
dates. It therefore **cannot provide an independent height series across the 2023 reach**,
and it does not replace the gauges.

It is still useful as a **consistency check at the Fargo end** if a per-pass granule is ever
downloaded and read (the granule shapefiles do carry per-pass `wse` and `wse_sm`; that needs
Earthdata login and was outside this search-only task). One caution: on the aggregate node
product the medians near Fargo are ~261.7 m at 47.01 N and ~266.7 m at 46.88 N, about 2–5 m
below our gauge-anchored 271.2 m at Fargo. That is the expected all-overpass (mostly
non-flood) median, not a like-for-like comparison, and shows why the aggregate column must
not be read as a 2023 crest.

The last untested satellite avenue is now closed **for this event**. The remaining routes to
independent truth are surveyed high-water marks or a calibrated hydrodynamic model (§4.1).

> **Method note — why the bbox false positive happened.** A RiverSP granule's bounding
> rectangle is the envelope of the whole KaRIn swath, which can span a continent. A point
> bbox test therefore returns hundreds of granules that never image the river. The
> swath-polygon test above does not have this problem because the `gml:posList` in the
> public ISO metadata is the actual instrument footprint; we intersected it with the NHD
> mainstem, not with a bounding box.

---

## 5. What to do when data arrives

1. Put the file under `data/hwm/surveyed/` and record it in `gauge_datum_audit`-style JSON
   with source, date and method.
2. Score the FwDET surface against it using the same spatial-holdout logic in
   `scripts/validate_spatial_holdout.py` — hold out a block, rebuild, predict.
3. Report **bias, MAE, RMSE and worst case** per block, and state n.
4. Update `VALIDATION_RESULTS.md` §1 and the README claim table.
5. Only then change the wording from *"consistent with the gauge network"* to
   *"accurate to X m"*.

---

## 6. Summary

| Question | Answer today |
|---|---|
| Is there ground truth in this dataset? | **No** |
| Is there a second-source arithmetic check? | **Yes** — NWIS peak crests, §3 |
| Is there independent satellite height? | **No** — ICESat-2 misses; SWOT 2023 swath is Fargo-end only and its aggregate WSE is undated |
| What would establish accuracy? | Surveyed HWMs (request) or a calibrated model |
| Can code alone fix this? | **No** |

The pipeline is correct and honest about this. The gap is data, not software.
