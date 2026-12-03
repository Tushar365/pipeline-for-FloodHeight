#!/usr/bin/env python
"""Download the 3DEP 1 m DEM tiles covering the Fargo->Oslo corridor at a 2 km buffer.

Size is measured via S3 HEAD before any transfer and the total is reported first.
2 km buffer -> 12 tiles, ~1.85 GB, which is under the 2 GB approval threshold.
Larger buffers (3 km = 3.20 GB, 4 km = 9.54 GB) require explicit approval.
"""
import json
import os
import sys
import time

sys.path.insert(0, r"_tools")
from dem_coverage import utm_forward, CENTRELINE, REACH_NAMES, head, BUCKET  # noqa
from fetch import LOG, UA  # noqa
import hashlib
import urllib.request

BUFFER_M = 2000
PROJECTS = ["MN_RedRiver_D23", "ND_3DEPProcessing_D22"]
OUTDIR = "dem/tiles"


def log(rec):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def plan():
    pts = [(CENTRELINE[i], REACH_NAMES[i - 3]) for i in range(3, len(CENTRELINE))]
    cells = set()
    for (lon, lat), _nm in pts:
        e, n = utm_forward(lon, lat)
        for de in (-BUFFER_M, 0, BUFFER_M):
            for dn in (-BUFFER_M, 0, BUFFER_M):
                cells.add((int((e + de) // 10000), int((n + dn) // 10000)))
    tiles = []
    for X, Y in sorted(cells):
        for proj in PROJECTS:
            name = f"USGS_1M_14_x{X}y{Y}_{proj}.tif"
            url = BUCKET + f"StagedProducts/Elevation/1m/Projects/{proj}/TIFF/{name}"
            st, sz, etag = head(url)
            if st == 200 and sz > 0:
                tiles.append({"tile": name, "url": url, "bytes": sz, "etag": etag})
                break
    return tiles


def download(url, dest, expect_bytes, attempts=4):
    for i in range(attempts):
        rec = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "url": url, "dest": dest, "attempt": i + 1}
        t0 = time.time()
        try:
            with urllib.request.urlopen(
                    urllib.request.Request(url, headers={"User-Agent": UA}),
                    timeout=600) as r:
                data = r.read()
            if len(data) != expect_bytes:
                raise ValueError(f"size mismatch {len(data)} != {expect_bytes}")
            if not (data[:2] == b"II" or data[:2] == b"MM"):
                raise ValueError("not a TIFF")
            os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
            with open(dest, "wb") as f:
                f.write(data)
            rec.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                       elapsed=round(time.time() - t0, 1), verdict="ok")
            log(rec)
            return True, len(data), rec["sha256"]
        except Exception as e:
            rec.update(error=f"{type(e).__name__}: {e}",
                       elapsed=round(time.time() - t0, 1), verdict="FAIL")
            log(rec)
            time.sleep(5)
    return False, 0, None


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    tiles = plan()
    total = sum(t["bytes"] for t in tiles)
    print(f"buffer {BUFFER_M} m -> {len(tiles)} tiles, {total:,} bytes ({total/1e9:.3f} GB)")
    if total > 2_000_000_000:
        print("ABORT: exceeds 2 GB approval threshold")
        return 2
    manifest = []
    got = 0
    for t in tiles:
        dest = os.path.join(OUTDIR, t["tile"])
        if os.path.exists(dest) and os.path.getsize(dest) == t["bytes"]:
            print(f"skip {t['tile']}")
            got += t["bytes"]
            manifest.append({**t, "sha256": None, "status": "already present"})
            continue
        print(f"{t['tile']} ({t['bytes']:,}B) ...", end=" ", flush=True)
        ok, n, sha = download(t["url"], dest, t["bytes"])
        print("OK" if ok else "FAIL")
        if ok:
            got += n
            manifest.append({**t, "sha256": sha, "status": "downloaded"})
        else:
            manifest.append({**t, "sha256": None, "status": "FAILED"})
    with open("dem/dem_tiles_2km_manifest.json", "w") as f:
        json.dump({"buffer_m": BUFFER_M, "total_bytes": total, "tiles": manifest}, f, indent=1)
    print(f"\ndownloaded/verified {got:,} of {total:,} bytes")
    print("wrote dem/dem_tiles_2km_manifest.json")


if __name__ == "__main__":
    sys.exit(main() or 0)
