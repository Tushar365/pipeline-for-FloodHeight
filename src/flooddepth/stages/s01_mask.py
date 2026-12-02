"""Stage 1: flood mask from SAR backscatter."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class MaskResult:
    mask: np.ndarray          # bool, True = flood
    valid: np.ndarray         # bool, True = usable input
    stats: dict


def linear_to_db(arr: np.ndarray) -> np.ndarray:
    """RTC gamma-0 is linear power; thresholds are specified in dB."""
    out = np.full_like(arr, np.nan, dtype="float32")
    ok = np.isfinite(arr) & (arr > 0)
    out[ok] = 10.0 * np.log10(arr[ok])
    return out


def build_mask(vv: np.ndarray, vh: np.ndarray, *,
               vh_threshold_db: float, vv_threshold_db: float,
               speckle_disk_px: int = 1) -> MaskResult:
    """Threshold VH, using VV as a validity and agreement check.

    Both polarisations must be finite: the -32768 fill in the RTC tiles is converted to
    NaN upstream, so a pixel is usable only where both bands exist. Requiring both keeps
    the 'rise' scene's northern fill from being classified as water.
    """
    from scipy import ndimage

    vv_db = linear_to_db(vv)
    vh_db = linear_to_db(vh)

    valid = np.isfinite(vv_db) & np.isfinite(vh_db)
    water = valid & (vh_db < vh_threshold_db)

    if speckle_disk_px > 0:
        water = ndimage.binary_opening(water, structure=_disk(speckle_disk_px))

    vv_water = valid & (vv_db < vv_threshold_db)
    agree = float((water & vv_water).sum() / max(1, int(water.sum())))

    stats = {
        "valid_frac": round(float(valid.mean()), 5),
        "water_frac": round(float(water.mean()), 5),
        "water_px": int(water.sum()),
        "vv_agreement": round(agree, 4),
        "vh_threshold_db": vh_threshold_db,
    }
    return MaskResult(mask=water, valid=valid, stats=stats)


def _disk(radius: int) -> np.ndarray:
    y, x = np.ogrid[-radius:radius + 1, -radius:radius + 1]
    return (x * x + y * y) <= radius * radius
