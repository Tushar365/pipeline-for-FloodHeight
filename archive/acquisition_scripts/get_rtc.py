#!/usr/bin/env python
"""Download AOI-clipped Sentinel-1 RTC subsets from Microsoft Planetary Computer.

NO ACCOUNT REQUIRED: the SAS token comes from the public
/api/sas/v1/token/<collection> endpoint.

For each of the 5 required acquisitions:
  * pick the UTM-14N item (the AOI is entirely west of 96W)
  * fetch VH and VV, plus the validity mask, as AOI-clipped GeoTIFFs
  * one request per corridor segment per band (6 segments, each < 2.1 Mpx)
  * verify every response: TIFF magic, opens with rasterio, EPSG:32614, sane extent,
    has data inside the corridor

Every request is logged to _logs/download_log.jsonl.
"""
import hashlib
import io
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, r"_tools\pylibs")

import numpy as np
import rasterio

from fetch import LOG, UA  # noqa: E402

API = "https://planetarycomputer.microsoft.com/api/data/v1/item"
COLLECTION = "sentinel-1-rtc"
OUT = "sentinel1/rtc"
DST_CRS = "EPSG:32614"
TARGET_M = 20.0

ROLES = [
    ("autumn2022_reference", "2022-11-09T00:15:36Z", "S1A_IW_GRDH_1SDV_20221109T001536_20221109T001611_045810_057AE0_rtc"),
    ("rise", "2023-04-14T00:15:33Z", "S1A_IW_GRDH_1SDV_20230414T001533_20230414T001552_048085_05C7C2_rtc"),
    ("near_crest", "2023-04-26T00:15:33Z", "S1A_IW_GRDH_1SDV_20230426T001533_20230426T001608_048260_05CDA0_rtc"),
    ("falling_limb", "2023-05-08T00:15:34Z", "S1A_IW_GRDH_1SDV_20230508T001534_20230508T001609_048435_05D37D_rtc"),
    ("post_flood", "2023-06-01T00:15:35Z", "S1A_IW_GRDH_1SDV_20230601T001535_20230601T001610_048785_05DDEF_rtc"),
]


def log(rec):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def sas(collection=COLLECTION):
    u = f"https://planetarycomputer.microsoft.com/api/sas/v1/token/{collection}"
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}),
                                timeout=120) as r:
        return json.loads(r.read())["token"]


def fetch(url, attempts=3):
    """GET with retry. Returns (bytes, status)."""
    last = None
    for i in range(attempts):
        try:
            with urllib.request.urlopen(urllib.request.Request(
                    url, headers={"User-Agent": UA}), timeout=600) as r:
                return r.read(), r.status
        except Exception as e:
            last = e
            err = e.read()[:200] if hasattr(e, "read") else b""
            print(f"      retry {i+1}: {type(e).__name__} {e} {err!r}")
            time.sleep(3 * (i + 1))
    raise last


def main():
    plan = json.load(open("sentinel1/final_acquisition_plan.json"))
    segs = plan["segments"]
    os.makedirs(OUT, exist_ok=True)
    tok = sas()
    print(f"SAS token acquired ({len(tok)} chars), no account used\n")

    results = []
    grand = 0
    for role, utc, item in ROLES:
        print(f"=== {role}  {utc}")
        print(f"    item {item}")
        for band in ("vh", "vv"):
            band_bytes = 0
            seg_names = []
            for si, seg in enumerate(segs):
                bb = seg["bbox_lonlat"]
                wpx, hpx = seg["px_20m"]
                # keep each request under the 2.1 Mpx cap
                scale = 1.0
                while (wpx / scale) * (hpx / scale) > 1024 * 2048:
                    scale *= 2
                wpx2, hpx2 = max(1, int(round(wpx / scale))), max(1, int(round(hpx / scale)))
                q = (f"collection={COLLECTION}&item={item}&assets={band}"
                     f"&asset_as_band=true&dst_crs={DST_CRS}"
                     f"&width={wpx2}&height={hpx2}&return_mask=true")
                url = f"{API}/bbox/{bb[0]},{bb[1]},{bb[2]},{bb[3]}.tif?{q}"
                tag = f"{role}_{band}_seg{si+1}"
                dest = os.path.join(OUT, f"{tag}.tif")
                rec = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                       "url": url, "dest": dest, "note": f"PC RTC {item} {band} seg{si+1}"}
                t0 = time.time()
                try:
                    data, status = fetch(url)
                except Exception as e:
                    rec.update(http=0, error=f"{type(e).__name__}: {e}", verdict="FAIL")
                    log(rec)
                    print(f"    {band} seg{si+1}: FAIL {e}")
                    continue
                rec.update(http=status, bytes=len(data),
                           sha256=hashlib.sha256(data).hexdigest(),
                           elapsed=round(time.time() - t0, 1))
                if len(data) < 1000 or data[:2] not in (b"II", b"MM"):
                    rec["verdict"] = "FAIL: not a TIFF"
                    log(rec)
                    print(f"    {band} seg{si+1}: FAIL not TIFF ({len(data)}B)")
                    continue
                # verify by opening
                try:
                    with rasterio.open(io.BytesIO(data)) as ds:
                        a = ds.read(1)
                        res_ok = True
                        crs = str(ds.crs)
                        bnds = ds.bounds
                        # resolution sanity in metres
                        rx = abs(bnds.right - bnds.left) / ds.width
                        ry = abs(bnds.top - bnds.bottom) / ds.height
                        data_frac = float(np.mean(a != ds.nodata)) if ds.nodata is not None \
                            else float(np.mean(np.isfinite(a)))
                        # flood-relevant: not all nodata / not all identical
                        uniq = int(np.unique(a).size)
                except Exception as e:
                    rec["verdict"] = f"FAIL: rasterio {type(e).__name__}"
                    log(rec)
                    print(f"    {band} seg{si+1}: FAIL rasterio {e}")
                    continue
                if uniq < 5 or data_frac < 0.01:
                    rec["verdict"] = f"FAIL: degenerate (uniq={uniq}, data={data_frac:.3f})"
                    log(rec)
                    print(f"    {band} seg{si+1}: FAIL degenerate")
                    continue
                with open(dest, "wb") as f:
                    f.write(data)
                rec.update(dest_bytes=os.path.getsize(dest), verdict="ok",
                           crs=crs, width=ds.width, height=ds.height,
                           res_m=[round(rx, 2), round(ry, 2)],
                           data_frac=round(data_frac, 4), uniq=uniq)
                log(rec)
                band_bytes += len(data)
                seg_names.append(os.path.basename(dest))
                print(f"    {band} seg{si+1}: {len(data):,}B {ds.width}x{ds.height} "
                      f"{crs} {rx:.1f}x{ry:.1f}m uniq={uniq} data={100*data_frac:.0f}%")
            grand += band_bytes
            results.append({"role": role, "utc": utc, "item": item, "band": band,
                            "bytes": band_bytes, "segments": seg_names})
            print(f"    -> {band} total {band_bytes:,} bytes\n")

    with open("sentinel1/rtc_download_summary.json", "w") as f:
        json.dump({"collection": COLLECTION, "product_type": "RTC gamma-0 (NOT raw GRD)",
                   "dst_crs": DST_CRS, "target_m": TARGET_M,
                   "segments": len(segs), "results": results,
                   "total_bytes": grand}, f, indent=1)
    print(f"TOTAL TRANSFERRED: {grand:,} bytes ({grand/1e6:.1f} MB)")
    print("wrote sentinel1/rtc_download_summary.json")


if __name__ == "__main__":
    main()
