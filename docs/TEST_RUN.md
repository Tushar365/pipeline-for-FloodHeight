# Run times and memory

**The full corridor now runs.** The run *attempts* 5 scenes and **produces 2**: `near_crest` and `falling_limb`. The other three skip because GFM has no in-reach coverage on those dates. Timings below are for the attempt.

| Stage | Time | Notes |
|---|---:|---|
| build canonical grid | 1.1 s | 2455 x 8522 @ 20 m = 20.9 Mpx (after seg1 extension) |
| DEM warp to grid | 15 s | 10 m envelope -> 20 m UTM |
| SAR VV load (7 tiles) | 4.6 s | per scene |
| SAR VH load (7 tiles) | 4.9 s | per scene |
| s01 mask | 2.6 s | |
| s03 component filter | 1.8 s | vectorised (was >300 s) |
| s03 FwDET (EDT) | 8.5 s | |
| **5 scenes attempted, 2 produced** | **135 s** | measured after the seg1 grid extension |
| Peak RSS | < 2 GB | no tiling needed |

## What made it fit

Two changes, no hardware change:

1. **FwDET via Euclidean distance transform.** `scipy.ndimage.distance_transform_edt` with
   `return_indices=True` finds the nearest boundary pixel for every pixel in O(n). The old
   `scipy.interpolate.griddata` triangulated every boundary sample and interpolated over
   all 19.6 M output pixels — that is what would have needed tens of GB. Measured: 8.5 s
   for the full corridor, with a float64 distance array + int32 index pair as the only
   large allocations.

2. **Vectorised the component filter.** The original looped `labels == i` for every
   component — on the full corridor that is 25,098 components x 19.6 M pixels. Replaced
   with `np.bincount` for sizes and `ndimage.maximum` for the DEM-validity test, both
   O(n_px).

## Small AOI, while developing

```powershell
$env:PYTHONPATH = "$PWD\src"
python -m flooddepth.cli run --config configs\red_river_2023.toml `
  --scenes near_crest --bbox -96.83 46.83 -96.74 46.89
```

0.12 Mpx, ~20 s. Useful when iterating on the mask or the QA gates.

## Known scaling limit

`s03` still allocates the full `(2, H, W)` index array from `distance_transform_edt`
(~167 MB at 20.9 Mpx). That is fine here. If the AOI grows by ~10x, tile it: overlapping
windows of ~5 Mpx, >= 10 px overlap, mosaic the depth rasters.

## Verified on the full corridor

| Check | Result |
|---|---|
| Runtime, 5 scenes attempted | 135 s |
| Deterministic | yes (identical SHA-256 across runs) |
| Depth non-negative | pass |
| Fill leakage | none |
| Grid conformance | pass (every output 2455 x 8522, EPSG:32614) |
| Gauge agreement | **fails** — see `docs/DATA_DEFECTS.md` D1/D3 |



