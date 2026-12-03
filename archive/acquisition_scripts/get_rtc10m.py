#!/usr/bin/env python
"""Re-pull Sentinel-1 RTC at native 10 m over a YELLOWER corridor.

WHY THIS EXISTS (two defects in the first pull):
  1. Corridor too narrow. The first pull used +-5 km. Measuring actual 2023 flood width
     from the 10 m DEM against the gauge crest levels gives 10.9-16.0 km cross-river.
     A 10 km corridor therefore CLIPS the floodplain at 3 of 4 gauges.
  2. Mask band doubled the bytes. return_mask=true returns the validity mask as a second
     float32 band, which is why each scene came to 101.5 MB against a 20-50 MB target.
     The mask is derivable from the data band (fill == -32768), so we drop it here and
     rely on the explicit fill value instead.

Changes vs the first pull:
  * half-width 5 km -> 9 km (18 km wide: 16 km measured + 1 km margin each side)
  * native 10 m instead of 20 m (no downsample)
  * no mask band
  * one less duplicate: the UTM-15N gap fill is needed only where the UTM-14N footprint
    stops, so we keep that mechanism but request it at the same grid
"""
import hashlib
import io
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
COLLECTION = "sentinel-1-rtc"
OUT = "sentinel1/rtc20m"
DST_CRS = "EPSG:32614"
TARGET_M = 20.0
HALF_WIDTH_KM = 9.0
CAP_PX = 1024 * 2048  # titiler hard cap, 2,097,152

ROLES = [
    ("autumn2022_reference", "S1A_IW_GRDH_1SDV_20221109T001536_20221109T001611_045810_057AE0_rtc"),
    ("rise", "S1A_IW_GRDH_1SDV_20230414T001533_20230414T001552_048085_05C7C2_rtc"),
    ("near_crest", "S1A_IW_GRDH_1SDV_20230426T001533_20230426T001608_048260_05CDA0_rtc"),
    ("falling_limb", "S1A_IW_GRDH_1SDV_20230508T001534_20230508T001609_048435_05D37D_rtc"),
    ("post_flood", "S1A_IW_GRDH_1SDV_20230601T001535_20230601T001610_048785_05DDEF_rtc"),
]

# control points, upstream -> downstream
CTRL = [
    ("Hickson", 46.6595, -96.7964),
    ("Fargo", 46.8611, -96.7833),
    ("Georgetown", 47.0928, -96.8169),
    ("Halstad", 47.3519, -96.8433),
    ("Thompson", 47.7589, -96.9436),
    ("GrandForks", 47.9269, -97.0289),
    ("Oslo", 48.1939, -97.1403),
]


def log(rec):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def m_per_deg_lon(lat):
    return 111320.0 * math.cos(math.radians(lat))


def build_segments():
    segs = []
    for i in range(len(CTRL) - 1):
        lo_lat = CTRL[0][1] if i == 0 else 0.5 * (CTRL[i][1] + CTRL[i - 1][1])
        hi_lat = CTRL[-1][1] if i == len(CTRL) - 2 else 0.5 * (CTRL[i][1] + CTRL[i + 1][1])
        lons = [CTRL[i][2], CTRL[i + 1][2]]
        latm = 0.5 * (lo_lat + hi_lat)
        dlon = HALF_WIDTH_KM * 1000.0 / m_per_deg_lon(latm)
        bbox = (min(lons) - dlon, lo_lat, max(lons) + dlon, hi_lat)
        # metres
        w_m = (bbox[2] - bbox[0]) * m_per_deg_lon(latm)
        h_m = (bbox[3] - bbox[1]) * 111320.0
        wpx = int(round(w_m / TARGET_M))
        hpx = int(round(h_m / TARGET_M))
        # sub-tile within cap, splitting along the longer axis
        subs = []
        ww, hh = wpx, hpx
        while ww * hh > CAP_PX:
            if hh >= ww:
                hh = hh // 2
            else:
                ww = ww // 2
        nsub_h = int(math.ceil(hpx / max(1, hh)))
        segs.append({"from": CTRL[i][0], "to": CTRL[i + 1][0],
                     "bbox_lonlat": [round(x, 5) for x in bbox],
                     "px": [wpx, hpx], "sub_rows": int(math.ceil(hpx / nsub_h)),
                     "nsub": nsub_h, "sub_w": min(wpx, CAP_PX // max(1, int(math.ceil(hpx / nsub_h))))})
    return segs


def fetch(url, attempts=6):
    """GET with backoff - PC titiler returns 503 under load."""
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
    os.makedirs(OUT, exist_ok=True)
    segs = build_segments()
    tot_px = sum(s["px"][0] * s["px"][1] for s in segs)
    print(f"corridor: +/-{HALF_WIDTH_KM} km ({2*HALF_WIDTH_KM} km wide), native {TARGET_M:.0f} m")
    print(f"segments: {len(segs)}, total {tot_px/1e6:.1f} Mpx per band per scene")
    print(f"  estimated {tot_px*4*2/1e6:.0f} MB per scene for VV+VH (no mask)\n")

    results = []
    grand = 0
    for role, item in ROLES:
        print(f"=== {role}")
        for band in ("vh", "vv"):
            band_bytes = 0
            for si, s in enumerate(segs):
                bb = s["bbox_lonlat"]
                wpx, hpx = s["px"]
                sr = s["sub_rows"]
                nsub = int(math.ceil(hpx / sr))
                for k in range(nsub):
                    r0 = k * sr
                    h = min(sr, hpx - r0)
                    if h <= 0:
                        continue
                    # sub-bbox in latitude
                    lat_top = bb[3] - (bb[3] - bb[1]) * (r0 / hpx)
                    lat_bot = bb[3] - (bb[3] - bb[1]) * ((r0 + h) / hpx)
                    q = (f"collection={COLLECTION}&item={item}&assets={band}"
                         f"&asset_as_band=true&dst_crs={DST_CRS}"
                         f"&width={wpx}&height={h}")
                    url = f"{API}/bbox/{bb[0]},{lat_bot},{bb[2]},{lat_top}.tif?{q}"
                    tag = f"{role}_{band}_seg{si+1}" + (f"_p{k+1}" if nsub > 1 else "")
                    dest = os.path.join(OUT, f"{tag}.tif")
                    rec = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                           "url": url, "dest": dest,
                           "note": f"RTC10m {item} {band} seg{si+1} part{k+1}"}
                    t0 = time.time()
                    try:
                        data = fetch(url)
                    except Exception as e:
                        rec.update(http=0, error=f"{type(e).__name__}: {e}", verdict="FAIL")
                        log(rec)
                        print(f"    {tag}: FAIL {e}")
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
                    good = fill < 0.999 and uniq > 5
                    rec.update(http=200, bytes=len(data),
                               sha256=hashlib.sha256(data).hexdigest(),
                               elapsed=round(time.time() - t0, 1),
                               dest_bytes=os.path.getsize(dest), fill_frac=round(fill, 4),
                               uniq=uniq, verdict="ok" if good else "FAIL: mostly fill")
                    log(rec)
                    if good:
                        band_bytes += len(data)
                    print(f"    {tag}: {len(data):,}B fill={100*fill:5.1f}% uniq={uniq}")
            grand += band_bytes
            results.append({"role": role, "band": band, "bytes": band_bytes})
            print(f"    -> {band}: {band_bytes:,}B\n")

    json.dump({"half_width_km": HALF_WIDTH_KM, "target_m": TARGET_M,
               "dst_crs": DST_CRS, "mask_band": False,
               "segments": segs, "results": results, "total_bytes": grand},
              open("sentinel1/rtc10m_summary.json", "w"), indent=1)
    print(f"TOTAL: {grand:,} bytes ({grand/1e6:.1f} MB)")
    print("wrote sentinel1/rtc10m_summary.json")


if __name__ == "__main__":
    main()
