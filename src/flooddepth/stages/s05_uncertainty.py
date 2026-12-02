"""Stage 5: depth-dependent uncertainty."""

from __future__ import annotations

import numpy as np


def sigma_depth(depth: np.ndarray, *, shallow_m: float = 0.15,
                deep_m: float = 0.80, deep_threshold_m: float = 1.0) -> np.ndarray:
    """Linear ramp from shallow to deep uncertainty, constant above the ramp.

    A single MAE is deliberately not produced: the error structure is depth-dependent, and
    reporting one number across floodplain and channel would overstate the former and
    understate the latter.
    """
    d = np.asarray(depth, dtype="float32")
    out = np.full(d.shape, np.nan, dtype="float32")
    finite = np.isfinite(d)

    shallow = finite & (d < deep_threshold_m)
    out[shallow] = shallow_m

    # ramp: shallow_m at threshold -> deep_m at 10 m
    ramp_top = 10.0
    ramp = finite & (d >= deep_threshold_m) & (d < ramp_top)
    if ramp.any():
        span = max(1e-6, ramp_top - deep_threshold_m)
        out[ramp] = shallow_m + (deep_m - shallow_m) * (d[ramp] - deep_threshold_m) / span

    deep = finite & (d >= ramp_top)
    out[deep] = deep_m
    return out
