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

## D3 — RESOLVED (diagnosis): the SAR mask cannot separate flood from dry, and GFM is now the mask source

**Original symptom.** Water fraction 4–35 % of a 3,700 km² corridor. Precision against GFM
was **0.06**, *below* the 0.094 chance level.

**Diagnosis.** Four tests, in order:

1. **Is the SAR misregistered?** No. Rasterised the NHD mainstem onto the canonical grid and
   compared backscatter on vs off the centreline:

   | | on-river median | off-river median | delta |
   |---|---:|---:|---:|
   | VV dB | −17.4 | −9.1 | **−8.3 dB** |
   | VH dB | −20.7 | −17.3 | −3.4 dB |

   VV is 8.3 dB darker on the river, which is exactly the specular response open water
   should give. **The SAR mosaic is correctly registered and contains a real water signal.**

2. **Is GFM misregistered?** No. GFM's flood class is 59 % cultivated cropland, 14 %
   pasture, only 3.6 % open water — the signature of flooded farmland, not a misplaced
   river layer. Its mean elevation (258.8 m) is 4.8 m below the dry land (263.6 m).

3. **Does the flood signature survive in backscatter?** No. Comparing flood and dry pixels
   *where GFM is valid*:

   | | VV p25 | VV p50 | VV p75 | VH p25 | VH p50 | VH p75 |
   |---|---:|---:|---:|---:|---:|---:|
   | GFM flood | −11.1 | −8.9 | −6.8 | −18.8 | −16.4 | −14.5 |
   | GFM dry | −11.2 | −9.1 | −7.1 | −19.3 | −17.4 | −15.3 |

   Identical. A 0.2 dB VV difference is far below the ~1 dB within-class spread.

4. **Does any rule work?** No. Swept VV (−22…−14 dB), VH (−24…−18 dB) and VV−VH ratio
   (0…5 dB): best precision 0.076, IoU 0.074 — every one below chance. k-means on 2-D
   VV/VH at k = 3, 4, 5 produced clusters that are all 6–10 % flood (the base rate) and
   differ by land cover (cluster VV centres −4.9 to −15.7 dB), not by water.

**Why.** The river channel responds darkly (test 1), but the *floodplain inundation* this
scene contains does not. Over flooded crops and pasture the radar return is dominated by
vegetation/roughness, not by specular water, so a single global threshold cannot separate
it. This is a known limitation of threshold-based SAR flood mapping, not a data or code
fault.

**Resolution.** `[mask].method = "gfm"`. The extent now comes from the Copernicus EMS GFM
operational product, is labelled as such in the manifest, and is **never** presented as our
own retrieval. Consequence: the pipeline can only run on the **2 dates GFM covers in-reach**
(2023-04-26, 2023-05-08); the other three are skipped with an explicit status rather than
silently producing nothing.

**Result with GFM:** 349 km² and 160 km² in-reach, 4 and 1 contiguous components
(vs 25,098 speckle blobs before), and the near-crest → falling-limb drop reproduces the
reported 662.8 → 225.7 km² recession direction.

**Still open.** Producing our *own* extent on this reach needs a method beyond a global
threshold: per-tile adaptive thresholding, a polarimetric decomposition, or a trained
classifier. Do not tune a threshold against GFM and call it calibrated — the sweep above
shows the optimum is simply "flood everything".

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
| Flood mask matches observed extent | ✅ with GFM as the source; ⚠️ only 2 of 6 dates |
| Own SAR flood retrieval | ❌ not possible by thresholding (D3) |
| Channel water surface, leave-one-gauge-out | ✅ ME −0.05 m, MAE 1.76 m (near-crest) |
| Channel depth | ❌ never claimed |
