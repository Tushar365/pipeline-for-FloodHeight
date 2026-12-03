#!/usr/bin/env python
"""Build a continuous ~10 m DEM over the Fargo->Oslo corridor from the USGS 3DEP
seamless elevation ImageServer.

The service is fragile above ~2000x2000 px per export (502/500 above that, measured),
so we tile the corridor into 2000x2000 blocks with retry/backoff and assemble one
common grid.

Grid is the native 1/3 arc-second lattice (EPSG:4326, 1/10800 deg), which is ~10 m at
this latitude - no resampling of the source product is involved.
"""
import io
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, r"_tools\pylibs")

import numpy as np
import rasterio
from rasterio.transform import from_bounds

from fetch import LOG, UA  # noqa: E402

SVC = ("https://elevation.nationalmap.gov/arcgis/rest/services/"
       "3DEPElevation/ImageServer/exportImage")

LON0, LON1 = -97.25, -96.65
LAT0, LAT1 = 46.60, 48.25
BLOCK = 2000
STEP = 1.0 / 10800.0  # 1/3 arc-second
OUT = "dem/dem10m"


def log(rec):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def snap(v):
    return round(v * 10800) / 10800.0


def fetch(url, attempts=5):
    last = None
    for i in range(attempts):
        try:
            with urllib.request.urlopen(
                    urllib.request.Request(url, headers={"User-Agent": UA}),
                    timeout=600) as r:
                return r.read()
        except Exception as e:
            last = e
            time.sleep(min(20, 4 * (i + 1)))
    raise last


def main():
    os.makedirs(OUT, exist_ok=True)
    lon0, lon1 = snap(LON0), snap(LON1)
    lat0, lat1 = snap(LAT0), snap(LAT1)
    ncol = int(round((lon1 - lon0) / STEP))
    nrow = int(round((lat1 - lat0) / STEP))
    print(f"grid: {ncol} x {nrow} = {ncol*nrow/1e6:.1f} Mpx at 1/3 arc-sec (~10 m)")
    print(f"  lon {lon0:.6f}..{lon1:.6f}   lat {lat0:.6f}..{lat1:.6f}")

    nbx = math.ceil(ncol / BLOCK)
    nby = math.ceil(nrow / BLOCK)
    print(f"  {nbx} x {nby} = {nbx*nby} blocks of <= {BLOCK}x{BLOCK} px\n")

    out = np.full((nrow, ncol), np.nan, dtype="float32")
    transferred = 0
    ok_blocks = 0
    for by in range(nby):
        for bx in range(nbx):
            r0 = by * BLOCK
            c0 = bx * BLOCK
            h = min(BLOCK, nrow - r0)
            w = min(BLOCK, ncol - c0)
            # grid row 0 = north
            top = lat1 - r0 * STEP
            bot = lat1 - (r0 + h) * STEP
            left = lon0 + c0 * STEP
            right = lon0 + (c0 + w) * STEP
            p = {"f": "image", "bbox": f"{left},{bot},{right},{top}",
                 "bboxSR": "4326", "imageSR": "4326", "size": f"{w},{h}",
                 "format": "tiff", "pixelType": "F32", "noData": "-999999",
                 "interpolation": "RSP_BilinearInterpolation"}
            url = SVC + "?" + urllib.parse.urlencode(p)
            tag = f"blk_y{by:02d}_x{bx:02d}"
            dest = os.path.join(OUT, f"{tag}.tif")
            rec = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                   "url": url, "dest": dest, "note": f"3DEP seamless DEM block {tag}"}
            t0 = time.time()
            try:
                data = fetch(url)
            except Exception as e:
                rec.update(http=0, error=f"{type(e).__name__}: {e}", verdict="FAIL")
                log(rec)
                print(f"  {tag}: FAIL {e}")
                continue
            if data[:2] not in (b"II", b"MM"):
                rec.update(bytes=len(data), verdict="FAIL: not TIFF")
                log(rec)
                print(f"  {tag}: FAIL not TIFF")
                continue
            with open(dest, "wb") as f:
                f.write(data)
            with rasterio.open(dest) as ds:
                a = ds.read(1)
            if a.shape != (h, w):
                # trim/pad defensively
                a = a[:h, :w]
                if a.shape != (h, w):
                    rec.update(bytes=len(data), verdict=f"FAIL shape {a.shape}")
                    log(rec)
                    print(f"  {tag}: FAIL shape {a.shape} != {(h,w)}")
                    continue
            a = np.where(a <= -9999, np.nan, a)
            out[r0:r0+h, c0:c0+w] = a
            transferred += len(data)
            ok_blocks += 1
            rec.update(http=200, bytes=len(data), dest_bytes=os.path.getsize(dest),
                       elapsed=round(time.time()-t0, 1), verdict="ok",
                       block=[by, bx], valid_frac=round(float(np.mean(np.isfinite(a))), 4))
            log(rec)
            print(f"  {tag}: {len(data):,}B valid={100*np.mean(np.isfinite(a)):5.1f}%")

    mosaic = os.path.join(OUT, "dem10m_redriver_fargo_oslo.tif")
    transform = from_bounds(lon0, lat0, lon1, lat1, ncol, nrow)
    prof = {"driver": "GTiff", "height": nrow, "width": ncol, "count": 1,
            "dtype": "float32", "crs": "EPSG:4326", "transform": transform,
            "nodata": -9999.0, "compress": "deflate", "tiled": True,
            "blockxsize": 256, "blockysize": 256}
    valid = np.isfinite(out)
    with rasterio.open(mosaic, "w", **prof) as dst:
        dst.write(np.where(valid, out, -9999.0).astype("float32"), 1)
    msz = os.path.getsize(mosaic)
    vf = float(valid.mean())
    emin = float(np.nanmin(out)) if valid.any() else float("nan")
    emax = float(np.nanmax(out)) if valid.any() else float("nan")
    print(f"\nmosaic: {mosaic}")
    print(f"  {ncol} x {nrow} px  {msz:,} bytes ({msz/1e6:.2f} MB)")
    print(f"  blocks OK: {ok_blocks}/{nbx*nby}")
    print(f"  valid cells: {100*vf:.2f}%")
    print(f"  elevation: {emin:.2f} .. {emax:.2f} m")
    print(f"  bytes transferred: {transferred:,}")

    json.dump({"source": SVC, "product": "3DEP seamless elevation (1/3 arc-second)",
               "grid": [ncol, nrow], "step_deg": STEP,
               "lon": [lon0, lon1], "lat": [lat0, lat1],
               "block_px": BLOCK, "blocks_expected": nbx*nby, "blocks_ok": ok_blocks,
               "mosaic_bytes": msz, "transferred_bytes": transferred,
               "valid_frac": round(vf, 4), "elev_min": emin, "elev_max": emax,
               "datum_asserted": "NAVD88 (3DEP product definition)",
               "datum_in_file_metadata": False},
              open(os.path.join(OUT, "dem10m_build.json"), "w"), indent=1)
    print("wrote dem/dem10m/dem10m_build.json")


if __name__ == "__main__":
    main()
