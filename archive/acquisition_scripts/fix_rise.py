#!/usr/bin/env python
"""Repair the `rise` scene: replace UTM-14N tiles (which stop at ~47.85 lat) with the
UTM-15N sibling of the SAME 2023-04-14 acquisition.

FINDING this repairs: the STAC bbox for the UTM-14N rise item claims lat up to 48.273,
but its VALID data stops at ~47.85. Grand Forks (47.93) and Oslo (48.19) are fill.
The same descending... actually the same ASCENDING rel-orbit-63 acquisition, other UTM
zone (item ..._20230414T001508_20230414T001533_...), covers all four gauges at 0% fill.

Same satellite, same relative orbit, same pass direction, same acquisition seconds -
so this does NOT introduce a geometry change. It only swaps which UTM-zone product the
pixels come from.
"""
import hashlib
import json
import math
import os
import sys
import time
import urllib.request

sys.path.insert(0, r"_tools\pylibs")

import numpy as np
import rasterio

from fetch import LOG, UA  # noqa: E402

API = "https://planetarycomputer.microsoft.com/api/data/v1/item"
OUT = "sentinel1/rtc20m"
ITEM_RISE_ZONEB = "S1A_IW_GRDH_1SDV_20230414T001533_20230414T001552_048085_05C7C2_rtc"
CAP_PX = 1024 * 2048


def log(rec):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def fetch(url, attempts=6):
    last = None
    for i in range(attempts):
        try:
            with urllib.request.urlopen(
                    urllib.request.Request(url, headers={"User-Agent": UA}),
                    timeout=900) as r:
                return r.read()
        except Exception as e:
            last = e
            time.sleep(min(45, 6 * (i + 1)))
    raise last


def main():
    summ = json.load(open("sentinel1/rtc10m_summary.json"))
    segs = summ["segments"]
    print(f"re-pulling 'rise' from UTM-15N sibling {ITEM_RISE_ZONEB}\n")
    total = 0
    for band in ("vh", "vv"):
        for si, s in enumerate(segs):
            bb = s["bbox_lonlat"]
            wpx, hpx = s["px"]
            # split rows to stay under cap
            sr = hpx
            while wpx * sr > CAP_PX:
                sr //= 2
            nsub = int(math.ceil(hpx / sr))
            for k in range(nsub):
                r0 = k * sr
                h = min(sr, hpx - r0)
                if h <= 0:
                    continue
                lat_top = bb[3] - (bb[3] - bb[1]) * (r0 / hpx)
                lat_bot = bb[3] - (bb[3] - bb[1]) * ((r0 + h) / hpx)
                q = (f"collection=sentinel-1-rtc&item={ITEM_RISE_ZONEB}&assets={band}"
                     f"&asset_as_band=true&dst_crs=EPSG:32614&width={wpx}&height={h}")
                url = f"{API}/bbox/{bb[0]},{lat_bot},{bb[2]},{lat_top}.tif?{q}"
                tag = f"rise_{band}_seg{si+1}" + (f"_p{k+1}" if nsub > 1 else "")
                dest = os.path.join(OUT, f"{tag}.tif")
                rec = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                       "url": url, "dest": dest,
                       "note": f"rise repair from UTM15 item {ITEM_RISE_ZONEB}"}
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
                    continue
                with open(dest, "wb") as f:
                    f.write(data)
                with rasterio.open(dest) as ds:
                    a = ds.read(1)
                    fill = float(np.mean(a == -32768.0))
                    uniq = int(np.unique(a).size)
                rec.update(http=200, bytes=len(data),
                           sha256=hashlib.sha256(data).hexdigest(),
                           elapsed=round(time.time() - t0, 1),
                           dest_bytes=os.path.getsize(dest),
                           fill_frac=round(fill, 4), uniq=uniq, verdict="ok")
                log(rec)
                total += len(data)
                print(f"  {tag}: {len(data):,}B fill={100*fill:5.1f}% uniq={uniq}")
    print(f"\nrise repair bytes: {total:,}")
    json.dump({"repaired_role": "rise", "item": ITEM_RISE_ZONEB,
               "reason": "UTM-14N rise item valid data ends ~47.85 lat; misses Grand Forks and Oslo",
               "bytes": total},
              open("sentinel1/rise_repair.json", "w"), indent=1)
    print("wrote sentinel1/rise_repair.json")


if __name__ == "__main__":
    main()
