#!/usr/bin/env python
"""CORRECTED 3DEP 1 m tile coverage for the Fargo->Oslo reach.

The first pass sampled only the 6 gauge points along the corridor, which left 10 km
northing GAPS between them (e.g. cells 519, 521, 524 - missing 520, 522, 523). This
version densifies the river centreline to ~1 km spacing and selects every 10 km UTM-14N
tile that the buffered corridor actually crosses, then measures exact sizes.
"""
import json
import math
import urllib.error
import urllib.request

UA = "Mozilla/5.0"
BUCKET = "https://prd-tnm.s3.amazonaws.com/"
PROJECTS = ["MN_RedRiver_D23", "ND_3DEPProcessing_D22"]

# River centreline Fargo -> Oslo, densified from the mainstem gauge chain
CENTRELINE = [
    (-96.7833, 46.8611),   # Fargo
    (-96.8180, 47.0928),   # Georgetown
    (-96.8433, 47.3519),   # Halstad
    (-96.9436, 47.7589),   # Thompson
    (-97.0289, 47.9269),   # Grand Forks
    (-97.1403, 48.1939),   # Oslo
]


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


def densify(pts, step_m=1000.0):
    """Sample the polyline at ~step_m spacing in projected (UTM) space."""
    proj = [utm_forward(lon, lat) for lon, lat in pts]
    out = []
    for (x0, y0), (x1, y1) in zip(proj, proj[1:]):
        d = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(d // step_m))
        for i in range(n + 1):
            t = i / n
            out.append((x0 + t * (x1 - x0), y0 + t * (y1 - y0)))
    return out, sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(proj, proj[1:]))


def head(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA}, method="HEAD")
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, int(r.headers.get("Content-Length", 0))
    except urllib.error.HTTPError as e:
        return e.code, 0
    except Exception:
        return 0, 0


def main():
    for buf in (2000, 3000, 4000):
        samples, length = densify([p for p in CENTRELINE])
        cells = set()
        for x, y in samples:
            for de in (-buf, 0, buf):
                for dn in (-buf, 0, buf):
                    cells.add((int((x + de) // 10000), int((y + dn) // 10000)))
        tiles = []
        missing = []
        for X, Y in sorted(cells):
            ok = False
            for proj in PROJECTS:
                name = f"USGS_1M_14_x{X}y{Y}_{proj}.tif"
                url = BUCKET + f"StagedProducts/Elevation/1m/Projects/{proj}/TIFF/{name}"
                st, sz = head(url)
                if st == 200 and sz > 0:
                    tiles.append({"tile": name, "url": url, "bytes": sz, "X": X, "Y": Y})
                    ok = True
                    break
            if not ok:
                missing.append((X, Y))
        total = sum(t["bytes"] for t in tiles)
        ns = sorted({t["Y"] for t in tiles})
        print(f"buffer {buf:>5} m: {len(tiles):>3} tiles, {total:>14,} bytes "
              f"({total/1e9:5.2f} GB)  missing={len(missing)}  "
              f"northing cells={ns[0]}..{ns[-1]} n={len(ns)}")
        if buf == 2000:
            out = {"buffer_m": buf, "reach_km": round(length / 1000, 1),
                   "n_samples": len(samples), "tiles": tiles,
                   "missing_cells": missing, "total_bytes": total,
                   "northing_cells": ns}
            with open("dem/coverage_plan_corrected_2km.json", "w") as f:
                json.dump(out, f, indent=1)
            print(f"   -> per-point spacing ~1 km; wrote dem/coverage_plan_corrected_2km.json")


if __name__ == "__main__":
    main()
