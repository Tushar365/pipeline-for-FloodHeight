"""The adapter seam.

Stages depend on this protocol, never on a concrete source. Adding a new reach or a new
dataset type means adding an adapter, not editing a stage.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

import numpy as np

from flooddepth.grid import CanonicalGrid
from flooddepth.registry import InputSpec


class AdapterError(RuntimeError):
    """Raised when a source cannot satisfy its contract."""


@runtime_checkable
class Adapter(Protocol):
    """One dataset, loaded onto the canonical grid."""

    name: str

    def spec(self) -> InputSpec:
        """The declared contract for this source."""

    def load(self, grid: CanonicalGrid) -> np.ndarray:
        """2-D array on the canonical grid. Fill/nodata must be NaN, never a sentinel."""

    def describe(self) -> dict:
        """Provenance for the run manifest (paths, CRS, checksums, defects)."""


def assert_on_grid(array: np.ndarray, grid: CanonicalGrid, name: str) -> None:
    """Every adapter output must match the canonical grid exactly."""
    if array.shape != grid.shape():
        raise AdapterError(
            f"{name}: shape {array.shape} != canonical {grid.shape()} "
            f"({grid.crs} @ {grid.res} m)")


def sentinel_to_nan(array: np.ndarray, sentinels: tuple[float, ...]) -> np.ndarray:
    """Convert declared fill sentinels to NaN.

    SAR RTC tiles declare no nodata but use -32768 for fill; the 1 m DEM uses -999999.
    Leaving sentinels in place is how fill leaks into depth rasters.
    """
    out = array.astype("float32", copy=True)
    for s in sentinels:
        out[out == s] = np.nan
    out[~np.isfinite(out)] = np.nan
    return out


def sha256(path: Path, chunk: int = 1 << 20) -> str:
    import hashlib
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()
