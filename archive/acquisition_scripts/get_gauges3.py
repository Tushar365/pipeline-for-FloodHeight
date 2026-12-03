#!/usr/bin/env python
"""Second-pass NWIS downloads.

Finding from pass 1: parameter 63160 is published as INSTANTANEOUS VALUES (uv/iv)
only - NWIS daily-values (dv) returns "No sites found matching all criteria" for
63160 at every Red River mainstem gauge. So 63160 must be aggregated from IV.
DV is only available for 00065 (gage height) and 00060 (discharge).
"""
import gzip
import hashlib
import json
import os
import re
import sys
import time
import urllib.request

sys.path.insert(0, r"_tools")
from fetch import LOG, UA  # noqa: E402

OUT = "usgs_gauges"
SITES = ["05051500", "0505152130", "05051522", "05054000", "05062130",
         "05064500", "05070000", "05082500", "05083500", "05092000", "05102490"]
JOBS = [
    ("dv", "00065", "1995-01-01", "2023-12-31", "dv_long"),
    ("dv", "00060", "1995-01-01", "2023-12-31", "dv_long"),
]


def log(rec):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def grab(url, dest, note, attempts=4):
    last = None
    for i in range(attempts):
        rec = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "url": url, "dest": dest, "note": note, "attempt": i + 1}
        t0 = time.time()
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=300) as r:
                b = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    b = gzip.decompress(b)
            if not b or b[:1] != b"#":
                raise ValueError("bad body")
            if b"No sites found" in b:
                raise ValueError("no sites found for parameter")
            i2 = b.rfind(b"\n")
            b = b[: i2 + 1]
            nrows = sum(1 for ln in b.split(b"\n")
                        if ln and not ln.startswith(b"#") and not ln.startswith(b"5s"))
            if nrows < 3:
                raise ValueError(f"only {nrows} data lines")
            os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
            with open(dest, "wb") as f:
                f.write(b)
            rec.update(bytes=len(b), rows=nrows, sha256=hashlib.sha256(b).hexdigest(),
                       elapsed=round(time.time() - t0, 2), verdict="ok")
            log(rec)
            return True, nrows
        except Exception as e:
            rec.update(error=f"{type(e).__name__}: {e}",
                       elapsed=round(time.time() - t0, 2), verdict="FAIL")
            log(rec)
            last = e
            if "no sites found" in str(e):
                return False, "no DV for this parameter"
            time.sleep(3)
    return False, str(last)


def main():
    ok = fail = 0
    for svc, pc, s, e, tag in JOBS:
        for site in SITES:
            dest = os.path.join(OUT, f"{site}_{svc}_{pc}_{tag}.rdb")
            if os.path.exists(dest) and os.path.getsize(dest) > 500:
                print(f"skip {os.path.basename(dest)}")
                ok += 1
                continue
            url = (f"https://waterservices.usgs.gov/nwis/{svc}/?format=rdb"
                   f"&sites={site}&parameterCd={pc}&startDT={s}&endDT={e}&siteStatus=all")
            print(f"{os.path.basename(dest)} ...", end=" ", flush=True)
            good, info = grab(url, dest, f"{site} {svc} {pc} {tag}")
            print(f"{'OK rows=' + str(info) if good else 'FAIL ' + str(info)}")
            ok += 1 if good else 0
            fail += 0 if good else 1
    print(f"\nDONE ok={ok} fail={fail}")


if __name__ == "__main__":
    main()
