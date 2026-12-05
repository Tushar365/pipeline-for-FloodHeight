# Gap audit

Systematic sweep for what is missing: data, code, docs. Updated after the fixes below.

## Resolved in this pass

| # | Gap | Was | Now |
|---|---|---|---|
| G1 | JRC permanent-water tiles were the wrong latitude | 40 °N tiles, 0 % AOI overlap | **50 °N tiles fetched** (72.2 + 30.6 MB), 100 % overlap |
| G2 | `s02` (permanent-water removal) did not exist | documented in METHOD, absent from code | implemented + wired + 8 tests |
| G3 | Cost-raster barrier was never implemented | documented, `barrier` param always `None` | `build_cost_barrier()` implemented and wired |
| G4 | Coastal filter was never implemented | documented, no code | `coastal_filter()` implemented and wired |
| G5 | `along_channel_km()` was dead code returning a placeholder | `90.0 - (rows+0.5)*0.0` | replaced with a working latitude coordinate + a note explaining why the geodesic version failed |
| G6 | Config keys silently ignored | 14 unreferenced keys | most now consumed; remainder listed below |
| G7 | No pytest in a writable environment | tests unrun | `.venv` (Python 3.12) created in-repo; **39 tests pass** |

### A correction inside G2

The first `s02` implementation removed NLCD developed (21–24) and barren (31) classes as
"never floodable". Measured against a real GFM flood it removed **~97,000 developed pixels**
and shattered 9 contiguous components into **467**. Towns flood. `NLCD_NEVER_FLOOD` is now
empty, only open water (class 11) is removed, and a regression test asserts it stays empty.

## M4 — investigated and closed as not achievable on this dataset

I ran every standard SAR flood-retrieval approach and scored each against GFM. The script
`scripts/investigate_sar_retrieval.py` reproduces the whole thing and writes
`outputs/m4_investigation.json`.

| rule | precision | IoU |
|---|---:|---:|
| chance baseline | 0.047 | — |
| VV threshold (best of −24…−14 dB) | 0.070 | 0.028 |
| VH threshold (best of −24…−18 dB) | 0.064 | 0.043 |
| VV−VH ratio, best of 0…6 dB | **0.076** | 0.074 |
| change detection vs autumn reference | 0.044 | 0.026 |
| **control: post-flood vs reference** | **0.044** | 0.021 |

Two findings settle it:

1. **Registration is perfect.** Scanning offsets ±800 m in 20 m steps, the darkest VV
   alignment with the NHD river is at **dr=0, dc=0 (gain 0.00 dB)**. Nothing is misaligned.
2. **The control is indistinguishable from the flood date.** Post-flood-minus-reference and
   flood-minus-reference give the same precision. So the detectors are responding to
   seasonal land-cover change, not to inundation.

The physical reason: within a 240 m band around the river, VV is only **1.55 dB** darker on
the flood date and **2.45 dB brighter** on the post-flood date. A 1.5 dB contrast with ~1 dB
intra-class spread cannot be thresholded.

**Closed.** Do not re-attempt without a different sensor, finer resolution, or an independent
(non-SAR) reference. The reproducible negative result is the deliverable.

## M5 — fixed: grid now covers Hickson

`rtc_utm15/*_seg1_utm15.tif` really is EPSG:4326 (535x575, ~30 m E-W by ~19 m N-S) despite
the name. Two separate problems, both now handled:

1. **It is usable.** `SarRtcAdapter` now includes seg1 in the mosaic (warped like any other
   source; it overlaps seg2 between 46.755 and 46.760 N).
2. **The bigger issue was the grid.** The corridor grid was built only from `rtc20m/seg*`,
   whose southern edge is 46.755 N. So **Hickson (46.6595 N) was outside the grid entirely**
   and could never be validated. `extend_grid()` now grows the grid to include seg1:
   2455x7969 -> **2455x8522**, south edge 46.7551 -> **46.6557 N**, alignment preserved
   exactly (offset 0.000000 m).

Hickson is now inside the grid. It still validates as `outside_mask`, because **GFM is 0 %
valid south of 46.76 N** — a product limit, not a pipeline limit. Verified per latitude band.

## Central finding (2026-12)

The satellite surface does **not** replace gauges on this reach. Measured:

| Test | MAE |
|---|---:|
| Gauge spline, 6 gauges, no satellite | 0.73 m |
| Same spline, 5 gauges (Thompson skipped) | **0.77 m** |
| FwDET — the raster actually written | **5.10 m** (1 gauge) |
| Satellite with a shoreline gap | **5.07 m** (worst 18.1 m) |

Extent reconciliation: the earlier "2x discrepancy" against FINAL_REPORT.md was two
different bounding boxes, not a bug. The report used a wide bbox; the pipeline uses the SAR
corridor. Both reproduce exactly. See `VALIDATION_RESULTS.md` section 3.

Consequence: this is an extent + gauge-interpolation product, not an ungauged height
retrieval.

## Attempted this session

### Spline channel interpolation — SUCCEEDED

Replaced linear-in-latitude interpolation in `s04` with a natural cubic spline. Halves the
leave-one-gauge-out error on every one of the 5 scenes (MAE 1.484 -> 0.728 m on near_crest;
max error 4.04 -> 2.54 m). Config: `[channel] interp = "spline"`.

### Independent altimetry validation — NOT POSSIBLE with this data

Credentials were fixed (EDL token obtained), six ATL13 granules were downloaded (764 MB),
and every beam was inspected. **No ICESat-2 beam crosses this reach**: nearest approach to
Fargo is 214 km, most beams 425–432 km. The earlier "10 granules over the reach" claim came
from trusting CMR's bounding-box match, but an ATL13 granule is a ~2,800 km along-track
strip, so its bbox overlaps the reach regardless of where the beams actually are. Same
problem for SWOT, whose granules carry continent-scale bounding rectangles.

`scripts/validate_against_altimetry.py` is complete and correct, but has no suitable input
for this reach. The downloaded granules have been deleted. See
`HOW_TO_GET_WATER_HEIGHT.md` Part 3 for the per-beam evidence.

**SWOT reach-ID query — RUN, avenue closed for this event.** The Red River of the North *is*
a named SWOT/SWORD reach (`71226800041` … `71226500181`, 23 contiguous mainstem reaches,
1,475 nodes, 1,089 with observed WSE). But the 2023 swaths cross only the Fargo end
(46.60–47.04 N, roughly the first 20 km of 151 km), and the public node product carries
only an all-overpass median with no dates. It cannot supply an independent 2023 height
series or replace the gauges. Evidence and method: `GROUND_TRUTH.md` §4.3.

## Still missing

### Data

| # | Item | Impact | Action |
|---|---|---|---|
| M1 | **Bathymetry / channel cross-sections** | In-channel depth is flood *rise above baseflow*, not depth above bed. Unfixable by code. | acquire bed geometry, or accept the limitation |
| M2 | GFM coverage on 4 of 6 dates | Only 2023-04-26 and 2023-05-08 can run; the other 3 scenes are skipped | needs an independent extent source (M4 is closed) |
| M3 | High-water marks | Validation ceiling stays n = 6 gauges | verified none exist; request path documented in `GROUND_TRUTH.md` |

### Code

| # | Item | Impact | Notes |
|---|---|---|---|
| M6 | `aoi.reach_km`, `aoi.half_width_km` unused | cosmetic | config carries them but no stage consumes them |

### Deliberately not done

| Item | Why |
|---|---|
| Geodesic along-channel ordering | attempted, degraded MAE 1.76 → 6.84 m because the NHD mainstem is overlapping segments, not an ordered line. Documented in `along_channel_km()`; needs a topological flowline ordering first. |
| 1 m DEM as primary | covers 21.1 % of the corridor vs 91.8 %; cannot improve a 20 m output grid. Kept as the cross-check. |
| Tuning the SAR threshold | the sweep peaks *below* chance; tuning would be fitting noise. |
| Channel bed depth | no bathymetry exists (M1). |

## Current verification state

| Check | Result |
|---|---|
| `check_inputs.py --grid` | **18 checks: 16 pass, 2 warn, 0 fail** |
| pytest | **39 pass** |
| Full 5-scene run | 135 s (measured on the extended 20.9 Mpx grid) |
| Deterministic | yes, identical SHA-256 |
| Extent in-reach | 349 km² / 160 km² (GFM) |
| Channel prior held out (diagnostic, not written) | ME −0.29 m, MAE **0.77 m**, n=5 |

The 4 warnings are all expected and documented: `sar_rise` (4/6 gauges by design),
two `permanent_water_*` families (the old 40 °N tiles are still on disk alongside the new
50 °N ones, so the glob matches both), and `gfm_flood_extent` (4 of 6 tiles are nodata
in-reach).




