#!/usr/bin/env python
"""Recover the Hickson->Fargo (seg1) strip that the UTM-15 RTC item covers but the
UTM-14 item does not.

FINDING: the same Sentinel-1 acquisition is delivered as TWO RTC items split by UTM
zone. For every 00:15 UTC ascending pass:
  * UTM-14N item (EPSG:32614): footprint lat ~46.771 .. 48.27/49.27
  * UTM-15N item (EPSG:32615): footprint lat ~45.27 .. 47.16
The UTM-14 item therefore does NOT reach below ~46.771, which is why seg1
(46.660..46.760, the Hickson->Fargo stretch upstream of Fargo) came back as pure fill.
The UTM-15 item covers exactly that area.

So the reach IS covered as a single consistent acquisition time, but it needs BOTH
UTM-zone items mosaicked. This refines the manifest's earlier "rel-orbit 63 ascending is
a single frame" claim: it is a single PASS and single acquisition time, but two
UTM-zone products.

Outputs go to sentinel1/rtc_utm15/ so the two provenance streams stay separable.
"""
import hashlib
import io
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, r"_tools\pylibs")

import numpy as np
import rasterio

from fetch import LOG, UA  # noqa: E402

API = "https://planetarycomputer.microsoft.com/api/data/v1/item"
COLLECTION = "sentinel-1-rtc"
OUT = "sentinel1/rtc_utm15"

# role -> UTM-15N sibling item id (same acquisition, other UTM zone)
ROLES = [
    ("autumn2022_reference", "S1A_IW_GRDH_1SDV_20221109T001511_20221109T001536_045810_057AE0_rtc"),
    ("rise", "S1A_IW_GRDH_1SDV_20230414T001508_20230414T001533_048085_05C7C2_rtc"),
    ("near_crest", "S1A_IW_GRDH_1SDV_20230426T001508_20230426T001533_048260_05CDA0_rtc"),
    ("falling_limb", "S1A_IW_GRDH_1SDV_20230508T001509_20230508_001534_048435_05D37D_rtc"),
    ("post_flood", "S1A_IW_GRDH_1SDV_20230601T001510_20230601T001535_048785_05DDEF_rtc"),
]
# fix the falling_limb typo defensively at runtime if needed
ROLES[3] = ("falling_limb", "S1A_IW_GRDH_1SDV_20230508T001509_20230508T001534_048435_05D37D_rtc")


def log(rec):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def main():
    plan = json.load(open("sentinel1/final_acquisition_plan.json"))
    seg = plan["segments"][0]  # only the gap strip
    bb = seg["bbox_lonlat"]
    w, h = seg["px_20m"]
    os.makedirs(OUT, exist_ok=True)
    results = []
    total = 0
    for role, item in ROLES:
        for band in ("vh", "vv"):
            q = (f"collection={COLLECTION}&item={item}&assets={band}"
                 f"&asset_as_band=true&width={w}&height={h}&return_mask=true")
            url = f"{API}/bbox/{bb[0]},{bb[1]},{bb[2]},{bb[3]}.tif?{q}"
            dest = os.path.join(OUT, f"{role}_{band}_seg1_utm15.tif")
            rec = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                   "url": url, "dest": dest,
                   "note": f"PC RTC UTM15 item {item} {band} seg1 gap fill"}
            t0 = time.time()
            try:
                with urllib.request.urlopen(
                        urllib.request.Request(url, headers={"User-Agent": UA}),
                        timeout=600) as r:
                    data = r.read()
            except Exception as e:
                rec.update(http=0, error=f"{type(e).__name__}: {e}", verdict="FAIL")
                log(rec)
                print(f"  {role} {band}: FAIL {e}")
                continue
            if data[:2] not in (b"II", b"MM"):
                rec.update(bytes=len(data), verdict="FAIL: not TIFF")
                log(rec)
                continue
            with open(dest, "wb") as f:
                f.write(data)
            with rasterio.open(dest) as ds:
                a = ds.read(1)
                FILL = -32768.0
                fill = float(np.mean(a == FILL))
                uniq = int(np.unique(a).size)
            good = fill < 0.99 and uniq > 5
            rec.update(http=200, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                       elapsed=round(time.time() - t0, 1),
                       dest_bytes=os.path.getsize(dest),
                       crs="EPSG:4326", fill_frac=round(fill, 4), uniq=uniq,
                       verdict="ok" if good else "FAIL: mostly fill")
            log(rec)
            if good:
                total += len(data)
            print(f"  {role:<22} {band}: {len(data):,}B fill={100*fill:5.1f}% uniq={uniq}")
            results.append({"role": role, "band": band, "item": item,
                            "bytes": len(data), "fill_frac": fill, "uniq": uniq,
                            "ok": good})
    json.dump({"note": "UTM-15N sibling items used only to fill the Hickson->Fargo gap",
               "seg1_bbox": bb, "results": results, "total_bytes": total},
              open(os.path.join(OUT, "utm15_fill.json"), "w"), indent=1)
    print(f"\nfilled bytes: {total:,}")
    print("wrote sentinel1/rtc_utm15/utm15_fill.json")


if __name__ == "__main__":
    main()
