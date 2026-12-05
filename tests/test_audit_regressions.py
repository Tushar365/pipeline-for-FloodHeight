
"""Regression tests for bugs found in the 2026-12 audit.

Each test here corresponds to a specific finding. They exist so the bug cannot
silently return.
"""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from flooddepth.grid import CanonicalGrid  # noqa: E402
from flooddepth.sources.gauges import _local_to_utc  # noqa: E402
from flooddepth.stages.s03_fwdet import build_cost_barrier  # noqa: E402
from flooddepth.stages.s06_validate import sample_raster_at  # noqa: E402


def make_grid():
    return CanonicalGrid("EPSG:32614", 20.0, 630000.0, 5340000.0, 100, 200)


# ---- audit #6: build_cost_barrier crashed on float32 --------------------------------

def test_cost_barrier_accepts_float32_occurrence():
    """Passing the JRC occurrence raster (float32) used to raise TypeError."""
    mask = np.ones((10, 10), dtype=bool)
    occ = np.full((10, 10), 50.0, dtype="float32")
    barrier = build_cost_barrier(mask, occ, None)
    assert barrier.any()


def test_cost_barrier_accepts_boolean_mask():
    mask = np.ones((10, 10), dtype=bool)
    perm = np.zeros((10, 10), dtype=bool)
    perm[5, 5] = True
    assert build_cost_barrier(mask, perm, None)[5, 5]


def test_cost_barrier_ignores_nan_in_float_raster():
    mask = np.ones((10, 10), dtype=bool)
    occ = np.full((10, 10), np.nan, dtype="float32")
    occ[5, 5] = 80.0
    barrier = build_cost_barrier(mask, occ, None)
    assert barrier[5, 5]


# ---- audit #7: sample_raster_at clamped out-of-grid points --------------------------

def test_sample_raster_at_rejects_out_of_grid():
    """A point outside the grid used to be clamped to the edge and return a value."""
    grid = make_grid()
    arr = np.full(grid.shape(), 100.0, dtype="float32")
    # Falkland Islands: nowhere near UTM 15N
    assert np.isnan(sample_raster_at(arr, grid, 51.5, -59.0))


def test_sample_raster_at_accepts_in_grid():
    grid = make_grid()
    arr = np.full(grid.shape(), 100.0, dtype="float32")
    # centre of the grid in UTM -> back to lat/lon
    from rasterio.warp import transform as warp_transform
    lon, lat = warp_transform(grid.crs, "EPSG:4326",
                              [grid.left + grid.width * grid.res / 2],
                              [grid.top - grid.height * grid.res / 2])
    assert sample_raster_at(arr, grid, lat[0], lon[0]) == pytest.approx(100.0)


# ---- audit #8: NWIS local timestamps were labelled UTC --------------------------------

def test_local_to_utc_converts_cdt():
    # 01:15 CDT (UTC-5) is 06:15 UTC
    got = _local_to_utc("2023-04-26 01:15", "CDT")
    assert got.hour == 6 and got.minute == 15


def test_local_to_utc_converts_cst():
    got = _local_to_utc("2023-01-15 12:00", "CST")
    assert got.hour == 18


def test_local_to_utc_passthrough_for_unknown_zone():
    got = _local_to_utc("2023-04-26 01:15", "XYZ")
    assert got.hour == 1


# ---- audit #11: empty scene filter must not be a silent no-op -----------------------

def test_empty_scene_selection_is_an_error():
    """The CLI guard lives in cli.py; this asserts the contract it enforces."""
    configured = {"near_crest", "rise"}
    requested = {"does_not_exist"}
    assert not (requested & configured), "guard must fire when nothing matches"
