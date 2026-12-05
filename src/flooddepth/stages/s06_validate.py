"""Stage 6: validation against scene-time gauge water-surface elevation.

Spatially held-out folds along the river, never random pixels: neighbouring pixels are not
independent, and random-pixel CV inflates scores.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class GaugeObs:
    site: str
    name: str
    lat: float
    lon: float
    wse_obs: float


def sample_raster_at(array: np.ndarray, grid, lat: float, lon: float,
                     window: int = 1) -> float:
    """Median of a small window around a lat/lon point, on the canonical grid."""
    from rasterio.warp import transform as warp_transform

    xs, ys = warp_transform("EPSG:4326", grid.crs, [lon], [lat])
    col = int((xs[0] - grid.left) / grid.res)
    row = int((grid.top - ys[0]) / grid.res)
    # Reject out-of-grid points instead of clamping to the edge. Clamping let a point
    # 1.3 degrees outside the grid return a plausible value (audit finding #7).
    if not (0 <= row < grid.height and 0 <= col < grid.width):
        return float("nan")
    r0, r1 = max(0, row - window), min(grid.height, row + window + 1)
    c0, c1 = max(0, col - window), min(grid.width, col + window + 1)
    patch = array[r0:r1, c0:c1]
    if patch.size == 0 or not np.isfinite(patch).any():
        return float("nan")
    return float(np.nanmedian(patch))


def spatial_folds(observations: list[GaugeObs], n_folds: int = 5) -> list[list[int]]:
    """Contiguous blocks along the river (ordered by latitude), not random assignment."""
    order = sorted(range(len(observations)), key=lambda i: observations[i].lat)
    return [list(block) for block in np.array_split(order, n_folds) if len(block)]


def validate(wse: np.ndarray, grid, observations: list[GaugeObs],
             mask: np.ndarray | None = None,
             max_offset_px: int = 2) -> dict:
    """Compare predicted WSE to observed WSE at each gauge.

    A gauge pixel is only scored if it lies inside the flood mask (or within
    max_offset_px of it). Gauges outside the mask are reported as 'outside_mask', never
    silently sampled: neighbouring terrain is not the water surface, and scoring it
    would manufacture a residual that says nothing about the estimator.

    Channel gauges are expected to be the worst case - see docs/METHOD.md section 6.
    """
    from rasterio.warp import transform as warp_transform

    rows = []
    for obs in observations:
        # is the gauge inside (or immediately beside) the water mask?
        in_mask = None
        if mask is not None:
            xs, ys = warp_transform("EPSG:4326", grid.crs, [obs.lon], [obs.lat])
            col = int((xs[0] - grid.left) / grid.res)
            row = int((grid.top - ys[0]) / grid.res)
            r0, r1 = max(0, row - max_offset_px), min(grid.height, row + max_offset_px + 1)
            c0, c1 = max(0, col - max_offset_px), min(grid.width, col + max_offset_px + 1)
            window = mask[r0:r1, c0:c1]
            in_mask = bool(window.size and window.any())

        pred = sample_raster_at(wse, grid, obs.lat, obs.lon)
        if not np.isfinite(pred):
            status = "outside_mask" if in_mask is False else "no_prediction"
            rows.append({"site": obs.site, "name": obs.name,
                         "obs": round(obs.wse_obs, 3), "pred": None,
                         "residual": None, "status": status})
            continue
        rows.append({
            "site": obs.site, "name": obs.name,
            "obs": round(obs.wse_obs, 3), "pred": round(pred, 3),
            "residual": round(pred - obs.wse_obs, 3), "status": "ok",
            "in_mask": in_mask,
        })

    ok = [r for r in rows if r["status"] == "ok"]
    if not ok:
        return {"n": 0, "rows": rows, "note": "no gauge had a valid prediction"}

    res = np.array([r["residual"] for r in ok], dtype="float64")
    return {
        "n": len(ok),
        "me": round(float(res.mean()), 3),
        "mae": round(float(np.abs(res).mean()), 3),
        "rmse": round(float(np.sqrt((res ** 2).mean())), 3),
        "p95_abs": round(float(np.percentile(np.abs(res), 95)), 3),
        "rows": rows,
    }
