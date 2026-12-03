#!/usr/bin/env python
"""ASF Search API: Sentinel-1 GRD IW scenes over the Fargo->Oslo reach, 2022-09 to 2023-12.

Saves the raw search metadata as JSON and prints a grouped inventory
(relative orbit + pass direction) with footprint coverage of the study reach.
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

UA = "Mozilla/5.0"
API = "https://api.daac.asf.alaska.edu/services/search/param"

# Study reach bbox: Fargo -> Oslo (with margin)
REACH = (46.70, -97.35, 48.35, -96.60)  # (minlat, minlon, maxlat, maxlon)
# Key gauge locations (lon, lat) for coverage test
KEYPTS = {
    "Fargo": (-96.7833, 46.8611),
    "Halstad": (-96.8433, 47.3519),
    "GrandForks": (-97.0289, 47.9269),
    "Oslo": (-97.1403, 48.1939),
}

AOI_WKT = ("POLYGON((-97.35 46.70,-96.60 46.70,-96.60 48.35,"
           "-97.35 48.35,-97.35 46.70))")


def search(start, end, extra=None):
    params = {
        "platform": "Sentinel-1",
        "processingLevel": "GRD_HD",
        "beamMode": "IW",
        "polarization": "VV+VH",
        "start": start,
        "end": end,
        "intersectsWith": AOI_WKT,
        "output": "json",
        "maxResults": "4000",
    }
    if extra:
        params.update(extra)
    url = API + "?" + urllib.parse.urlencode(params)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(
                    urllib.request.Request(url, headers={"User-Agent": UA}),
                    timeout=300) as r:
                b = r.read()
            j = json.loads(b)
            return (j[0] if isinstance(j, list) else j), url, len(b)
        except Exception as e:
            print(f"  retry {attempt+1}: {e}", file=sys.stderr)
            time.sleep(5)
    raise RuntimeError("ASF search failed")


def parse_wkt_polygon(s):
    if not s:
        return []
    body = s[s.find("((") + 2: s.rfind("))")]
    pts = []
    for pair in body.split(","):
        xy = pair.split()
        if len(xy) == 2:
            pts.append((float(xy[0]), float(xy[1])))
    return pts


def bbox(poly):
    if not poly:
        return None
    lons = [p[0] for p in poly]
    lats = [p[1] for p in poly]
    return (min(lats), min(lons), max(lats), max(lons))


def contains(bx, lon, lat):
    return bx[0] <= lat <= bx[2] and bx[1] <= lon <= bx[3]


def main():
    start, end = "2022-09-01", "2023-12-31"
    res, url, nbytes = search(start, end)
    print(f"search window {start}..{end}  results={len(res)}  json_bytes={nbytes}", file=sys.stderr)

    os.makedirs("sentinel1", exist_ok=True)
    outp = "sentinel1/asf_search_2022-09-01_2023-12-31.json"
    with open(outp, "w", encoding="utf-8") as f:
        json.dump({"query_url": url, "window": [start, end], "aoi": AOI_WKT,
                   "count": len(res), "results": res}, f, indent=1)
    print(f"saved {outp} ({os.path.getsize(outp)} bytes)", file=sys.stderr)

    # group by orbit+direction, filter to scenes actually covering the reach
    groups = {}
    for r in res:
        poly = parse_wkt_polygon(r.get("stringFootprint") or "")
        bx = bbox(poly)
        cov = {k: contains(bx, v[0], v[1]) for k, v in KEYPTS.items()} if bx else {}
        r["_bbox"] = bx
        r["_cov"] = cov
        key = (r.get("relativeOrbit"), r.get("flightDirection"), r.get("platform"))
        groups.setdefault(key, []).append(r)

    print("\n=== ALL SCENES (any coverage) ===")
    print(f"{'date_utc':<21} {'relOrb':>6} {'dir':<10} {'plat':<12} {'frame':>6} "
          f"{'Fargo':>5} {'Hal':>4} {'GF':>3} {'Oslo':>4} {'MB':>6}  name")
    for r in sorted(res, key=lambda x: x["startTime"]):
        c = r["_cov"]
        f = lambda k: "Y" if c.get(k) else "."
        print(f"{r['startTime']:<21} {str(r.get('relativeOrbit')):>6} "
              f"{r.get('flightDirection','')[:9]:<10} {r.get('platform','')[:11]:<12} "
              f"{str(r.get('frameNumber')):>6} {f('Fargo'):>5} {f('Halstad'):>4} "
              f"{f('GrandForks'):>3} {f('Oslo'):>4} {r.get('sizeMB'):>6}  {r['fileName']}")

    print("\n=== GROUPS (relative orbit / direction / platform) ===")
    for key in sorted(groups, key=lambda k: (str(k[0]), str(k[1]))):
        g = sorted(groups[key], key=lambda x: x["startTime"])
        full = [r for r in g if all(r["_cov"].values())]
        print(f"\nrelOrbit={key[0]} dir={key[1]} platform={key[2]}  "
              f"n={len(g)}  covering-all-4-gauges={len(full)}")
        for r in g:
            c = r["_cov"]
            marks = "".join("Y" if c.get(k) else "." for k in ("Fargo", "Halstad", "GrandForks", "Oslo"))
            print(f"   {r['startTime']}  cov[F,Ha,GF,Os]={marks}  {r.get('sizeMB')}MB  {r['sceneId']}")


if __name__ == "__main__":
    main()
