#!/usr/bin/env python
"""Find which Sentinel-1 acquisitions actually cover the FULL reach (through Oslo).

The rise scene (2023-04-14) turned out to end at ~47.85 deg latitude in real data, so it
misses Grand Forks and Oslo. The STAC bbox claims lat up to 48.27 - but that bbox is the
PRODUCT footprint including fill, not the valid-data extent. This script searches the
rise window and tests each candidate's real valid-data extent at Oslo directly.
"""
import io
import json
import sys
import urllib.request

sys.path.insert(0, r"_tools\pylibs")

import numpy as np
import rasterio

UA = "Mozilla/5.0"
API = "https://planetarycomputer.microsoft.com/api/data/v1/item"
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1/search"

OSLO = (48.1939, -97.1403)
FARGO = (46.8611, -96.7833)
AOI = [-97.60, 46.20, -96.35, 48.60]


def search(start, end):
    body = {"collections": ["sentinel-1-rtc"], "bbox": AOI,
            "datetime": f"{start}/{end}", "limit": 100}
    req = urllib.request.Request(STAC, data=json.dumps(body).encode(),
                                 headers={"User-Agent": UA,
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read()).get("features", [])


def fill_at(item, lat, lon, half=0.02):
    q = (f"collection=sentinel-1-rtc&item={item}&assets=vh"
         f"&asset_as_band=true&width=40&height=40")
    u = f"{API}/bbox/{lon-0.03},{lat-half},{lon+0.03},{lat+half}.tif?{q}"
    try:
        b = urllib.request.urlopen(
            urllib.request.Request(u, headers={"User-Agent": UA}), timeout=180).read()
        with rasterio.open(io.BytesIO(b)) as ds:
            a = ds.read(1)
        return float(np.mean(a == -32768.0)), int(np.unique(a).size)
    except Exception as e:
        return None, str(e)


def main():
    print("Searching 2023-04-08 .. 2023-04-22 for full-reach coverage\n")
    feats = search("2023-04-08T00:00:00Z", "2023-04-22T23:59:59Z")
    print(f"{len(feats)} candidate items\n")
    rows = []
    for f in sorted(feats, key=lambda x: x["properties"]["datetime"]):
        p = f["properties"]
        iid = f["id"]
        # cheap prefilter on STAC bbox north edge
        bbox = f["bbox"]
        if bbox[3] < 48.20:
            north_pref = "bbox<Oslo"
        else:
            north_pref = ""
        fo, uo = fill_at(iid, *OSLO)
        ff, uf = fill_at(iid, *FARGO)
        ok_o = fo is not None and fo < 5.0
        ok_f = ff is not None and ff < 5.0
        full = ok_o and ok_f
        print(f"{p['datetime'][:19]} orbit={p.get('sat:relative_orbit'):>3} "
              f"{str(p.get('sat:orbit_state'))[:4]:<4} {p.get('platform','')[:11]:<11}")
        print(f"    Fargo fill={fo if fo is None else round(fo,1)}%  "
              f"Oslo fill={uo if fo is None else round(uo if isinstance(uo,int) else -1,1)}%"
              f"  FULL-REACH={'YES' if full else 'no'}")
        print(f"    {iid}")
        rows.append({"id": iid, "datetime": p["datetime"],
                     "orbit": p.get("sat:relative_orbit"),
                     "state": p.get("sat:orbit_state"),
                     "platform": p.get("platform"),
                     "fargo_fill": fo, "oslo_fill": uo if isinstance(uo, (int, float)) else None,
                     "full_reach": full})

    full = [r for r in rows if r["full_reach"]]
    print("\n=== acquisitions covering BOTH endpoints (full reach) ===")
    for r in full:
        print(f"  {r['datetime'][:19]} orbit={r['orbit']} {r['state']}")
    if not full:
        print("  NONE in this window")
    json.dump(rows, open("sentinel1/fullreach_candidates_rise_window.json", "w"), indent=1)
    print("\nwrote sentinel1/fullreach_candidates_rise_window.json")


if __name__ == "__main__":
    main()
