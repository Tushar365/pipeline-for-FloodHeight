#!/usr/bin/env python
"""Measure the OBSERVED (satellite-mapped) 2023 flood width at each in-reach gauge.

Uses the Copernicus GFM flood-extent rasters (20 m) already acquired, reprojected to
EPSG:4326. This is an empirical cross-check on the DEM "below crest" estimate, which
over-predicts on this extremely flat valley (elevation gradients are ~0.5 m per 10 km).

GFM is a cross-check product, never height truth - we are only using it here to size a
corridor, not to validate anything.
"""
import glob
import json
import math
import sys

sys.path.insert(0, r"_tools\pylibs")

import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling, transform_bounds

GAUGES = {
    "Fargo": (-96.7833, 46.8611),
    "Halstad": (-96.8433, 47.3519),
    "GrandForks": (-97.0289, 47.9269),
    "Oslo": (-97.1403, 48.1939),
}
HALF_M = 10000.0
RES_DEG = 0.0002  # ~20 m


def load_gfm_window(f, lon, lat):
    """Reproject a local GFM window onto a small EPSG:4326 grid."""
    dlon = HALF_M / (111320.0 * math.cos(math.radians(lat)))
    dlat = HALF_M / 111320.0
    left, right = lon - dlon, lon + dlon
    bot, top = lat - dlat, lat + dlat
    w = int(round((right - left) / RES_DEG))
    h = int(round((top - bot) / RES_DEG))
    dst = np.zeros((h, w), dtype="uint8")
    dst_t = rasterio.transform.from_bounds(left, bot, right, top, w, h)
    with rasterio.open(f) as src:
        sb = transform_bounds("EPSG:4326", src.crs, left, bot, right, top, densify_pts=41)
        # source read window
        r0, c0 = src.index(sb[0], sb[3])
        r1, c1 = src.index(sb[2], sb[1])
        r0, r1 = max(0, r0), min(src.height, r1 + 1)
        c0, c1 = max(0, c0), min(src.width, c1 + 1)
        if r1 <= r0 or c1 <= c0:
            return None, None, dst_t
        win = rasterio.windows.Window(c0, r0, c1 - c0, r1 - r0)
        arr = src.read(1, window=win)
        src_t = src.window_transform(win)
        reproject(
            source=arr, destination=dst,
            src_transform=src_t, src_crs=src.crs,
            dst_transform=dst_t, dst_crs="EPSG:4326",
            resampling=Resampling.nearest,
        )
    return dst, (left, bot, right, top), dst_t


def main():
    files = sorted(glob.glob("flood_extent/gfm/*.tif"))
    # the near-crest acquisition and the one 2 days before it
    picks = [f for f in files if "20230426" in f or "20230424" in f]
    print(f"using {len(picks)} GFM scenes: {[f.split('_')[2] for f in picks]}\n")
    out = {}
    for nm, (lon, lat) in GAUGES.items():
        best_ew = 0.0
        best_n = 0
        for f in picks:
            arr, bounds, t = load_gfm_window(f, lon, lat)
            if arr is None:
                continue
            flood = arr == 1  # GFM class 1 = flood
            n = int(flood.sum())
            if n == 0:
                continue
            cols = np.where(flood.any(axis=0))[0]
            # pixel width in metres
            mlon = abs(t.a) * 111320.0 * math.cos(math.radians(lat))
            ew_m = (cols.max() - cols.min() + 1) * mlon
            if ew_m > best_ew:
                best_ew, best_n = ew_m, n
        if best_ew:
            print(f"  {nm:<12} flood class px={best_n:>7,}  E-W extent={best_ew/1000:6.2f} km")
            out[nm] = {"flood_px": best_n, "ew_m": round(best_ew, 1)}
        else:
            print(f"  {nm:<12} no flood class detected in window")
            out[nm] = {"flood_px": 0, "ew_m": 0}

    ews = [v["ew_m"] for v in out.values() if v["ew_m"] > 0]
    if ews:
        mx = max(ews)
        print(f"\nobserved E-W flood width: {min(ews)/1000:.2f} .. {mx/1000:.2f} km")
        print(f"-> half-width needed with 1 km margin: {mx/2000 + 1.0:.1f} km")
        json.dump({"source": "GFM ensemble flood class, 20 m",
                   "gauges": out, "max_ew_m": mx,
                   "suggested_half_width_km": round(mx / 2000 + 1.0, 2)},
                  open("sentinel1/observed_flood_width.json", "w"), indent=1)
        print("wrote sentinel1/observed_flood_width.json")


if __name__ == "__main__":
    main()
