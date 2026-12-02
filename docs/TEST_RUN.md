# Test run: small AOI on a 16 GB laptop

The full corridor is 19.6 Mpx (7,826 km²). `scipy.interpolate.griddata` on that is not
viable with 16 GB and no GPU: it is O(n) memory for the sample points plus the dense
output grid, and the dense output grid alone is already ~78 MB per float32 array before
any intermediate copy.

**Use `--bbox` and `--scenes` for every development run.**

## Recommended smoke test

```powershell
cd D:\projects\flood-depth-FH_D\0001\flood-depth-pipeline\data\pipeline--v.1
$env:PYTHONPATH="$PWD\src"

# 353x344 px (0.12 Mpx, ~4 MB working set) - Fargo reach, one scene
python -m flooddepth.cli run --config configs\red_river_2023.toml `
  --scenes near_crest --bbox -96.83 46.83 -96.74 46.89
```

Measured on this machine: ~20 s, peak RSS < 600 MB.

## Memory budget

| AOI | Pixels | Working set (8 float32 arrays) | Verdict |
|---|---|---|---|
| `--bbox` 0.09° x 0.06° (Fargo) | 0.12 Mpx | ~4 MB | comfortable |
| `--bbox` 0.2° x 0.2° | ~2 Mpx | ~64 MB | comfortable |
| half corridor (~50 km) | ~5 Mpx | ~160 MB | fine |
| **full corridor** | **19.6 Mpx** | **~630 MB** | arrays fit; `griddata` is the risk |

The raster arrays are not the problem — a 19.6 Mpx float32 is 78 MB. The problem is
`griddata`, which triangulates every boundary sample and interpolates over every output
pixel.

### If you want the full corridor

Two options, in order of effort:

1. **Tile it.** Run `--bbox` over overlapping windows and mosaic the depth rasters.
   Boundaries overlap by >= 10 px so interior WSE is consistent. This is also how the
   CSIRO reference production layer works.
2. **Replace `griddata` with a scanning algorithm.** FwDET-GEE uses a per-row
   nearest-boundary scan, which is O(n) time and one output array. That removes the
   limiting factor entirely and is the right long-term fix.

Neither is implemented yet. Today: **small AOI only.**

## Verified on the small AOI

| Check | Value |
|---|---|
| Runtime | ~20 s for 0.12 Mpx, 1 scene |
| Deterministic | yes — two runs give identical SHA-256 (`2ACE0A23...`) |
| Depth range | 0.00 – 3.83 m |
| Depth non-negative | pass |
| Fill leakage | none |
| Gauge scored | 1 of 6 (`in_mask`), 5 skipped as `outside_mask` |

The single scored gauge is Fargo, and its residual is **-3.52 m**. This is the documented
channel limitation (`docs/METHOD.md` section 6), not a bug: the gauge is 1.4 px from the
nearest water pixel, FwDET interpolates the *floodplain* water surface there, and the
river thalweg is deeper than the DEM implies. It is why `[channel].enabled = false` and
why channel cells are not claimed as validated.

## Why the ticket says "16 GB, no GPU"

Nothing in this pipeline needs a GPU. Every stage is numpy/scipy/rasterio on CPU. The
constraint is RAM, and it is entirely about **AOI size**, not about hardware class.
