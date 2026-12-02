"""SAR RTC adapter: mosaics the 7 corridor segments for one scene onto the canonical grid.

Known defects encoded here, not worked around silently:
  * fill is -32768 and is NOT declared as nodata in the GeoTIFFs
  * "rise" has no data north of ~47.85N (Grand Forks, Oslo are fill)
  * rtc_utm15/seg1 files are EPSG:4326 on a different grid than rtc20m/seg2
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from flooddepth.grid import CanonicalGrid, warp_to_grid
from flooddepth.registry import InputSpec
from flooddepth.sources.base import AdapterError, assert_on_grid, sentinel_to_nan, sha256

FILL = (-32768.0,)


@dataclass
class SarScene:
    name: str
    utc: str
    segments: list[str]
    valid_aoi_north: float
    vh_threshold_db: float
    vv_threshold_db: float


class SarRtcAdapter:
    """One scene, one polarisation, mosaic of the 7 corridor tiles."""

    def __init__(self, scene: SarScene, data_root: Path, polarisation: str = "vh"):
        if polarisation not in ("vv", "vh"):
            raise ValueError("polarisation must be 'vv' or 'vh'")
        self.scene = scene
        self.data_root = data_root
        self.polarisation = polarisation
        self.name = f"sar_{scene.name}_{polarisation}"
        self.tiles = sorted(
            (data_root / "sentinel1/rtc20m").glob(f"{scene.name}_{polarisation}_*.tif"))
        # all segments for this polarisation, used to build a grid covering the corridor
        self.all_segment_tiles = sorted(
            (data_root / "sentinel1/rtc20m").glob(f"*_{polarisation}_*.tif"))

    def spec(self) -> InputSpec:
        return InputSpec(
            name=self.name,
            pattern=f"sentinel1/rtc20m/{self.scene.name}_{self.polarisation}_*.tif",
            kind="raster", epsg=32614, nodata=None,
            min_files=len(self.scene.segments), coverage="union",
            notes="fill -32768 undeclared as nodata",
        )

    def load(self, grid: CanonicalGrid) -> np.ndarray:
        if not self.tiles:
            raise AdapterError(f"{self.name}: no tiles found")
        mosaic = np.full(grid.shape(), np.nan, dtype="float32")
        for tile in self.tiles:
            arr, valid = warp_to_grid(tile, grid, resampling="bilinear")
            arr = sentinel_to_nan(arr, FILL)
            fill = np.isnan(arr) | ~valid
            replace = np.isnan(mosaic) & ~fill
            mosaic[replace] = arr[replace]
        assert_on_grid(mosaic, grid, self.name)
        return _apply_valid_aoi(mosaic, grid, self.scene.valid_aoi_north)

    def describe(self) -> dict:
        return {
            "adapter": "sar_rtc",
            "scene": self.scene.name,
            "utc": self.scene.utc,
            "polarisation": self.polarisation,
            "tiles": [t.name for t in self.tiles],
            "sha256": {t.name: sha256(t) for t in self.tiles},
            "valid_aoi_north": self.scene.valid_aoi_north,
            "defects": ["fill -32768 undeclared as nodata"]
            + (["no data north of 47.85N"] if self.scene.name == "rise" else []),
        }


def _apply_valid_aoi(mosaic: np.ndarray, grid: CanonicalGrid,
                     north_limit: float) -> np.ndarray:
    """Mask the parts of the scene known to be fill, using a latitude bound."""
    if north_limit >= 90.0:
        return mosaic
    from rasterio.warp import transform as warp_transform

    rows = np.arange(grid.height)
    y = grid.top - (rows + 0.5) * grid.res
    xs = np.full_like(y, grid.left + grid.width * grid.res / 2.0)
    _lon, lat = warp_transform(grid.crs, "EPSG:4326", xs, y)
    lat = np.asarray(lat)
    too_far_north = lat > north_limit
    if too_far_north.any():
        mosaic[too_far_north, :] = np.nan
    return mosaic
