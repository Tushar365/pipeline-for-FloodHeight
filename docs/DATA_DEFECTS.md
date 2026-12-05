# Data defects found by the pipeline

These were found by running the pipeline and checking its output against independent
evidence. They are recorded here because they change what the pipeline can be trusted to
report. Each one has a guard in `check_inputs.py --grid`.

---

## D1 — RETRACTED (my error): the DEM was never the problem

**Original claim.** "The 10 m DEM is not bare earth — it sits above the gauge datum at
channel gauges, so depth is uninterpretable."

**Why it was wrong.** I tested "DEM must be below the gauge datum". That premise is false: a
**gauge datum is an arbitrary offset for the stage reading, not the bed elevation.** At Fargo
the datum is 263.0 m and the observed flood water surface is 271.24 m, so the datum is a
local reference (roughly the low-flow channel), not the river bed. A bare-earth DEM sitting
above it is expected, not evidence of a surface model.

**What I actually verified.** Fetched all 15 missing 3DEP 1 m bare-earth tiles (2.7 GB),
giving 27/27 and 4.4 GB total. The two independent products compared over 4.1 M shared
pixels:

| statistic | value |
|---|---|
| mean difference (1 m − 10 m) | **−0.001 m** |
| median absolute difference | **0.014 m** |
| stdev | 0.133 m |
| p95 absolute difference | 0.223 m |

They are the same surface, and both are bare-earth. **The DEM was fine all along.**

**Also retracted:** the "falls only 18.9 m downstream, should be ~45 m" claim. That compared
a DEM transect against northings that are not water-surface elevations. Along the actual NHD
river centreline the DEM falls **17.3 m** and does so monotonically — which is consistent
with the gauge observations (Oslo 246.9 vs Fargo 271.2 on the flood date; the difference
includes flood-wave slope, not just bed slope).

**The real channel limitation (still true, different reason).** Near-infrared lidar does not
penetrate water, so a "bare-earth" product records the **low-flow water surface** wherever
the river is wet on the acquisition date. Inside the channel:

```
depth = flood WSE − DEM  =  flood RISE above baseflow, not depth above the bed
```

At Fargo that is 271.24 − 267.72 = **3.52 m of flood rise**, not 3.52 m of water depth. No
bathymetry exists anywhere in this dataset (no cross-sections, no rating-curve bed geometry),
so bed depth is not recoverable from these inputs. This is a property of the data, not a
defect in a product.

**Guards now in place** (`check_inputs.py --grid`):

| guard | meaning | result |
|---|---|---|
| `dem_products_agree` | two independent DEMs must agree | PASS, median 0.014 m |
| `dem_channel_semantics` | records that in-channel values are the low-flow surface | PASS, documented |

**Why 1 m is still not the primary DEM.** The 1 m tiles cover only the 2 km corridor buffer —
**21.1% of the corridor** — versus **91.8%** for the 10 m envelope. They also cannot improve a
20 m output grid. They are now on disk and used as the cross-check, which is their real value.

---

## D2 — the 10 m DEM stops 6.8 km short of Hickson (real, minor)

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

## D5 — RESOLVED: `permanent_water/` had the wrong latitude

`occurrence_100W_40Nv1_4_2021.tif` and `seasonality_..._40N...` were EPSG:4326 with bounds
−100..−90, **30..40 °N**. The reach is 46.6–48.25 °N, so overlap with the AOI was **0.0 %**.

**Resolution.** The correct `50N` tiles were fetched (72.2 + 30.6 MB) and verified at **100 %**
AOI overlap, 0–100 occurrence and 0–12 seasonality. The registry specs are pinned to
`*_50N*`, both are now `required` and **PASS**, and `[permanent_water].enabled = true`.
Measured effect on the 2023-04-26 scene: 3.0 % of flood pixels removed as permanent water,
a further 1.2 % as non-floodable land cover.

The 40 °N tiles were deleted in the Phase 2 cleanup. See `REPRODUCIBILITY.md` §3.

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
| DEM is bare earth | ✅ verified against an independent product (median 0.014 m) |
| Depth above the **bed** in-channel | ❌ needs bathymetry, which does not exist here |
| Depth = flood rise above low-flow surface | ✅ that is what the pipeline actually computes |
| Flood mask matches observed extent | ✅ with GFM as the source; ⚠️ only 2 of 6 dates |
| Own SAR flood retrieval | ❌ not possible by thresholding (D3) |
| Channel prior, held out (diagnostic; **not written to any raster**) | ME −0.29 m, MAE **0.77 m**, n=5 |
| Channel depth | ❌ never claimed |

