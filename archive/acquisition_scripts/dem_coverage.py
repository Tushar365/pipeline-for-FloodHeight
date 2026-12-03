#!/usr/bin/env python
"""Enumerate 3DEP 1m DEM tiles covering the Fargo->Oslo reach, with exact sizes.

Tiles are 10 km x 10 km named USGS_1M_<utmzone>_x<X>y<Y>_<PROJECT>.tif where
X = easting/10000 and Y = northing/10000. We compute the UTM 14N tile grid from the
reach polygon ourselves, then confirm each candidate tile exists on S3 via a HEAD
request and sum exact Content-Length.
"""
import json
import math
import sys
import urllib.parse
import urllib.request

UA = "Mozilla/5.0"
BUCKET = "https://prd-tnm.s3.amazonaws.com/"

# Reach corridor: Fargo (46.861,-96.783) -> Oslo (48.194,-97.140).
# Buffer ~4 km each side of the river centreline to include the floodplain.
# Approximate centreline vertices (lon, lat) from the mainstem gauges.
CENTRELINE = [
    (-96.5983, 46.2661),   # Wahpeton (upstream context)
    (-96.7389, 46.4989),   # Enloe
    (-96.7964, 46.6595),   # Hickson
    (-96.7833, 46.8611),   # Fargo
    (-96.8180, 47.0928),   # Georgetown
    (-96.8433, 47.3519),   # Halstad
    (-96.9436, 47.7589),   # Thompson
    (-97.0289, 47.9269),   # Grand Forks
    (-97.1403, 48.1939),   # Oslo
]
# v1 study reach = Fargo -> Oslo only
REACH_NAMES = ("Fargo", "Georgetown", "Halstad", "Thompson", "GrandForks", "Oslo")

# UTM zone 14N (EPSG:32614) forward projection (Snyder / USGS series)
def utm_forward(lon, lat, zone=14, a=6378137.0, f=1 / 298.257223563):
    k0 = 0.9996
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
    lon0 = math.radians((zone - 1) * 6 - 180 + 3)
    phi = math.radians(lat)
    lam = math.radians(lon)
    N = a / math.sqrt(1 - e2 * math.sin(phi) ** 2)
    T = math.tan(phi) ** 2
    C = ep2 * math.cos(phi) ** 2
    A = (lam - lon0) * math.cos(phi)
    e4, e6 = e2 ** 2, e2 ** 3
    M = a * ((1 - e2 / 4 - 3 * e4 / 64 - 5 * e6 / 256) * phi
             - (3 * e2 / 8 + 3 * e4 / 32 + 45 * e6 / 1024) * math.sin(2 * phi)
             + (15 * e4 / 256 + 45 * e6 / 1024) * math.sin(4 * phi)
             - (35 * e6 / 3072) * math.sin(6 * phi))
    east = k0 * N * (A + (1 - T + C) * A ** 3 / 6
                     + (5 - 18 * T + T ** 2 + 72 * C - 58 * ep2) * A ** 5 / 120) + 500000.0
    north = k0 * (M + N * math.tan(phi) * (A ** 2 / 2 + (5 - T + 9 * C + 4 * C ** 2) * A ** 4 / 24
                   + (61 - 58 * T + T ** 2 + 600 * C - 330 * ep2) * A ** 6 / 720))
    return east, north


def head(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA}, method="HEAD")
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, int(r.headers.get("Content-Length", 0)), r.headers.get("ETag", "")
    except urllib.error.HTTPError as e:
        return e.code, 0, ""
    except Exception:
        return 0, 0, ""


def main():
    pts = [(CENTRELINE[i], REACH_NAMES[i - 3]) for i in range(3, len(CENTRELINE))]
    buffer_m = 4000.0
    cells = set()
    per_pt = {}
    for (lon, lat), nm in pts:
        e, n = utm_forward(lon, lat)
        local = set()
        for de in (-buffer_m - 5000, 0, buffer_m + 5000):
            for dn in (-buffer_m - 5000, 0, buffer_m + 5000):
                X = int((e + de) // 10000)
                Y = int((n + dn) // 10000)
                cells.add((X, Y))
                local.add((X, Y))
        per_pt[nm] = sorted(local)
    print(f"reach points: {[p[1] for p in pts]}")
    print(f"candidate 10km UTM14N tiles: {len(cells)}")

    projects = {"MN_RedRiver_D23": [], "ND_3DEPProcessing_D22": []}
    missing = []
    for X, Y in sorted(cells):
        found = False
        for proj in projects:
            name = f"USGS_1M_14_x{X}y{Y}_{proj}.tif"
            url = BUCKET + f"StagedProducts/Elevation/1m/Projects/{proj}/TIFF/{name}"
            st, sz = head(url)
            if st == 200 and sz > 0:
                projects[proj].append({"tile": name, "url": url, "bytes": sz,
                                       "X": X, "Y": Y})
                found = True
                break
        if not found:
            missing.append((X, Y))
    print("\n=== tile availability ===")
    grand = 0
    for proj, lst in projects.items():
        tot = sum(t["bytes"] for t in lst)
        grand += tot
        print(f"{proj}: {len(lst)} tiles, {tot} bytes ({tot/1e9:.2f} GB)")
        for t in lst:
            print(f"   {t['bytes']:>12}  x{t['X']}y{t['Y']}")
    if missing:
        print(f"\nNO 1m tile found for {len(missing)} cells: {missing}")
    print(f"\nGRAND TOTAL 1m DEM bytes needed: {grand} ({grand/1e9:.3f} GB)")

    out = {"reach": REACH_NAMES, "buffer_m": buffer_m, "cells": sorted(cells),
           "projects": projects, "missing_cells": missing, "total_bytes": grand}
    with open("dem/coverage_plan_3dep_1m.json", "w") as f:
        json.dump(out, f, indent=1)
    print("wrote dem/coverage_plan_3dep_1m.json")


if __name__ == "__main__":
    main()
