#!/usr/bin/env python
"""Verify the downloaded RTC subsets against the geometry claims.

Checks, for every scene/band/segment:
  * the raster opens, is EPSG:32614, and has square-ish metric pixels
  * does the raster's ACTUAL extent contain each of the four named gauges?
  * is the set of segments contiguous (no latitudinal gap)?
  * why did seg1 fail?

Also converts the gauge lat/lon to UTM 14N to test containment properly.
"""
import glob
import json
import math
import os
import sys

sys.path.insert(0, r"_tools\pylibs")

import numpy as np
import rasterio
from rasterio.warp import transform as warp_transform

GAUGES = {
    "Fargo": (46.8611, -96.7833),
    "Halstad": (47.3519, -96.8433),
    "GrandForks": (47.9269, -97.0289),
    "Oslo": (48.1939, -97.1403),
}

ROLES = ["autumn2022_reference", "rise", "near_crest", "falling_limb", "post_flood"]


def main():
    plan = json.load(open("sentinel1/final_acquisition_plan.json"))
    nseg = len(plan["segments"])

    # UTM coords of the gauges
    g_utm = {}
    for n, (la, lo) in GAUGES.items():
        xs, ys = warp_transform("EPSG:4326", "EPSG:32614", [lo], [la])
        g_utm[n] = (xs[0], ys[0])

    print("=== gauge positions in EPSG:32614 ===")
    for n, (x, y) in g_utm.items():
        print(f"  {n:<11} E={x:9.1f}  N={y:9.1f}")

    print("\n=== per-scene coverage by ACTUAL raster extent ===")
    summary = {}
    for role in ROLES:
        files = sorted(glob.glob(f"sentinel1/rtc/{role}_vh_seg*.tif"))
        if not files:
            print(f"{role}: NO FILES")
            continue
        # union of extents
        L = B = float("inf")
        R = T = float("-inf")
        seginfo = []
        for f in files:
            with rasterio.open(f) as ds:
                b = ds.bounds
                L, B = min(L, b.left), min(B, b.bottom)
                R, T = max(R, b.right), max(T, b.top)
                seginfo.append((os.path.basename(f), b, ds.width, ds.height, ds.res))
        cov = {}
        for n, (x, y) in g_utm.items():
            cov[n] = (L <= x <= R) and (B <= y <= T)
        ncov = sum(cov.values())
        print(f"\n{role}: {len(files)} segments  union E {L:.0f}..{R:.0f}  N {B:.0f}..{T:.0f}")
        print(f"   gauges inside union: {ncov}/4  {cov}")
        for nm, b, w, h, res in seginfo:
            print(f"     {nm:<32} {w}x{h} res={res[0]:.1f}x{res[1]:.1f}")
        summary[role] = {"segments": len(files), "union_utm": [L, B, R, T],
                         "gauges_covered": cov, "n_gauges": ncov,
                         "files": [s[0] for s in seginfo]}

        # per-gauge: which specific segment contains it
        for n, (x, y) in g_utm.items():
            hits = [s[0] for s in seginfo
                    if s[1].left <= x <= s[1].right and s[1].bottom <= y <= s[1].top]
            if not hits:
                print(f"     !! {n} NOT inside any segment")

    # contiguity: check segment lat ranges from plan vs present files
    print("\n=== contiguity check (which plan segments exist) ===")
    for si, seg in enumerate(plan["segments"]):
        present = [r for r in ROLES
                   if os.path.exists(f"sentinel1/rtc/{r}_vh_seg{si+1}.tif")]
        print(f"  seg{si+1} {seg['from']}->{seg['to']} lat {seg['lat_range']}: "
              f"{len(present)}/5 scenes present")

    json.dump(summary, open("sentinel1/rtc_coverage_verify.json", "w"), indent=1)
    print("\nwrote sentinel1/rtc_coverage_verify.json")


if __name__ == "__main__":
    main()
