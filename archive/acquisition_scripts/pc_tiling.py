#!/usr/bin/env python
"""Determine the tiling needed to get ~10 m SAR pixels over the AOI from PC's titiler.

PC's /api/data/v1/item/bbox endpoint caps output at 1024x2048 px (2,097,152 px).
A single bbox request over the whole AOI therefore returns ~131 m pixels, which is
useless for SAR. Requesting N sub-boxes of <= 2 Mpx each reaches native 10 m.

This script computes that tiling and reports the expected bytes-per-request.
"""
import math

# AOI in WGS84
LON0, LAT0, LON1, LAT1 = -97.60, 46.20, -96.35, 48.60

# Native RTC pixel spacing is ~10 m; in degrees at this latitude:
#   1 deg lat ~= 111,320 m ; 1 deg lon ~= 111,320 * cos(lat) m
LAT_MID = 0.5 * (LAT0 + LAT1)
M_PER_DEG_LAT = 111320.0
M_PER_DEG_LON = 111320.0 * math.cos(math.radians(LAT_MID))
PIX_M = 10.0

CAP = 1024 * 2048  # observed output pixel cap


def main():
    deg_per_pix_lat = PIX_M / M_PER_DEG_LAT
    deg_per_pix_lon = PIX_M / M_PER_DEG_LON
    width_px = (LON1 - LON0) / deg_per_pix_lon
    height_px = (LAT1 - LAT0) / deg_per_pix_lat
    total = width_px * height_px
    print(f"native grid for AOI at {PIX_M:.0f} m:")
    print(f"   {width_px:,.0f} x {height_px:,.0f} px = {total:,.0f} px "
          f"({total/1e6:.2f} Mpx)")
    print(f"   single-request cap: {CAP:,} px -> "
          f"{total/CAP:.1f}x too large")
    print(f"   single-request resolution: "
          f"{math.sqrt((LON1-LON0)*M_PER_DEG_LON*(LAT1-LAT0)*M_PER_DEG_LAT/CAP):.0f} m")

    # tile as nx * ny sub-boxes, each <= CAP
    for ny in range(1, 12):
        for nx in range(1, 12):
            if (width_px / nx) * (height_px / ny) <= CAP:
                print(f"\n   grid {nx} x {ny} = {nx*ny} requests")
                print(f"      each tile ~{(LON1-LON0)/nx:.4f} x {(LAT1-LAT0)/ny:.4f} deg")
                print(f"      each tile ~{width_px/nx:.0f} x {height_px/ny:.0f} px")
                return nx, ny
    return None


if __name__ == "__main__":
    main()
