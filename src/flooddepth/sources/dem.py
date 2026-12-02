"""DEM adapter: 10 m envelope (default) or a mosaic of 1 m tiles."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from flooddepth.grid import CanonicalGrid, warp_to_grid
from flooddepth.registry import InputSpec
from flooddepth.sources.base import AdapterError, assert_on_grid, sentinel_to_nan, sha256

DEM_FILL_10M = (-9999.0,)
DEM_FILL_1M = (-999999.0,)


@dataclass
class DemConfig:
    primary: Path
    tiles: list[Path]
    resampling: str = "bilinear"
    nodata: float = -9999.0


class DemAdapter:
    def __init__(self, cfg: DemConfig):
        self.cfg = cfg
        self.name = "dem"
        if not cfg.primary.exists() and not cfg.tiles:
            raise AdapterError(f"no DEM at {cfg.primary} and no tiles given")
        self.used_1m = bool(cfg.tiles)

    def spec(self) -> InputSpec:
        return InputSpec(
            name=self.name,
            pattern=str(self.cfg.primary.name),
            kind="raster", epsg=4326 if not self.used_1m else 26914,
            nodata=self.cfg.nodata,
        )

    def load(self, grid: CanonicalGrid) -> np.ndarray:
        if self.used_1m:
            dem = self._load_tiles(grid)
        else:
            dem, _valid = warp_to_grid(self.cfg.primary, grid,
                                       resampling=self.cfg.resampling,
                                       src_nodata=self.cfg.nodata)
            dem = sentinel_to_nan(dem, DEM_FILL_10M + DEM_FILL_1M)
        assert_on_grid(dem, grid, self.name)
        return dem

    def _load_tiles(self, grid: CanonicalGrid) -> np.ndarray:
        mosaic = np.full(grid.shape(), np.nan, dtype="float32")
        for tile in self.cfg.tiles:
            arr, valid = warp_to_grid(tile, grid, resampling=self.cfg.resampling,
                                      src_nodata=DEM_FILL_1M[0])
            arr = sentinel_to_nan(arr, DEM_FILL_1M)
            fill = np.isnan(arr) | ~valid
            replace = np.isnan(mosaic) & ~fill
            mosaic[replace] = arr[replace]
        return mosaic

    def describe(self) -> dict:
        return {
            "adapter": "dem",
            "source": "1m tiles" if self.used_1m else "10m envelope",
            "primary": str(self.cfg.primary),
            "n_tiles": len(self.cfg.tiles),
            "resampling": self.cfg.resampling,
            "sha256_primary": sha256(self.cfg.primary) if self.cfg.primary.exists() else None,
        }
