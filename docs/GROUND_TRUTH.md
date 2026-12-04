# Getting ground truth — what exists, what doesn't, and how to obtain it

**Status:** no ground truth exists in this dataset. This document records what was checked,
what was found, what to request, and how to use it when it arrives.

Last updated: 2026-12.

---

## 1. The problem in one paragraph

Every accuracy figure in this project is **gauge-internal** — leave-one-gauge-out. That
measures internal consistency, not correctness. To claim accuracy you need an observation
that is independent of both the pipeline and the gauge datum chain. Six candidates were
checked. Five do not exist here. One is a useful partial.

---

## 2. What was checked

| Source | Available? | Independent of our pipeline? | Verdict |
|---|---|---|---|
| **USGS STN high-water marks** | ❌ **0 in reach** | yes | 39,826 national marks downloaded; nearest is **1,676 km** away (Pennsylvania) |
| **ICESat-2 ATL13 altimetry** | ❌ no | yes | 6 granules downloaded, every beam inspected: nearest beam to Fargo **214 km**, most 425–432 km |
| **SWOT altimetry** | ❓ unverified | yes | bbox match meaningless (continent-scale rectangles); reach-ID query not yet run |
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

### 4.3 SWOT by river reach ID — the one satellite avenue left

My SWOT check used a bounding box, which is meaningless for that product (granules carry
continent-scale rectangles). The RiverSP product is organised **per river reach ID**, so the
correct query is whether the Red River of the North exists as a SWOT reach. **Not yet run.**

```python
# CMR, query by reach rather than bbox
# collection: SWOT_L2_HR_RiverSP_D  (C3233944997-POCLOUD)
```

If the reach exists, its `Node` product gives virtual stations with WSE along the channel.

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
| What would establish accuracy? | Surveyed HWMs (request) or a calibrated model |
| Can code alone fix this? | **No** |

The pipeline is correct and honest about this. The gap is data, not software.
