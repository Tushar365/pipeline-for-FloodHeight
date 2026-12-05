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
      * no valid DEM underneath    -> depth is undefined
      * smaller than min_component_px -> SAR speckle, not a water body

    Components touching the array edge are retained: a crop cuts real flood into
    pieces, and discarding those would bias a cropped run.

    Vectorised: a per-component Python loop over `labels == i` is O(n_components * n_px)
    and dominated the full-corridor runtime. bincount + ndimage.maximum are both O(n_px).
    """
    from scipy import ndimage

    labels, n = ndimage.label(mask)
    if n == 0:
        return mask, {"components": 0, "kept": 0, "dropped_fill": 0,
                      "dropped_small": 0, "largest_kept_px": 0,
                      "kept_frac_of_water": 0.0}

    sizes = np.bincount(labels.ravel(), minlength=n + 1)
    # 1 where a component touches at least one DEM-valid pixel
    has_dem = ndimage.maximum(dem_valid.astype(np.uint8), labels, range(0, n + 1)) > 0
    has_dem[0] = False

    big_enough = sizes >= max(1, min_component_px)
    big_enough[0] = False

    keep = has_dem & big_enough
    out = keep[labels]

    kept_sizes = sizes[1:][keep[1:]]
    return out, {
        "components": int(n),
        "kept": int(keep.sum()),
        "dropped_fill": int((~has_dem[1:]).sum()),
        "dropped_small": int((has_dem[1:] & ~big_enough[1:]).sum()),
        "largest_kept_px": int(kept_sizes.max()) if kept_sizes.size else 0,
        "kept_frac_of_water": round(float(out.sum() / max(1, int(mask.sum()))), 4),
    }


def compute_wse_edt(mask: np.ndarray, dem: np.ndarray, *,
                   barrier: np.ndarray | None = None,
                   smooth_sigma: float = 2.0,
                   max_depth_m: float = 60.0) -> "FwdetResult":
    """FwDET via nearest-boundary assignment (exact Euclidean distance transform).

    This is the algorithm FwDET-GEE uses, and it is the reason the full corridor is
    runnable on a laptop: memory is O(n) in the number of pixels (a float64 distance
    array and an int32 index pair), with no triangulation of boundary points.

    Measured on the full 19.6 Mpx corridor: ~5 s, well under 1 GB.

    Semantics are the same as compute_wse(): the water surface at a flooded pixel is
    estimated from the nearest shoreline elevation. Smoothing removes the Voronoi
    stair-stepping that pure nearest-neighbour assignment produces.
    """
    from scipy import ndimage

    dem_valid = np.isfinite(dem)
    flood = mask & dem_valid
    if not flood.any():
        nan = np.full(dem.shape, np.nan, dtype="float32")
        return FwdetResult(wse=nan, depth=nan.copy(),
                           stats={"reason": "empty mask", "boundary_px": 0,
                                  "method": "edt"})

    bnd = boundary_cells(flood)
    if barrier is not None:
        bnd = bnd & ~barrier
    if not bnd.any():
        bnd = boundary_cells(flood)

    boundary_px = int(bnd.sum())
    if boundary_px == 0:
        nan = np.full(dem.shape, np.nan, dtype="float32")
        return FwdetResult(wse=nan, depth=nan.copy(),
                           stats={"reason": "no boundary", "boundary_px": 0,
                                  "method": "edt"})

    # For every pixel, the index of the nearest boundary pixel.
    # return_indices gives int32 (2, H, W) - this is the only large allocation.
    _dist, idx = ndimage.distance_transform_edt(~bnd, return_indices=True)
    nearest_wse = dem[idx[0], idx[1]].astype("float32")
    del idx

    # Smooth the assigned surface to remove Voronoi facets. Inside the flood only:
    # a constant fill elsewhere keeps the filter from seeing sharp nodata edges.
    filled = np.where(flood, nearest_wse, 0.0).astype("float32")
    weights = ndimage.gaussian_filter(flood.astype("float32"), smooth_sigma)
    smoothed = ndimage.gaussian_filter(filled, smooth_sigma)
    with np.errstate(invalid="ignore", divide="ignore"):
        wse = np.where(weights > 1e-6, smoothed / np.maximum(weights, 1e-6), nearest_wse)
    wse = np.where(flood, wse, np.nan).astype("float32")
    del filled, weights, smoothed, nearest_wse

    depth = wse - dem.astype("float32")
    depth = np.where(np.isfinite(depth), np.maximum(depth, 0.0), np.nan)
    depth[~flood] = np.nan

    absurd = np.isfinite(depth) & (depth > max_depth_m)
    depth[absurd] = np.nan
    wse[~np.isfinite(depth)] = np.nan

    stats = {
        "method": "edt",
        "boundary_px": boundary_px,
        "smooth_sigma": smooth_sigma,
        "wse_min": float(np.nanmin(wse)),
        "wse_max": float(np.nanmax(wse)),
        "depth_max": float(np.nanmax(depth)),
        "depth_mean": float(np.nanmean(depth)),
        "flood_px": int(np.isfinite(depth).sum()),
        "rejected_depth_gt_max": int(absurd.sum()),
    }
    return FwdetResult(wse=wse, depth=depth, stats=stats)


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


# --------------------------------------------------------------------------------------
# v2.0 additions that METHOD section 3/4 requires
# --------------------------------------------------------------------------------------

def build_cost_barrier(mask: np.ndarray, permanent_water: np.ndarray | None,
                       slope_deg: np.ndarray | None,
                       slope_max_deg: float = 10.0) -> np.ndarray:
    """Boundary cells that must NOT be used as WSE samples.

    The v2.0 "cost raster" idea: on a shoreline that is a channel bank or a steep slope,
    the DEM value is not the flood water surface, so using it corrupts the interpolation.
    Returns a boolean array of cells to exclude from the boundary set.

    Excluded when adjacent to permanent water (the "shore" is a river bank) or where the
    local slope exceeds slope_max_deg (the "shore" is a bluff, not a flood edge).
    """
    from scipy import ndimage

    barrier = np.zeros(mask.shape, dtype=bool)
    if permanent_water is not None:
        # Accept either a boolean mask or a float raster (e.g. JRC occurrence %).
        # The old branch mixed float32 with bool and raised TypeError on that input.
        pw = np.asarray(permanent_water)
        if pw.dtype != bool:
            pw = np.isfinite(pw) & (pw > 0)
        if pw.any():
            barrier |= ndimage.binary_dilation(pw, np.ones((3, 3), dtype=bool))
    if slope_deg is not None:
        steep = np.isfinite(slope_deg) & (slope_deg > slope_max_deg)
        if steep.any():
            barrier |= ndimage.binary_dilation(steep, np.ones((3, 3), dtype=bool))
    return barrier


def coastal_filter(mask: np.ndarray, dem_valid: np.ndarray,
                   min_component_px: int = 100,
                   require_interior: bool = True) -> tuple[np.ndarray, dict]:
    """Drop water components that look like edge artefacts.

    v2.0's coastal filter: a component that touches the grid edge and has no interior
    (DEM-valid) support is an artefact of the grid boundary, not observed water. Unlike
    filter_disconnected this keeps components that touch the edge *and* extend inland.
    """
    from scipy import ndimage

    labels, n = ndimage.label(mask)
    if n == 0:
        return mask, {"components": 0, "dropped": 0}

    sizes = np.bincount(labels.ravel(), minlength=n + 1)
    has_dem = ndimage.maximum(dem_valid.astype(np.uint8), labels, range(0, n + 1)) > 0
    has_dem[0] = False

    on_edge = np.zeros(n + 1, dtype=bool)
    for edge in (labels[0, :], labels[-1, :], labels[:, 0], labels[:, -1]):
        on_edge[np.unique(edge)] = True
    on_edge[0] = False

    keep = has_dem & (sizes >= max(1, min_component_px))
    if require_interior:
        keep &= ~(on_edge & (sizes < min_component_px * 10))
    keep[0] = False

    out = keep[labels]
    return out, {
        "components": int(n),
        "kept": int(keep.sum()),
        "dropped": int(n - keep.sum()),
        "edge_touching_dropped": int((on_edge & ~keep)[1:].sum()),
    }
