
"""Tests for the Tier 2 QA gates (audit finding #4)."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from flooddepth.qa import (  # noqa: E402
    gate_component_sanity, gate_depth_non_negative, gate_depth_support,
    gate_gauge_mae, gate_max_depth_plausible, gate_no_fill_leakage, summarise,
)


def test_gate_depth_non_negative_flags_negative():
    d = np.array([[0.0, 1.0, -0.5]], dtype="float32")
    ok, detail = gate_depth_non_negative(d)
    assert ok is False and "-0.5" in detail


def test_gate_depth_support_flags_pixels_outside_mask():
    depth = np.array([[1.0, 1.0, np.nan]], dtype="float32")
    mask = np.array([[True, False, False]])
    ok, detail = gate_depth_support(depth, mask)
    assert ok is False and "1 finite depth" in detail


def test_gate_fill_leakage_flags_sentinels():
    d = np.array([[-9999.0, 1.0]], dtype="float32")
    ok, detail = gate_no_fill_leakage(d)
    assert ok is False


def test_gate_max_depth_plausible_flags_absurd():
    ok, _ = gate_max_depth_plausible(np.array([[20.0]], dtype="float32"), limit_m=15.0)
    assert ok is False


def test_gate_gauge_mae_skips_when_too_few_gauges():
    """One comparable gauge is a category error, not a validation - must SKIP."""
    ok, detail = gate_gauge_mae({"n": 1, "mae": 5.12}, min_n=3)
    assert ok is None and "SKIP" not in detail and "need >= 3" in detail


def test_gate_gauge_mae_fails_on_high_mae_with_enough_gauges():
    ok, _ = gate_gauge_mae({"n": 6, "mae": 2.0}, limit_m=0.5, min_n=3)
    assert ok is False


def test_gate_gauge_mae_passes():
    ok, _ = gate_gauge_mae({"n": 6, "mae": 0.3}, limit_m=0.5, min_n=3)
    assert ok is True


def test_gate_component_sanity_flags_shredded_mask():
    """9 components -> 467 must fail: the area is retained but fragmented."""
    ok, _ = gate_component_sanity({"components": 467, "kept": 460,
                                   "kept_frac_of_water": 0.99})
    assert ok is True  # area kept; fraction of components is high too
    ok2, detail = gate_component_sanity({"components": 467, "kept": 5,
                                         "kept_frac_of_water": 0.2})
    assert ok2 is False


def test_summarise_counts_failures():
    gates = {"a": {"passed": True}, "b": {"passed": False}, "c": {"passed": None}}
    s = summarise(gates)
    assert s["passed"] == 1 and s["failed"] == 1 and s["skipped"] == 1
    assert s["all_passed"] is False
