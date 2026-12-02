"""Tests for the stages added after the initial scaffold."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from flooddepth.stages.s02_watermask import (  # noqa: E402
    NLCD_NEVER_FLOOD, remove_permanent_water, remove_unfloodable_landcover,
)
from flooddepth.stages.s03_fwdet import (  # noqa: E402
    boundary_cells, build_cost_barrier, coastal_filter, compute_wse_edt,
    filter_disconnected,
)
from flooddepth.stages.s05_uncertainty import sigma_depth  # noqa: E402


def test_nlcd_never_flood_is_empty():
    """Developed and barren land DOES flood; removing it fragments real flood maps."""
    assert NLCD_NEVER_FLOOD == ()


def test_remove_permanent_water_drops_persistent_only():
    mask = np.ones((10, 10), dtype=bool)
    occ = np.full((10, 10), 10.0, dtype="float32")
    occ[:, :5] = 90.0
    res = remove_permanent_water(mask, occ, occurrence_pct=50)
    assert res.mask[:, :5].sum() == 0
    assert res.mask[:, 5:].all()
    assert res.stats["occurrence_removed_px"] == 50


def test_remove_permanent_water_without_jrc_is_noop():
    mask = np.ones((5, 5), dtype=bool)
    res = remove_permanent_water(mask, None)
    assert res.mask.all()
    assert "unavailable" in res.stats["occurrence_note"]


def test_remove_unfloodable_drops_only_open_water_when_enabled():
    mask = np.ones((4, 4), dtype=bool)
    nlcd = np.full((4, 4), 82.0)   # crops
    nlcd[0, :] = 11.0              # open water
    nlcd[1, :] = 23.0              # developed medium - must be KEPT
    res = remove_unfloodable_landcover(mask, nlcd, also_open_water=True)
    assert res.mask[0, :].sum() == 0      # water removed
    assert res.mask[1, :].all()           # developed kept
    assert res.mask[2:, :].all()


def test_boundary_cells_is_inner_ring():
    mask = np.zeros((7, 7), dtype=bool)
    mask[2:5, 2:5] = True
    b = boundary_cells(mask)
    assert b[3, 3] == False       # centre is interior
    assert b[2, 2] and b[2, 3]    # edge ring is boundary
    assert b.sum() == 8


def test_compute_wse_edt_recovers_a_flat_surface():
    """A flat water surface over flat terrain must give ~zero depth."""
    dem = np.full((40, 40), 100.0, dtype="float32")
    mask = np.zeros((40, 40), dtype=bool)
    mask[10:30, 10:30] = True
    res = compute_wse_edt(mask, dem, smooth_sigma=1.0)
    assert np.nanmax(np.abs(res.depth)) < 1e-3
    assert res.stats["method"] == "edt"
    assert np.isfinite(res.depth[mask]).all()


def test_compute_wse_edt_depth_is_non_negative():
    rng = np.random.default_rng(0)
    dem = (rng.random((50, 50)) * 5 + 100).astype("float32")
    mask = np.zeros((50, 50), dtype=bool)
    mask[15:35, 15:35] = True
    res = compute_wse_edt(mask, dem, smooth_sigma=1.0)
    finite = res.depth[np.isfinite(res.depth)]
    assert finite.size > 0
    assert finite.min() >= 0.0


def test_compute_wse_edt_empty_mask_returns_nan():
    dem = np.full((20, 20), 100.0, dtype="float32")
    mask = np.zeros((20, 20), dtype=bool)
    res = compute_wse_edt(mask, dem)
    assert res.stats["reason"] == "empty mask"
    assert np.isnan(res.depth).all()


def test_filter_disconnected_drops_small_and_fillless():
    mask = np.zeros((30, 30), dtype=bool)
    mask[5:25, 5:25] = True      # big
    mask[27, 27] = True          # tiny
    dem_valid = np.ones((30, 30), dtype=bool)
    dem_valid[5:25, 5:25] = False   # big one has no DEM
    out, stats = filter_disconnected(mask, dem_valid, min_component_px=5)
    assert out.sum() == 0
    assert stats["dropped_fill"] >= 1
    assert stats["dropped_small"] >= 1


def test_cost_barrier_excludes_near_permanent_water():
    mask = np.ones((10, 10), dtype=bool)
    perm = np.zeros((10, 10), dtype=bool)
    perm[5, 5] = True
    barrier = build_cost_barrier(mask, perm, None)
    assert barrier[5, 5]
    assert barrier[4, 4]     # dilated into the neighbourhood


def test_cost_barrier_excludes_steep_slopes():
    mask = np.ones((10, 10), dtype=bool)
    slope = np.zeros((10, 10), dtype="float32")
    slope[3, 3] = 30.0
    barrier = build_cost_barrier(mask, None, slope, slope_max_deg=10.0)
    assert barrier[3, 3]


def test_coastal_filter_keeps_large_edge_component():
    mask = np.zeros((40, 40), dtype=bool)
    mask[:, :20] = True          # touches edge, very large
    dem_valid = np.ones((40, 40), dtype=bool)
    out, stats = coastal_filter(mask, dem_valid, min_component_px=10)
    assert out.sum() > 0
    assert stats["kept"] == 1


def test_sigma_depth_bands():
    d = np.array([[0.5, 5.0, 20.0, np.nan]], dtype="float32")
    s = sigma_depth(d, shallow_m=0.15, deep_m=0.8, deep_threshold_m=1.0)
    assert s[0, 0] == pytest.approx(0.15)
    assert 0.15 < s[0, 1] < 0.8
    assert s[0, 2] == pytest.approx(0.8)
    assert np.isnan(s[0, 3])
