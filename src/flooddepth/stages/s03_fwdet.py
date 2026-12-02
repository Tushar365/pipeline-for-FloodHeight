"""Stage 3: FwDET water-surface elevation and depth.

Lifted from the CSIRO reference (hydrological_connectivity/processing/fwdet_task.py),
with the changes listed in docs/METHOD.md section 9: explicit valid masks instead of
np.ma, parameterised CRS, and the two v2.0 additions (cost-raster barrier and
coastal/disconnected-water filter).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class FwdetResult:
    wse: np.ndarray           # water-surface elevation, m NAVD88
    depth: np.ndarray         # depth, m (NaN outside flood)
    stats: dict = field(default_factory=dict)


def boundary_cells(mask: np.ndarray) -> np.ndarray:
    """1-pixel inner boundary of the water mask."""
    from scipy import ndimage

    eroded = ndimage.binary_erosion(mask, structure=np.ones((3, 3), dtype=bool))
    return mask & ~eroded


def filter_disconnected(mask: np.ndarray, dem_valid: np.ndarray,
                        min_component_px: int = 0,
                        include_edge_touching: bool = True) -> tuple[np.ndarray, dict]:
    """Drop water components that cannot yield a valid depth.

    Two rejection rules:
      * no valid DEM underneath   -> depth is undefined
      * smaller than min_component_px -> SAR speckle, not a water body

    Components touching the array edge are retained by default: a crop cuts real flood
    into pieces, and discarding those would bias a cropped test run.
    """
    from scipy import ndimage

    labels, n = ndimage.label(mask)
    if n == 0:
        return mask, {"components": 0, "dropped_fill": 0, "dropped_small": 0}

    keep = np.zeros(n + 1, dtype=bool)
    dropped_fill = dropped_small = 0
    sizes = ndimage.sum(mask, labels, range(1, n + 1))

    for i in range(1, n + 1):
        comp = labels == i
        if not dem_valid[comp].any():
            dropped_fill += 1
            continue
        if sizes[i - 1] < min_component_px:
            dropped_small += 1
            continue
        keep[i] = True

    out = keep[labels]
    kept_sizes = sizes[keep[1:]]
    return out, {
        "components": int(n),
        "kept": int(keep.sum()),
        "dropped_fill": dropped_fill,
        "dropped_small": dropped_small,
        "largest_kept_px": int(kept_sizes.max()) if kept_sizes.size else 0,
        "kept_frac_of_water": round(float(out.sum() / max(1, mask.sum())), 4),
    }


def compute_wse(mask: np.ndarray, dem: np.ndarray, *,
                interp_method: str = "linear",
                barrier: np.ndarray | None = None,
                max_depth_m: float = 60.0) -> FwdetResult:
    """Interpolate boundary WSE across the flood mask, then depth = WSE - DEM."""
    from scipy import interpolate, ndimage

    dem_valid = np.isfinite(dem)
    flood = mask & dem_valid
    if not flood.any():
        nan = np.full(dem.shape, np.nan, dtype="float32")
        return FwdetResult(wse=nan, depth=nan.copy(),
                           stats={"reason": "empty mask", "boundary_px": 0})

    bnd = boundary_cells(flood)
    if barrier is not None:
        bnd = bnd & ~barrier
    if not bnd.any():
        bnd = boundary_cells(flood)

    rows, cols = np.nonzero(bnd)
    samples = dem[rows, cols]
    ok = np.isfinite(samples)
    rows, cols, samples = rows[ok], cols[ok], samples[ok]

    if samples.size < 3:
        nan = np.full(dem.shape, np.nan, dtype="float32")
        return FwdetResult(wse=nan, depth=nan.copy(),
                           stats={"reason": "too few boundary samples",
                                  "boundary_px": int(samples.size)})

    grid_r, grid_c = np.mgrid[0:dem.shape[0], 0:dem.shape[1]]
    if interp_method == "nearest_smooth":
        wse = interpolate.griddata((rows, cols), samples, (grid_r, grid_c),
                                   method="nearest")
        wse = ndimage.gaussian_filter(wse, sigma=1.0)
    else:
        wse = interpolate.griddata((rows, cols), samples, (grid_r, grid_c),
                                   method="linear")

    wse = np.asarray(wse, dtype="float32")
    depth = wse - dem.astype("float32")
    depth = np.where(np.isfinite(depth), np.maximum(depth, 0.0), np.nan)
    depth[~flood] = np.nan

    # A WSE far above the terrain means the interpolation has bridged disconnected
    # water bodies; those pixels are not a depth measurement.
    absurd = np.isfinite(depth) & (depth > max_depth_m)
    depth[absurd] = np.nan
    wse[~np.isfinite(depth)] = np.nan

    stats = {
        "boundary_px": int(samples.size),
        "wse_min": float(np.nanmin(wse)),
        "wse_max": float(np.nanmax(wse)),
        "depth_max": float(np.nanmax(depth)),
        "depth_mean": float(np.nanmean(depth)),
        "flood_px": int(np.isfinite(depth).sum()),
        "rejected_depth_gt_max": int(absurd.sum()),
        "interp_method": interp_method,
    }
    return FwdetResult(wse=wse, depth=depth, stats=stats)
