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
| G7 | No pytest in a writable environment | tests unrun | `.venv` (Python 3.12) created in-repo; **30 tests pass** |

### A correction inside G2

The first `s02` implementation removed NLCD developed (21–24) and barren (31) classes as
"never floodable". Measured against a real GFM flood it removed **~97,000 developed pixels**
and shattered 9 contiguous components into **467**. Towns flood. `NLCD_NEVER_FLOOD` is now
empty, only open water (class 11) is removed, and a regression test asserts it stays empty.

## Still missing

### Data

| # | Item | Impact | Action |
|---|---|---|---|
| M1 | **Bathymetry / channel cross-sections** | In-channel depth is flood *rise above baseflow*, not depth above bed. Unfixable by code. | acquire bed geometry, or accept the limitation |
| M2 | GFM coverage on 4 of 6 dates | Only 2023-04-26 and 2023-05-08 can run; the other 3 scenes are skipped | needs a separate flood-mask method (M4) |
| M3 | High-water marks | Validation ceiling stays n = 6 gauges | verified: none exist on this reach (D7) |

### Code

| # | Item | Impact | Notes |
|---|---|---|---|
| M4 | **Own SAR flood retrieval** | Pipeline depends on an external product for extent | thresholding provably fails here (D3); needs per-tile adaptive / polarimetric / classifier |
| M5 | `rtc_utm15/seg1` unusable | Hickson→Fargo segment is a different grid (EPSG:4326, anisotropic) | needs a dedicated adapter or re-fetch; not currently loaded |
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
| `check_inputs.py --grid` | **18 checks: 14 pass, 4 warn, 0 fail** |
| pytest | **30 pass** |
| Full 5-scene run | 131 s |
| Deterministic | yes, identical SHA-256 |
| Extent in-reach | 349 km² / 160 km² (GFM) |
| Channel WSE held-out | ME −0.05 m, MAE 1.76 m (near_crest) |

The 4 warnings are all expected and documented: `sar_rise` (4/6 gauges by design),
two `permanent_water_*` families (the old 40 °N tiles are still on disk alongside the new
50 °N ones, so the glob matches both), and `gfm_flood_extent` (4 of 6 tiles are nodata
in-reach).
