#!/usr/bin/env python
"""Produce a corridor-clipped 10 m DEM from the full continuous mosaic.

WHY: the full mosaic covers the AOI envelope (45 km x 184 km = 8,280 km2), most of
which is not the river corridor. That is 115.5 Mpx / 286 MB. The brief expected
30-100 MB because it assumed a ~10 km wide corridor. Both are useful:
  * dem10m_redriver_fargo_oslo.tif  - continuous envelope, no gaps (primary coverage proof)
  * dem10m_redriver_corridor.tif    - the corridor only, the practical working DEM

The corridor is the same +-5 km segmentation used for the SAR tiles, so DEM and SAR
share a footprint and line up for later work.
"""
import json
import math
import os
import sys

sys.path.insert(0, r"_tools\pylibs")

import numpy as np
import rasterio
from rasterio.windows import from_bounds

SRC = "dem/dem10m/dem10m_redriver_fargo_oslo.tif"
OUT = "dem/dem10m/dem10m_redriver_corridor.tif"
HALF_WIDTH_KM = 5.0
LAT_M_PER_DEG = 111320.0


def m_per_deg_lon(lat):
    return 111320.0 * math.cos(math.radians(lat))


def main():
    plan = json.load(open("sentinel1/final_acquisition_plan.json"))
    segs = plan["segments"]

    with rasterio.open(SRC) as src:
        A = src.read(1)
        prof = src.profile.copy()
        T = src.transform
        H, W = A.shape

        # build a boolean corridor mask by rasterising each segment's bbox
        keep = np.zeros((H, W), dtype=bool)
        for s in segs:
            bb = s["bbox_lonlat"]
            lon0, lat0, lon1, lat1 = bb[0], bb[1], bb[2], bb[3]
            c0, r0 = ~T * (lon0, lat1)
            c1, r1 = ~T * (lon1, lat0)
            c0, c1 = sorted((int(c0), int(c1)))
            r0, r1 = sorted((int(r0), int(r1)))
            c0 = max(0, c0); r0 = max(0, r0)
            c1 = min(W, c1); r1 = min(H, r1)
            keep[r0:r1, c0:c1] = True

        out = np.where(keep, A, -9999.0).astype("float32")
        prof.update(compress="deflate", tiled=True, blockxsize=256,
                    blockysize=256, nodata=-9999.0)
        with rasterio.open(OUT, "w", **prof) as dst:
            dst.write(out, 1)

        valid = keep & (A > -9999)
        npx = int(valid.sum())
        sz = os.path.getsize(OUT)
        full_sz = os.path.getsize(SRC)
        vals = A[valid]
        print(f"corridor pixels: {npx:,} of {H*W:,} ({100*npx/(H*W):.1f}%)")
        print(f"corridor DEM: {sz:,} bytes ({sz/1e6:.1f} MB)")
        print(f"full envelope: {full_sz:,} bytes ({full_sz/1e6:.1f} MB)")
        print(f"elevation range in corridor: {vals.min():.2f} .. {vals.max():.2f} m")

        # contiguity: does the corridor still reach every gauge?
        GAUGES = {"Fargo": (-96.7833, 46.8611), "Halstad": (-96.8433, 47.3519),
                  "GrandForks": (-97.0289, 47.9269), "Oslo": (-97.1403, 48.1939)}
        print("\ngauge coverage in corridor DEM:")
        ok_all = True
        for nm, (lon, lat) in GAUGES.items():
            c, r = ~T * (lon, lat)
            c, r = int(c), int(r)
            ok = 0 <= r < H and 0 <= c < W and valid[r, c]
            ok_all &= bool(ok)
            v = A[r, c] if 0 <= r < H and 0 <= c < W else float("nan")
            print(f"  {nm:<11} valid={bool(ok)}  DEM={v:.2f} m")
        print(f"\ncorridor covers all four gauges: {ok_all}")

        json.dump({"source_mosaic": SRC, "corridor": OUT,
                   "half_width_km": HALF_WIDTH_KM,
                   "corridor_px": npx, "corridor_bytes": sz,
                   "envelope_bytes": full_sz,
                   "elev_min": float(vals.min()), "elev_max": float(vals.max()),
                   "covers_all_gauges": ok_all},
                  open("dem/dem10m/dem10m_corridor.json", "w"), indent=1)
        print("wrote dem/dem10m/dem10m_corridor.json")


if __name__ == "__main__":
    main()
