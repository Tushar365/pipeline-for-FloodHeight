#!/usr/bin/env python
"""Authoritative per-scene, per-gauge valid-data check.

The STAC bbox is the PRODUCT footprint including fill. The real valid-data extent is
smaller and varies by scene. This probes the actual raster at each named gauge, for
every scene, and records whether real backscatter is present.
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

SCENES = [
    ("autumn2022_reference", "2022-11-09T00:15:53.914Z",
     "S1A_IW_GRDH_1SDV_20221109T001536_20221109T001611_045810_057AE0_rtc"),
    ("rise", "2023-04-14T00:15:42.778Z",
     "S1A_IW_GRDH_1SDV_20230414T001533_20230414T001552_048085_05C7C2_rtc"),
    ("near_crest", "2023-04-26T00:15:51.296Z",
     "S1A_IW_GRDH_1SDV_20230426T001533_20230426T001608_048260_05CDA0_rtc"),
    ("falling_limb", "2023-05-08T00:15:52.030Z",
     "S1A_IW_GRDH_1SDV_20230508T001534_20230508T001609_048435_05D37D_rtc"),
    ("post_flood", "2023-06-01T00:15:53.166Z",
     "S1A_IW_GRDH_1SDV_20230601T001535_20230601T001610_048785_05DDEF_rtc"),
]
GAUGES = [
    ("Fargo", 46.8611, -96.7833),
    ("Halstad", 47.3519, -96.8433),
    ("Thompson", 47.7589, -96.9436),
    ("GrandForks", 47.9269, -97.0289),
    ("Oslo", 48.1939, -97.1403),
]


def probe(item, lat, lon, d=0.010):
    q = (f"collection=sentinel-1-rtc&item={item}&assets=vh"
         f"&asset_as_band=true&width=16&height=16")
    u = f"{API}/bbox/{lon-d},{lat-d},{lon+d},{lat+d}.tif?{q}"
    try:
        b = urllib.request.urlopen(
            urllib.request.Request(u, headers={"User-Agent": UA}), timeout=180).read()
        with rasterio.open(io.BytesIO(b)) as ds:
            a = ds.read(1)
        return float(np.mean(a == -32768.0)), int(np.unique(a).size)
    except Exception as e:
        return None, f"{type(e).__name__}"


def main():
    out = {}
    hdr = f"{'scene':<24}{'UTC':<25}" + "".join(f"{g[0]:>12}" for g in GAUGES)
    print(hdr)
    print("-" * len(hdr))
    for role, utc, item in SCENES:
        row = f"{role:<24}{utc[:19]:<25}"
        rec = {}
        for gname, lat, lon in GAUGES:
            fill, _ = probe(item, lat, lon)
            if fill is None:
                row += f"{'ERR':>12}"
                rec[gname] = None
            else:
                ok = fill < 20.0
                row += f"{(f'{fill:.0f}% ' + ('OK' if ok else 'FILL')):>12}"
                rec[gname] = {"fill_pct": round(fill, 1), "valid": ok}
        print(row)
        out[role] = {"item": item, "utc": utc, "gauges": rec}

    print("\n=== valid-data extent summary ===")
    for role, d in out.items():
        good = [g for g, v in d["gauges"].items() if v and v["valid"]]
        bad = [g for g, v in d["gauges"].items() if v and not v["valid"]]
        print(f"  {role:<24} covers {len(good)}/5  "
              f"{'all gauges' if len(good)==5 else 'MISSING: ' + ', '.join(bad)}")

    json.dump(out, open("sentinel1/per_scene_gauge_fill.json", "w"), indent=1)
    print("\nwrote sentinel1/per_scene_gauge_fill.json")


if __name__ == "__main__":
    main()
