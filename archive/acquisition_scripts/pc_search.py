#!/usr/bin/env python
"""Search Microsoft Planetary Computer STAC for the five required Sentinel-1 RTC scenes.

Planetary Computer's sentinel-1-rtc is terrain-corrected gamma-0 COG - NOT raw GRD.
No account is required; assets are accessed via a SAS token from the public
`/api/sas/v1/token` endpoint.

This script only SEARCHES (metadata). It writes the item JSON so the exact UTC times,
relative orbits and footprints can be checked before any pixels are read.
"""
import json
import os
import urllib.parse
import urllib.request

UA = "Mozilla/5.0"
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"

AOI_BBOX = [-97.60, 46.20, -96.35, 48.60]

# Role -> the UTC acquisition we want. Search +/- a few hours around each.
TARGETS = [
    ("autumn_2022_reference", "2022-11-09T00:15:36Z"),
    ("rise", "2023-04-14T00:15:33Z"),
    ("near_crest", "2023-04-26T00:15:33Z"),
    ("falling_limb", "2023-05-08T00:15:34Z"),
    ("post_flood", "2023-06-01T00:15:35Z"),
]


def stac_search(body):
    req = urllib.request.Request(
        STAC + "/search",
        data=json.dumps(body).encode(),
        headers={"User-Agent": UA, "Content-Type": "application/json",
                 "Accept": "application/geo+json"},
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read())


def main():
    out = {}
    for role, utc in TARGETS:
        # search a 1-day window centred on the target
        from datetime import datetime, timedelta
        t = datetime.strptime(utc, "%Y-%m-%dT%H:%M:%SZ")
        start = (t - timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%SZ")
        end = (t + timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%SZ")
        body = {
            "collections": ["sentinel-1-rtc"],
            "bbox": AOI_BBOX,
            "datetime": f"{start}/{end}",
            "limit": 50,
        }
        try:
            j = stac_search(body)
        except Exception as e:
            print(f"  {role}: SEARCH FAILED {type(e).__name__}: {e}")
            out[role] = {"target_utc": utc, "error": str(e), "items": []}
            continue
        feats = j.get("features", [])
        print(f"\n=== {role}  target {utc}  -> {len(feats)} items ===")
        rows = []
        for f in feats:
            p = f.get("properties", {})
            rows.append({
                "id": f["id"],
                "datetime": p.get("datetime") or p.get("start_datetime"),
                "platform": p.get("platform"),
                "constellation": p.get("constellation"),
                "orbit_state": p.get("sat:orbit_state"),
                "rel_orbit": p.get("sat:relative_orbit"),
                "abs_orbit": p.get("sat:absolute_orbit"),
                "instrument": p.get("sar:instrument_mode"),
                "polarizations": p.get("sar:polarizations"),
                "product_type": p.get("sar:product_type"),
                "resolution_range": p.get("sar:pixel_spacing_range"),
                "resolution_azimuth": p.get("sar:pixel_spacing_azimuth"),
                "proj_epsg": p.get("proj:epsg"),
                "proj_shape": p.get("proj:shape"),
                "proj_transform": p.get("proj:transform"),
                "bbox": f.get("bbox"),
                "assets": {k: {"href": v.get("href"), "type": v.get("type"),
                               "size": (v.get("file:size") or v.get("size"))}
                           for k, v in f.get("assets", {}).items()},
            })
        for r in rows:
            print(f"  {r['id']}")
            print(f"     dt={r['datetime']} plat={r['platform']} orbit={r['rel_orbit']} "
                  f"{r['orbit_state']} mode={r['instrument']} pol={r['polarizations']}")
            print(f"     product={r['product_type']} epsg={r['proj_epsg']} shape={r['proj_shape']}")
            print(f"     assets={sorted(r['assets'])}")
        out[role] = {"target_utc": utc, "search_window": [start, end], "items": rows}

    os.makedirs("sentinel1", exist_ok=True)
    with open("sentinel1/pc_rtc_search.json", "w", encoding="utf-8") as f:
        json.dump({"aoi_bbox": AOI_BBOX, "epsg_bbox_order": "lon,lat,lon,lat",
                   "collection": "sentinel-1-rtc",
                   "note": "Planetary Computer sentinel-1-rtc is RTC gamma-0, not raw GRD",
                   "targets": out}, f, indent=1)
    print("\nwrote sentinel1/pc_rtc_search.json")


if __name__ == "__main__":
    main()
