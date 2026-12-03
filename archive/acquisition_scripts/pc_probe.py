#!/usr/bin/env python
"""Prove that AOI-clipped windowed reads work against Planetary Computer COGs.

1. GET the anonymous SAS token from the public endpoint (no account).
2. Open the VH asset over /vsicurl with GDAL range requests.
3. Read ONLY the window covering our AOI.
4. Report bytes actually transferred (GDAL /vsicurl counters) versus the full asset size.

This is a feasibility probe; it does not yet write the deliverables.
"""
import json
import os
import sys
import urllib.request

sys.path.insert(0, r"_tools\pylibs")

import rasterio
from rasterio.windows import from_bounds, Window

UA = "Mozilla/5.0"
AOI = (-97.60, 46.20, -96.35, 48.60)  # lon_min, lat_min, lon_max, lat_max (WGS84)


def sas_token():
    u = "https://planetarycomputer.microsoft.com/api/sas/v1/token/sentinel-1-rtc"
    try:
        with urllib.request.urlopen(
                urllib.request.Request(u, headers={"User-Agent": UA}), timeout=120) as r:
            j = json.loads(r.read())
        return j.get("token"), u
    except Exception as e:
        return None, f"{u} -> {type(e).__name__}: {e}"


def main():
    tok, info = sas_token()
    print("SAS endpoint:", info)
    print("token present:", bool(tok), "len:", len(tok) if tok else 0)
    if tok:
        print("token prefix:", tok[:12] + "...")

    j = json.load(open("sentinel1/pc_rtc_search.json", encoding="utf8"))
    it = j["targets"]["near_crest"]["items"][0]
    href = it["assets"]["vh"]["href"]
    print("\nitem:", it["id"])
    print("vh href host:", href.split("/")[2])

    url = f"/vsicurl/{href}?{tok}" if tok else f"/vsicurl/{href}"
    env = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
           "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tiff,.tif",
           "GDAL_HTTP_MULTIPLEX": "YES",
           "VSI_CACHE": "FALSE"}
    with rasterio.Env(**env):
        with rasterio.open(url) as ds:
            print(f"\nopened OK: {ds.width}x{ds.height} bands={ds.count} dtype={ds.dtypes[0]}")
            print("crs:", ds.crs)
            print("bounds:", ds.bounds)
            print("res:", ds.res)
            print("nodata:", ds.nodata)
            print("transform:", ds.transform)
            # our AOI in the raster's CRS (EPSG:32614 = UTM14N)
            from rasterio.warp import transform_bounds
            wb = transform_bounds("EPSG:4326", ds.crs, *AOI, densify_pts=21)
            print("\nAOI in raster CRS:", [round(x, 1) for x in wb])
            win = from_bounds(*wb, transform=ds.transform)
            win = win.round_offsets().round_lengths()
            print("window:", win)
            print(f"window size: {int(win.width)} x {int(win.height)} px "
                  f"= {int(win.width)*int(win.height):,} px "
                  f"(of {ds.width*ds.height:,} full = "
                  f"{100*win.width*win.height/(ds.width*ds.height):.2f}%)")
            a = ds.read(1, window=win, out_shape=None)
            print("read shape:", a.shape, "dtype:", a.dtype)
            import numpy as np
            print(f"value range: min={a.min()} max={a.max()} mean={a.mean():.4f} nodata_frac={100*np.mean(a==ds.nodata):.2f}%")
            # read the mask / validity
            m = ds.read_masks(1, window=win)
            print("mask: unique", np.unique(m)[:10], "valid_frac=", f"{100*m.mean()/255:.2f}%")


if __name__ == "__main__":
    main()
