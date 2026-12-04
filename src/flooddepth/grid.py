"""Canonical analysis grid.

All rasters are warped onto one grid: EPSG:32614, 20 m, origin snapped to the SAR
seg* tile transform. Building the grid from the SAR tiles (rather than the DEM or a
bounding box) is what makes the segment mosaic exact and change detection valid.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

RES_DEFAULT = 20.0
CRS_DEFAULT = "EPSG:32614"


@dataclass(frozen=True)
class CanonicalGrid:
    crs: str
    res: float
    left: float
    top: float
    width: int
    height: int

    @property
    def bounds(self) -> tuple[float, float, float, float]:
        return (self.left, self.top - self.height * self.res,
                self.left + self.width * self.res, self.top)

    def transform(self):
        from affine import Affine
        return Affine(self.res, 0.0, self.left, 0.0, -self.res, self.top)

    def shape(self) -> tuple[int, int]:
        return (self.height, self.width)


def build_grid(segment_paths: list[Path], crs: str = CRS_DEFAULT,
               res: float = RES_DEFAULT) -> CanonicalGrid:
    """Union of the segment bounds, snapped inward to a res-aligned origin."""
    import rasterio
    from rasterio.warp import transform_bounds

    segment_paths = list(segment_paths)
    if not segment_paths:
        raise ValueError(
            "build_grid() received no raster paths. The caller's glob matched nothing - "
            "check the data path. (An empty list used to surface as "
            "'OverflowError: cannot convert float infinity to integer'.)")

    l = b = float("inf")
    r = t = float("-inf")
    for p in segment_paths:
        with rasterio.open(p) as ds:
            bl, bb, br, bt = transform_bounds(ds.crs, crs, *ds.bounds)
            l, b, r, t = min(l, bl), min(b, bb), max(r, br), max(t, bt)

    left = _floor_to(l, res)
    top = _ceil_to(t, res)
    width = int(round((r - left) / res))
    height = int(round((top - b) / res))
    return CanonicalGrid(crs, res, left, top, width, height)


def crop_grid(grid: CanonicalGrid, bbox_lonlat: tuple[float, float, float, float]
              ) -> CanonicalGrid:
    """Clip a grid to a lon/lat box, keeping the original pixel alignment.

    Used for development on a memory-limited machine: the full corridor is 19.6 Mpx
    (~78 MB per float32 array) and griddata over that is not viable on 16 GB.
    Alignment is preserved by snapping the crop to the parent grid's origin, so a
    cropped run and a full run produce identical values in the overlap.
    """
    import math

    from rasterio.warp import transform_bounds

    west, south, east, north = bbox_lonlat
    # transform_bounds gives (left, bottom, right, top) in the destination CRS
    left, bottom, right, top = transform_bounds(
        "EPSG:4326", grid.crs, west, south, east, north, densify_pts=21)

    # snap outward to the parent grid so pixel edges coincide exactly
    left = grid.left + math.floor((left - grid.left) / grid.res) * grid.res
    right = grid.left + math.ceil((right - grid.left) / grid.res) * grid.res
    top = grid.top - math.floor((grid.top - top) / grid.res) * grid.res
    bottom = grid.top - math.ceil((grid.top - bottom) / grid.res) * grid.res

    # clamp to the parent extent
    left = max(left, grid.left)
    top = min(top, grid.top)
    right = min(right, grid.left + grid.width * grid.res)
    bottom = max(bottom, grid.top - grid.height * grid.res)

    width = int(round((right - left) / grid.res))
    height = int(round((top - bottom) / grid.res))
    if width < 1 or height < 1:
        raise ValueError(f"crop bbox {bbox_lonlat} does not intersect the grid")
    return CanonicalGrid(grid.crs, grid.res, left, top, width, height)


def extend_grid(grid: CanonicalGrid, extra_paths: list[Path]) -> CanonicalGrid:
    """Grow the grid to include further rasters, keeping the original 20 m alignment.

    Needed because the SAR corridor was built only from the `rtc20m/seg*` tiles, whose
    southern edge is 46.755 N. The Hickson->Fargo segment lives in `rtc_utm15/seg1` and
    starts at 46.6595 N -- Hickson is a real in-reach gauge that fell outside the grid
    entirely. Extending (rather than rebuilding) preserves the seg* alignment.
    """
    import math

    import rasterio
    from rasterio.warp import transform_bounds

    l, b = grid.bounds[0], grid.bounds[1]
    r, t = grid.bounds[2], grid.bounds[3]
    for path in extra_paths:
        with rasterio.open(path) as ds:
            bl, bb, br, bt = transform_bounds(ds.crs, grid.crs, *ds.bounds)
            l, b, r, t = min(l, bl), min(b, bb), max(r, br), max(t, bt)

    left = grid.left + math.floor((l - grid.left) / grid.res) * grid.res
    top = grid.top - math.floor((grid.top - t) / grid.res) * grid.res
    right = grid.left + math.ceil((r - grid.left) / grid.res) * grid.res
    bottom = grid.top - math.ceil((grid.top - b) / grid.res) * grid.res
    width = int(round((right - left) / grid.res))
    height = int(round((top - bottom) / grid.res))
    return CanonicalGrid(grid.crs, grid.res, left, top, width, height)


def grid_memory_mb(grid: CanonicalGrid, n_arrays: int = 8) -> float:
    """Rough peak memory for float32 working arrays on this grid."""
    return grid.width * grid.height * 4 * n_arrays / 1024 ** 2


def _floor_to(v: float, step: float) -> float:
    import math
    if not math.isfinite(v):
        raise ValueError(
            f"cannot snap a non-finite bound ({v}) to a grid. This means the input "
            "rasters had no usable extent.")
    return math.floor(v / step) * step


def _ceil_to(v: float, step: float) -> float:
    import math
    if not math.isfinite(v):
        raise ValueError(
            f"cannot snap a non-finite bound ({v}) to a grid. This means the input "
            "rasters had no usable extent.")
    return math.ceil(v / step) * step


def assert_aligned(ds_path: Path, grid: CanonicalGrid, tol: float = 1e-6) -> None:
    """Raise if a raster is not exactly on the canonical grid."""
    import rasterio

    with rasterio.open(ds_path) as ds:
        got_epsg = ds.crs.to_epsg() if ds.crs else None
        want_epsg = int(grid.crs.split(":")[1])
        if got_epsg != want_epsg:
            raise ValueError(f"{ds_path.name}: CRS EPSG:{got_epsg} != EPSG:{want_epsg}")
        if (ds.height, ds.width) != grid.shape():
            raise ValueError(
                f"{ds_path.name}: shape {(ds.height, ds.width)} != {grid.shape()}")
        want = grid.transform()
        for got, exp in zip(tuple(ds.transform)[:6], tuple(want)[:6]):
            if abs(got - exp) > tol:
                raise ValueError(f"{ds_path.name}: transform off by {got - exp}")


def warp_to_grid(src_path: Path, grid: CanonicalGrid, *, resampling: str = "bilinear",
                 src_nodata: float | None = None, dst_nodata: float | None = None):
    """Read a raster resampled onto the canonical grid, returning (array, valid_mask)."""
    import numpy as np
    import rasterio
    from rasterio.warp import Resampling, reproject

    table = {
        "nearest": Resampling.nearest,
        "bilinear": Resampling.bilinear,
        "cubic": Resampling.cubic,
        "average": Resampling.average,
    }
    if resampling not in table:
        raise ValueError(f"unknown resampling '{resampling}'")

    dst = np.full(grid.shape(), np.nan, dtype="float32")
    with rasterio.open(src_path) as src:
        src_nd = src.nodata if src_nodata is None else src_nodata
        reproject(
            source=rasterio.band(src, 1),
            destination=dst,
            src_transform=src.transform,
            src_crs=src.crs,
            src_nodata=src_nd,
            dst_transform=grid.transform(),
            dst_crs=grid.crs,
            dst_nodata=np.nan,
            resampling=table[resampling],
        )
    valid = np.isfinite(dst)
    if dst_nodata is not None:
        dst[~valid] = dst_nodata
    return dst, valid
