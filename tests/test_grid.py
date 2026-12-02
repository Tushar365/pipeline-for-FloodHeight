import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from flooddepth.grid import CanonicalGrid, _ceil_to, _floor_to  # noqa: E402
from flooddepth.sources.base import sentinel_to_nan  # noqa: E402


def make_grid():
    return CanonicalGrid("EPSG:32614", 20.0, 630000.0, 5340000.0, 100, 200)


def test_grid_bounds_and_shape():
    g = make_grid()
    assert g.shape() == (200, 100)
    left, bottom, right, top = g.bounds
    assert (left, top) == (630000.0, 5340000.0)
    assert right == 632000.0
    assert bottom == 5336000.0


def test_grid_transform_is_negative_y():
    g = make_grid()
    t = g.transform()
    assert t.a == 20.0 and t.e == -20.0
    assert t.c == 630000.0 and t.f == 5340000.0


@pytest.mark.parametrize("value,step,want", [
    (630012.3, 20.0, 630000.0),
    (630000.0, 20.0, 630000.0),
    (-1.0, 20.0, -20.0),
])
def test_floor_to(value, step, want):
    assert _floor_to(value, step) == want


@pytest.mark.parametrize("value,step,want", [
    (5300012.3, 20.0, 5300020.0),
    (5300000.0, 20.0, 5300000.0),
])
def test_ceil_to(value, step, want):
    assert _ceil_to(value, step) == want


def test_sentinel_to_nan_converts_all_known_fill_values():
    arr = np.array([[-32768.0, -9999.0, -999999.0, 12.5]], dtype="float32")
    out = sentinel_to_nan(arr, (-32768.0, -9999.0, -999999.0))
    assert np.isnan(out[0, 0]) and np.isnan(out[0, 1]) and np.isnan(out[0, 2])
    assert out[0, 3] == pytest.approx(12.5)


def test_sentinel_to_nan_does_not_mutate_input():
    arr = np.array([[-32768.0]], dtype="float32")
    sentinel_to_nan(arr, (-32768.0,))
    assert arr[0, 0] == -32768.0


def test_negative_backscatter_is_not_treated_as_fill():
    """RTC values are linear gamma-0 and legitimately small; only exact sentinels are fill."""
    arr = np.array([[0.0035, 0.0004, 1e-9]], dtype="float32")
    out = sentinel_to_nan(arr, (-32768.0,))
    assert np.isfinite(out).all()


def test_degrees_to_metres_is_rejected_by_shape_guard():
    from flooddepth.sources.base import AdapterError, assert_on_grid
    g = make_grid()
    with pytest.raises(AdapterError):
        assert_on_grid(np.zeros((10, 10), dtype="float32"), g, "bad")
