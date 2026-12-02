"""Flood-extent adapter.

Two sources, and the choice matters:

  "sar_threshold" : threshold the RTC backscatter. **Does not work on this reach.**
                    Flooded and dry land have indistinguishable VV and VH distributions
                    (VV -8.9 vs -9.1 dB, VH -16.4 vs -17.4 dB); k-means clustering finds
                    no flood class. See docs/DATA_DEFECTS.md D3.

  "gfm"           : use the Copernicus EMS Global Flood Monitoring extent. GFM is an
                    operational Sentinel-1 based product, so this is an externally
                    produced extent, not our own retrieval. Recorded as such in the
                    manifest so no result is ever presented as our own SAR mapping.

GFM coverage is the binding constraint: valid in-reach on only 2 of the 6 downloaded
dates (2023-04-26 and 2023-05-08). Scenes without GFM cannot produce a mask.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from flooddepth.grid import CanonicalGrid, warp_to_grid
from flooddepth.sources.base import sha256

# GFM class codes we treat as water. 255 is nodata, 0 is land.
GFM_WATER_CLASSES = (1, 2, 3)
GFM_NODATA = 255


@dataclass
class GfmMask:
    mask: np.ndarray
    valid: np.ndarray
    source_file: str
    scene_date: str
    stats: dict


def _scene_date_from_name(path: Path) -> str | None:
    m = re.search(r"(\d{8})T", path.name)
    return m.group(1) if m else None


class GfmAdapter:
    """Nearest-in-time GFM flood extent for a scene."""

    def __init__(self, data_root: Path, max_hours_apart: float = 24.0):
        self.files = sorted((data_root / "flood_extent/gfm").glob("ENSEMBLE_FLOOD_*.tif"))
        self.max_hours = max_hours_apart
        if not self.files:
            raise FileNotFoundError("no GFM tiles under flood_extent/gfm")

    def find_for_scene(self, scene_utc: str) -> Path | None:
        """Closest GFM acquisition to the scene time, within max_hours."""
        from datetime import datetime

        want = datetime.fromisoformat(scene_utc.replace("Z", "+00:00"))
        best, best_h = None, None
        for f in self.files:
            d = _scene_date_from_name(f)
            if d is None:
                continue
            got = datetime.strptime(d, "%Y%m%d").replace(tzinfo=want.tzinfo)
            hours = abs((got - want).total_seconds()) / 3600.0
            if best_h is None or hours < best_h:
                best, best_h = f, hours
        if best is None or best_h is None or best_h > self.max_hours:
            return None
        return best

    def load(self, scene_utc: str, grid: CanonicalGrid) -> GfmMask | None:
        path = self.find_for_scene(scene_utc)
        if path is None:
            return None

        raw, _ = warp_to_grid(path, grid, resampling="nearest")
        finite = np.isfinite(raw)
        # Cast only finite values so NaN cannot poison the integer conversion.
        as_int = np.full(grid.shape(), -1, dtype="int32")
        as_int[finite] = np.rint(raw[finite]).astype("int32")
        in_reach = finite & (as_int != GFM_NODATA)
        water = in_reach & np.isin(as_int, GFM_WATER_CLASSES)

        valid_px = int(in_reach.sum())
        total_px = int(grid.width * grid.height)
        stats = {
            "source": "gfm",
            "file": path.name,
            "scene_date": _scene_date_from_path(path),
            "valid_frac_of_grid": round(valid_px / max(1, total_px), 4),
            "water_px": int(water.sum()),
            "water_km2": round(water.sum() * grid.res * grid.res / 1e6, 1),
            "caveat": "extent from an external operational product, not our SAR retrieval",
        }
        return GfmMask(mask=water, valid=in_reach, source_file=path.name,
                       scene_date=_scene_date_from_path(path) or "", stats=stats)

    def describe(self) -> dict:
        return {
            "adapter": "gfm",
            "n_files": len(self.files),
            "sha256": {f.name: sha256(f) for f in self.files},
        }


def _scene_date_from_path(path: Path) -> str:
    d = _scene_date_from_name(path)
    if d is None:
        return ""
    return f"{d[:4]}-{d[4:6]}-{d[6:]}"
