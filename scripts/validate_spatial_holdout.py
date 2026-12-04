"""Spatial holdout validation of the FwDET water-surface interpolation.

This is the honest test of whether the satellite method works on an ungauged reach:
block out an entire latitude band of shoreline, rebuild the water surface from the
remaining shoreline only, and predict the held-out band.

Result on this reach (2023-04-26): 6-11 m MAE, versus 0.73 m for plain interpolation
between gauges. See docs/VALIDATION_RESULTS.md section 1, Test C.

    python scripts/validate_spatial_holdout.py
    python scripts/validate_spatial_holdout.py --bands 8 --scene 2023-05-08
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
DATA = REPO.parent
sys.path.insert(0, str(REPO / "src"))

from flooddepth.grid import build_grid, extend_grid, warp_to_grid  # noqa: E402
from flooddepth.sources.dem import DemAdapter, DemConfig  # noqa: E402
from flooddepth.sources.flood_mask import GfmAdapter  # noqa: E402
from flooddepth.stages.s03_fwdet import boundary_cells, filter_disconnected  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--scene", default="2023-04-26T00:15:51Z")
    ap.add_argument("--bands", type=int, default=6)
    ap.add_argument("--min-edge-px", type=int, default=50)
    args = ap.parse_args()

    from scipy import ndimage

    grid = build_grid(sorted((DATA / "sentinel1/rtc20m").glob("*.tif")))
    seg1 = sorted((DATA / "sentinel1/rtc_utm15").glob("*.tif"))
    if seg1:
        grid = extend_grid(grid, seg1)

    dem = DemAdapter(DemConfig(
        primary=DATA / "dem/dem10m/dem10m_redriver_fargo_oslo.tif",
        tiles=[], nodata=-9999.0)).load(grid)

    gm = GfmAdapter(DATA).load(args.scene, grid)
    if gm is None:
        print(f"no GFM coverage for {args.scene}")
        return 1
    mask, _ = filter_disconnected(gm.mask, np.isfinite(dem), min_component_px=50)
    edge = boundary_cells(mask & np.isfinite(dem))

    rows, cols = np.nonzero(edge)
    if rows.size < args.min_edge_px:
        print(f"only {rows.size} edge pixels - nothing to test")
        return 1
    northing = grid.top - (rows + 0.5) * grid.res

    print("=" * 80)
    print("SPATIAL HOLDOUT - can the surface predict a shoreline it has not seen?")
    print("=" * 80)
    print(f"scene          : {args.scene}")
    print(f"flood edge px  : {rows.size:,}")
    print(f"grid           : {grid.width} x {grid.height} @ {grid.res} m")
    print()
    print(f"{'held-out band (UTM N)':>26s} {'n':>8s} {'bias m':>9s} {'MAE m':>9s} {'worst m':>9s}")
    print("-" * 80)

    span = northing.max() - northing.min()
    band_h = span / args.bands
    all_err = []
    for i in range(args.bands):
        lo = northing.min() + i * band_h
        hi = lo + band_h
        held = (northing >= lo) & (northing < hi)
        if held.sum() < args.min_edge_px:
            continue
        train = edge.copy()
        train[rows[held], cols[held]] = False
        if train.sum() < args.min_edge_px:
            continue
        _d, idx = ndimage.distance_transform_edt(~train, return_indices=True)
        pred = dem[idx[0], idx[1]]
        obs = dem[rows[held], cols[held]]
        e = pred[rows[held], cols[held]] - obs
        all_err.append(e)
        print(f"{lo:10.0f}-{hi:10.0f} {int(held.sum()):8,} "
              f"{e.mean():+9.2f} {np.abs(e).mean():9.2f} {np.abs(e).max():9.2f}")

    if not all_err:
        print("\nno band had enough edge pixels to test")
        return 1
    e = np.concatenate(all_err)
    print("-" * 80)
    print(f"{'OVERALL':>26s} {e.size:8,} {e.mean():+9.2f} "
          f"{np.abs(e).mean():9.2f} {np.abs(e).max():9.2f}")
    print()
    print("Compare: plain interpolation between the 6 gauges scores 0.73 m MAE.")
    print("If this number is much larger, the satellite surface does not replace gauges.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
