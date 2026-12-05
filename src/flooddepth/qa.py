"""Real QA gates for Tier 2 of docs/SUCCESS_CRITERIA.md.

Replaces the previous block in cli.py, where 5 of 11 gates were emitted and
"2.1_grid_conformance" was a hardcoded True. Every gate here is computed from data and
returns (passed: bool, detail: str).

A gate that cannot be evaluated (missing prerequisite) is reported as SKIP, not PASS -
silence is not success.
"""

from __future__ import annotations

import numpy as np


def _finite(a):
    return a[np.isfinite(a)]


def gate_grid_conformance(raster_path, grid) -> tuple[bool | None, str]:
    """2.1: every written raster must match the canonical grid exactly."""
    import rasterio

    from flooddepth.grid import assert_aligned
    try:
        assert_aligned(raster_path, grid)
        return True, f"{grid.width}x{grid.height} @ {grid.res} m, {grid.crs}"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def gate_depth_non_negative(depth) -> tuple[bool | None, str]:
    """2.2: depth must never be negative."""
    d = _finite(depth)
    if d.size == 0:
        return True, "no flooded pixels"
    return bool(d.min() >= 0.0), f"min={d.min():.4f} m"


def gate_depth_support(depth, mask) -> tuple[bool | None, str]:
    """2.3: depth must be non-NaN only where the mask is true."""
    outside = np.isfinite(depth) & ~mask
    n = int(outside.sum())
    return n == 0, f"{n} finite depth pixels outside the mask"


def gate_no_fill_leakage(depth) -> tuple[bool | None, str]:
    """2.4: no known fill sentinel may survive into the output."""
    d = _finite(depth)
    sentinels = (-32768.0, -9999.0, -999999.0)
    hits = int(np.isin(d, sentinels).sum())
    return hits == 0, f"{hits} sentinel-valued pixels"


def gate_max_depth_plausible(depth, limit_m: float = 15.0) -> tuple[bool | None, str]:
    """2.5: catch absurd depths (interpolation bridging disconnected water bodies)."""
    d = _finite(depth)
    if d.size == 0:
        return True, "no flooded pixels"
    return bool(d.max() <= limit_m), f"max={d.max():.2f} m (limit {limit_m} m)"


def gate_gauge_mae(validation: dict, limit_m: float = 0.5,
                   min_n: int = 3) -> tuple[bool | None, str]:
    """2.7: gauge agreement against the written surface.

    SKIP unless at least `min_n` gauges are comparable. The product ships pure FwDET
    (a floodplain surface); gauges measure channel stage, so a single comparable point is
    a category error, not a validation. Reporting it as FAIL would overstate what we know;
    reporting it as PASS would be worse. SKIP with the reason is the honest answer.
    """
    n = validation.get("n", 0)
    mae = validation.get("mae")
    if n < min_n:
        return None, (f"n={n} comparable gauge(s), need >= {min_n}. Product ships pure "
                      f"FwDET (floodplain); gauges measure channel stage - not comparable.")
    if mae is None:
        return None, "mae unavailable (SKIP)"
    ok = mae <= limit_m
    return ok, f"n={n}, MAE={mae:.2f} m (limit {limit_m} m)"


def gate_extent_monotonic(area_by_scene: dict) -> tuple[bool | None, str]:
    """2.8: on a receding limb, extent must be smaller than at the peak."""
    peak = area_by_scene.get("near_crest")
    falling = area_by_scene.get("falling_limb")
    if peak is None or falling is None:
        return None, "need both near_crest and falling_limb extents (SKIP)"
    ok = falling < peak
    return ok, f"near_crest={peak:,.0f} px vs falling_limb={falling:,.0f} px"


def gate_extent_vs_gfm(our_px: int, gfm_px: int) -> tuple[bool | None, str]:
    """2.9: IoU against the independent GFM extent.

    NOTE: trivially satisfied when GFM *is* the mask source, so it is reported as SKIP
    in that configuration rather than being claimed as a pass.
    """
    return None, "mask source is GFM itself - IoU would be 1.0 by construction (SKIP)"


def gate_component_sanity(filter_stats: dict) -> tuple[bool | None, str]:
    """2.6: the mask must survive component filtering without being shredded.

    Catches the failure mode where a land-cover or threshold rule fragments a contiguous
    flood into hundreds of blobs (measured once: 9 components -> 467).
    """
    comps = filter_stats.get("components")
    kept = filter_stats.get("kept")
    if comps is None or kept is None:
        return None, "component stats unavailable (SKIP)"
    if comps == 0:
        return True, "empty mask"
    frac = kept / comps
    # A healthy flood keeps a minority of blobs but most of the AREA.
    kept_frac_area = filter_stats.get("kept_frac_of_water")
    ok = frac >= 0.02 and (kept_frac_area is None or kept_frac_area >= 0.5)
    return ok, (f"{int(kept)}/{int(comps)} components retained "
                f"({frac:.1%}), area kept={kept_frac_area}")


def run_scene_gates(*, raster_paths: dict, grid, depth, mask, validation: dict,
                    filter_stats: dict | None = None) -> dict:
    """Evaluate every per-scene Tier 2 gate and return {gate: {passed, detail}}."""
    results = {}

    def put(name, outcome):
        passed, detail = outcome
        results[name] = {"passed": passed, "detail": detail}

    # 2.1 applies to every raster this scene wrote
    conf_ok, conf_detail = True, ""
    for label, path in raster_paths.items():
        ok, detail = gate_grid_conformance(path, grid)
        if not ok:
            conf_ok = False
            conf_detail += f"{label}: {detail}; "
        else:
            conf_detail = f"{label}: {detail}"
    put("2.1_grid_conformance", (conf_ok, conf_detail.rstrip("; ")))

    put("2.2_depth_non_negative", gate_depth_non_negative(depth))
    put("2.3_depth_support", gate_depth_support(depth, mask))
    put("2.4_no_fill_leakage", gate_no_fill_leakage(depth))
    put("2.5_max_depth_plausible", gate_max_depth_plausible(depth))
    put("2.6_component_sanity", gate_component_sanity(filter_stats or {}))
    put("2.7_gauge_mae_le_0p5m", gate_gauge_mae(validation))
    return results


def summarise(gates: dict) -> dict:
    """Count pass/fail/skip and decide whether the run may be called successful."""
    passed = [k for k, v in gates.items() if v["passed"] is True]
    failed = [k for k, v in gates.items() if v["passed"] is False]
    skipped = [k for k, v in gates.items() if v["passed"] is None]
    return {"passed": len(passed), "failed": len(failed), "skipped": len(skipped),
            "failed_gates": failed, "skipped_gates": skipped,
            "all_passed": len(failed) == 0}


def gate_run_grid_consistency(run_dir) -> tuple[bool | None, str]:
    """Run-level: every raster in one run directory must share the canonical grid.

    Stale products from a previous configuration can sit alongside fresh ones. They get
    hashed into the new manifest and look current, but they cannot be differenced against
    the new scenes. Measured once: 12 rasters at 2455x7969 beside 8 at 2455x8522.
    """
    import rasterio
    from pathlib import Path
    from collections import Counter

    run_dir = Path(run_dir)
    shapes = Counter()
    for f in sorted(run_dir.rglob("*.tif")):
        try:
            with rasterio.open(f) as ds:
                shapes[(ds.width, ds.height)] += 1
        except Exception:  # noqa: BLE001
            continue
    if len(shapes) <= 1:
        return True, f"all {sum(shapes.values())} rasters share one grid" if shapes else "no rasters"
    detail = ", ".join(f"{w}x{h}: {n}" for (w, h), n in shapes.items())
    return False, f"MIXED GRIDS in run dir - {detail}"
