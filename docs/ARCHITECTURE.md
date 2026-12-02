# Architecture

## 1. Data flow

```
          data\ (read-only)                                pipeline--v.1\outputs\
 ┌───────────────────────────────┐
 │ sentinel1\rtc20m\  VV/VH x5   │──┐
 │ dem\dem10m\        envelope   │──┤
 │ permanent_water\   JRC GSW    │──┼──► sources\ (adapters) ──► grid.py ──► stages\
 │ context\           NLCD, NHD  │──┤        probe()/load()      one 20 m      s01..s06
 │ flood_extent\gfm\  extent     │──┤        contract check       EPSG:32614        │
 │ usgs_gauges\       63160 RDB  │──┘                                              ▼
 └───────────────────────────────┘                              outputs\runs\{run_id}\
                                                                ├─ manifest.json
                                                                ├─ depth\{scene}.tif
                                                                └─ validation\{scene}.csv
```

## 2. Layers

| Layer | Module | Responsibility | Depends on |
|---|---|---|---|
| Contract | `registry.py` | `InputSpec` dataclass + `probe()`: CRS, dtype, nodata, bounds, valid fraction, SHA-256 | rasterio |
| Grid | `grid.py` | Build the canonical 20 m EPSG:32614 grid; warp any raster onto it; assert extent/shape | registry |
| Adapters | `sources\*.py` | Translate one dataset into arrays on the canonical grid | registry, grid |
| Stages | `stages\*.py` | The algorithm. Pure functions over arrays + metadata | sources, grid |
| Orchestration | `cli.py` | Read config → resolve adapters → run stages → write manifest | all |
| Config | `configs\*.toml` | Everything site-specific: AOI, scenes, paths, thresholds | — |

**The seam:** stages depend on the adapter *protocol*, not on adapters themselves.

```python
class Adapter(Protocol):
    name: str
    def spec(self) -> InputSpec: ...
    def load(self, grid: CanonicalGrid) -> np.ndarray: ...   # 2-D, masked, canonical grid
```

`sar_rtc.Adapter.load()` mosaics the 7 segment tiles for one date and returns VV/VH.
`dem.Adapter.load()` opens either the 10 m envelope or the 1 m tile mosaic. Both satisfy
the protocol, so `s03_fwdet` never learns which DEM it got. Swapping Red River for another
reach = a new TOML file.

## 3. Canonical grid

| Property | Value | Why |
|---|---|---|
| CRS | EPSG:32614 (UTM 15N, WGS84) | SAR native; metric; one zone covers the reach |
| Resolution | 20 m | SAR native; the only grid identical across all 5 dates |
| Extent | union of the `seg2..seg6` tile bounds | Exactly covers the SAR corridor |
| Origin | snapped to the SAR `seg*` transform origin | Makes segment mosaicking exact, no resampling |

Alignment is **asserted, not assumed**: `grid.assert_aligned(arr)` raises if a warped raster
has a shape or transform that differs from the canonical grid. Both `dem10m` files are
EPSG:4326 and the 1 m tiles are EPSG:26914, so they are always warped bilinearly; masks are
warped nearest-neighbour.

> Note: EPSG:26914 (NAD83) → EPSG:32614 (WGS84) differs by ~1–2 m. Irrelevant at 20 m,
> material at 1 m. `dem.py` records which source was used in the manifest.

## 4. Stage contracts

Each stage has a typed input/output signature so it can be tested in isolation.

| Stage | In | Out | Failure mode it must prevent |
|---|---|---|---|
| `s01_mask` | VV, VH, scene metadata | boolean water mask | Mask on `-32768` fill pixels |
| `s02_watermask` | mask, JRC occurrence, NLCD | flood-only mask | Counting permanent river as flood |
| `s03_fwdet` | mask, DEM | depth raster (m) | Including disconnected water bodies / coastal artefacts |
| `s04_channel` | depth, mainstem, gauges | corrected depth | Reporting FwDET channel depth as truth |
| `s05_uncertainty` | depth, landcover | depth + uncertainty band | Quoting a single MAE instead of depth-dependent error |
| `s06_validate` | depth, gauges, folds | metrics CSV | In-sample scoring |

## 5. Run manifest

Every run writes `outputs\runs\{run_id}\manifest.json`:

```json
{
  "run_id": "rr2023_v1",
  "started_utc": "...",
  "config_hash": "sha256:...",
  "code_version": "v0.1",
  "python": "3.12.x", "rasterio": "...", "numpy": "...",
  "inputs": [{"name": "sar_near_crest_vv", "path": "...", "sha256": "...", "crs": "EPSG:32614"}],
  "outputs": [{"name": "depth_near_crest", "path": "...", "sha256": "..."}]
}
```

This is what makes "reproduce" a check rather than a claim.

## 6. Non-goals

- Hydraulic/hydrodynamic modelling. This is a remote-sensing estimator, not a model.
- Bathymetry. FwDET cannot recover bed elevation; `s04_channel` is an explicit correction,
  not a solution (see `docs/METHOD.md` §6).
- Multi-zone production scaling (dask/S3). The CSIRO MDB layer is deliberately not reused.
