"""Stage 2: remove permanent water and non-flood land cover from the flood mask.

Two independent removals, both required by METHOD section 2:

  * JRC Global Surface Water occurrence >= threshold. Pixels that are water more than
    half the time are river/lake, not flood.
  * NLCD classes that cannot be inundated (developed, bare rock). Optionally also the
    permanent open-water classes.

Why this needs saying: without it, the "flood" area includes the entire permanent river
network, which inflates extent and puts permanent water into the depth statistics.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class WaterMaskResult:
    mask: np.ndarray
    stats: dict


# NLCD classes that must NOT be removed as "unfloodable".
#
# An earlier version dropped developed classes (21-24) and barren (31) as never-floodable.
# Measured inside a real GFM flood on this reach, that removed ~97,000 developed pixels and
# shattered 9 contiguous flood components into 467. Towns flood; so does bare ground.
# Only permanent open water is removed here, and that is handled by the JRC layer.
NLCD_NEVER_FLOOD: tuple[int, ...] = ()
NLCD_OPEN_WATER = (11,)


def remove_permanent_water(mask: np.ndarray, occurrence: np.ndarray | None, *,
                           occurrence_pct: float = 50.0,
                           seasonality: np.ndarray | None = None,
                           max_months: int | None = None) -> WaterMaskResult:
    """Drop pixels that are persistent water in the JRC record."""
    out = mask.copy()
    stats: dict = {"input_px": int(mask.sum())}

    if occurrence is not None:
        occ = np.isfinite(occurrence)
        permanent = occ & (occurrence >= occurrence_pct)
        removed = int((out & permanent).sum())
        out &= ~permanent
        stats["occurrence_removed_px"] = removed
        stats["occurrence_threshold_pct"] = occurrence_pct
    else:
        stats["occurrence_removed_px"] = 0
        stats["occurrence_note"] = "unavailable: no removal performed"

    if seasonality is not None and max_months is not None:
        sea = np.isfinite(seasonality)
        # seasonality = number of months water was present
        persistent = sea & (seasonality >= max_months)
        removed = int((out & persistent).sum())
        out &= ~persistent
        stats["seasonality_removed_px"] = removed
        stats["seasonality_max_months"] = max_months

    stats["output_px"] = int(out.sum())
    stats["removed_frac"] = round(
        1.0 - out.sum() / max(1, mask.sum()), 4)
    return WaterMaskResult(mask=out, stats=stats)


def remove_unfloodable_landcover(mask: np.ndarray, nlcd: np.ndarray | None, *,
                                 remove_classes: tuple[int, ...] = NLCD_NEVER_FLOOD,
                                 also_open_water: bool = False,
                                 ) -> WaterMaskResult:
    """Drop pixels whose land cover cannot be inundated (or is permanent water)."""
    out = mask.copy()
    stats: dict = {"input_px": int(mask.sum())}
    if nlcd is None:
        stats["removed_px"] = 0
        stats["note"] = "no landcover supplied"
        return WaterMaskResult(mask=out, stats=stats)

    classes = tuple(remove_classes) + (NLCD_OPEN_WATER if also_open_water else ())
    valid = np.isfinite(nlcd)
    as_int = np.zeros(nlcd.shape, dtype="int32")
    as_int[valid] = np.rint(nlcd[valid]).astype("int32")
    drop = valid & np.isin(as_int, classes)
    removed = int((out & drop).sum())
    out &= ~drop
    stats.update({
        "classes_removed": list(classes),
        "removed_px": removed,
        "output_px": int(out.sum()),
        "removed_frac": round(1.0 - out.sum() / max(1, mask.sum()), 4),
    })
    return WaterMaskResult(mask=out, stats=stats)
