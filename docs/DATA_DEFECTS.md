# Data defects found by the pipeline

These were found by running the pipeline and checking its output against independent
evidence. They are recorded here because they change what the pipeline can be trusted to
report. Each one has a guard in `check_inputs.py --grid`.

---

## D1 — BLOCKING: the 10 m DEM is not bare earth

**Symptom.** Depth maps were plausible but every gauge residual was 4–13 m.

**Evidence.** Compare the DEM to the gauge datum (the zero of the stage reading, which sits
below the bed):

| Gauge | datum (m NAVD88) | DEM at gauge | DEM − datum |
|---|---:|---:|---:|
| Fargo 05054000 | 263.0 | 268.0 | **+5.1 m** |
| Georgetown 05062130 | 253.7 | 264.2 | **+10.5 m** |
| Halstad 05064500 | 252.6 | 254.5 | **+1.9 m** |

A bare-earth DEM must be *below* the gauge datum at a channel gauge. This one is above it
by up to 10.5 m, i.e. it is closer to a **surface model** (or a water surface) than to a
bare-earth product.

**Corroboration.** Along the valley the DEM falls only **18.9 m** from 46.80 °N to 48.15 °N.
The Red River falls ~45 m (Fargo 271 m → Oslo 247 m). It also *rises* at 3 of 32 transect
samples. A product that cannot reproduce a 45 m downstream fall is not resolving the
channel.

**Cause.** `dem/dem10m/dem10m_redriver_fargo_oslo.tif` was built from the 3DEP *seamless*
`exportImage` endpoint (`dem10m_build.json` → `3DEPElevation/ImageServer/exportImage`),
which serves a surface, and `datum_in_file_metadata: false` in that build record confirms
the vertical datum was asserted rather than verified.

**Guard.** `dem_is_bare_earth` in `check_inputs.py --grid` — FAILS today, as it should.

**Fix.** Use the 3DEP 1 m bare-earth tiles (`dem/tiles/`, EPSG:26914, `-999999` nodata).
They are the correct product; 12 of 27 are on disk. They do not yet cover Fargo (need
`x66y520`, `x66y522`, `x65y524`–`x65y527`, `x64y525`–`x64y529`, `x63y531`, `x63y532`),
which is why the 10 m fallback was used. **Until bare-earth tiles cover the reach, depth
values from this pipeline are not interpretable as absolute depth.**

---

## D2 — the 10 m DEM stops 6.8 km short of Hickson

`dem10m_redriver_fargo_oslo.tif` spans lat 46.60–48.25. Hickson (46.6595) is inside;
Wahpeton (46.2661) is not. The file name says Fargo→Oslo, and the SAR corridor starts at
Hickson, so this is consistent — but any validation relying on Wahpeton as a "near-reach"
gauge is invalid. In-reach set is Fargo…Oslo (6 gauges), not Wahpeton.

**Guard.** `gauge_rdb` / `sar_*` gauge-pixel checks already skip out-of-grid gauges.

---

## D3 — the SAR flood mask cannot be separated by a backscatter threshold

**Symptom.** Water fraction 4–35 % of a 3,700 km² corridor (GFM says 662.8 km² for the
whole reach). Precision against GFM was **0.06**, *below* the 0.094 chance level.

**Evidence.** VH dB distribution inside vs outside the GFM flood, near-crest scene:

| Percentile | inside GFM flood | outside | gap |
|---|---:|---:|---:|
| p05 | −21.5 | −21.5 | −0.1 |
| p25 | −18.8 | −19.3 | −0.5 |
| p50 | −16.4 | −17.4 | −0.9 |
| p75 | −14.5 | −15.3 | −0.8 |
| p95 | −12.2 | −12.8 | −0.5 |
| mean | −16.62 | −17.27 | **−0.65** |

A 0.65 dB mean separation with ~1 dB distribution width means **no threshold can work**.
Tested −24 to −14 dB in 0.5 dB steps: precision never exceeds 0.072, and the optimum simply
maximises recall by flooding the whole scene.

**Interpretation.** Either (a) the GFM extent and the RTC mosaic are not co-registered in
the way this comparison assumes, or (b) this RTC product does not carry usable
open-water contrast at 20 m on this floodplain. The SAR mosaic *is* self-consistent
(identical transforms across all 5 dates, verified), so this is not a pipeline bug.

**Guard.** `s01_mask` reports `vv_agreement`; below ~0.7 the mask should not be trusted.
Observed 0.20–0.75. Success criterion 2.9 (IoU vs GFM ≥ 0.60) is nowhere near met.

**Fix.** Needs a real flood-mapping method, not a global threshold: adaptive/threshold
per-tile, VV−VH ratio, or a trained classifier. Also needs the GFM/RTC registration
question resolved first — tuning a threshold against a mis-registered reference is how you
get a 0.06-precision mask that looks tuned.

---

## D4 — `rtc_utm15/` is misnamed and on an incompatible grid

10 files named `*_seg1_utm15.tif` are **EPSG:4326**, 535x575, ~0.00027° (~20 m x 12 m,
anisotropic), with bounds lon −96.862..−96.718. `rtc20m/seg2` is EPSG:32614 with bounds
657046..678306 E. They are not the same grid and cannot be mosaicked without resampling.

**Guard.** `sar_*` specs require EPSG:32614 and would reject them. They are not imported.

---

## D5 — `permanent_water/` tiles are the wrong latitude

`occurrence_100W_40Nv1_4_2021.tif` and `seasonality_..._40N...` are EPSG:4326 with bounds
−100..−90, **30..40 °N**. The reach is 46.6–48.25 °N. Overlap with the AOI is **0.0 %**.

**Guard.** `permanent_water_*` FAILS the AOI-coverage check and is downgraded to WARN
because the spec is `optional`. `[permanent_water].enabled = false`.

**Fix.** Download the 50 °N tile (JRC GSW product naming: `..._100W_50Nv1_4_2021.tif`).

---

## D6 — `rise` scene has no data at Grand Forks or Oslo

Verified by pixel sampling: 4 of 6 in-reach gauges have valid VH. Grand Forks and Oslo
return `FILL` (−32768). The `valid_aoi_north = 47.85` in the config encodes this.

**Guard.** `sar_rise` checks 4/6 gauges and requires only 67 %.

---

## D7 — no high-water marks exist on this reach

`hwm/stn_hwm_reach_subset.json` is `[]`. 39,826 STN marks filtered to the corridor → 0
marks; 334 flood events enumerated → none on this river. AHPS crests reproduce USGS 63160
to 0.000 ft, i.e. they are the same measurement and add no independent points.

**Consequence.** Validation ceiling is **6 in-reach gauges**, and per scene 4–6 because of
D2/D6. Any claim of n ≈ 20 validation points is wrong.

---

## Summary of what the pipeline may claim today

| Claim | Status |
|---|---|
| Inputs are present, contract-checked, checksummed | ✅ yes |
| Canonical grid is consistent across all 5 SAR dates | ✅ verified |
| Gauge parsing and ft→m conversion | ✅ verified exactly against an independent summary (10/10) |
| Run is deterministic | ✅ verified (identical SHA-256) |
| Depth maps are *mechanically* correct | ✅ grid, non-negative, no fill leakage |
| Depth values are *physically* interpretable | ❌ **no** — D1 (DEM not bare earth) |
| Flood mask matches observed extent | ❌ **no** — D3 (IoU 0.05 vs GFM) |
| Channel depth | ❌ never claimed |
