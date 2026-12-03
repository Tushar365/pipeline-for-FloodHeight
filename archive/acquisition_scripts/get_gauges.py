#!/usr/bin/env python
"""Download NWIS IV + DV time series for Red River of the North mainstem gauges.

Uses MULTI-SITE requests (all gauges in one call per parameter) because the IV
service is slow (~60 s per site-level request) and intermittently resets the
connection. Retries with exponential backoff.
"""
import hashlib
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, r"_tools")
from fetch import LOG, UA  # noqa: E402

OUT = "usgs_gauges"

SITES = ["05051500", "0505152130", "05051522", "05054000", "05062130",
         "05064500", "05070000", "05082500", "05083500", "05092000", "05102490"]
NAMES = {
    "05051500": "RED RIVER OF THE NORTH AT WAHPETON, ND",
    "0505152130": "RED RIVER OF THE NORTH AT ENLOE, ND",
    "05051522": "RED RIVER OF THE NORTH AT HICKSON, ND",
    "05054000": "RED RIVER OF THE NORTH AT FARGO, ND",
    "05062130": "RED RIVER OF THE NORTH NEAR GEORGETOWN, MN",
    "05064500": "RED RIVER OF THE NORTH AT HALSTAD, MN",
    "05070000": "RED RIVER OF THE NORTH NEAR THOMPSON, ND",
    "05082500": "RED RIVER OF THE NORTH AT GRAND FORKS, ND",
    "05083500": "RED RIVER OF THE NORTH AT OSLO, MN",
    "05092000": "RED RIVER OF THE NORTH AT DRAYTON, ND",
    "05102490": "RED RIVER OF THE NORTH AT PEMBINA, ND",
}
SITEARG = ",".join(SITES)

# (service, parameter, start, end, tag)
JOBS = [
    ("iv", "63160", "2022-10-01", "2023-10-31", "flood_window"),
    ("iv", "00065", "2022-10-01", "2023-10-31", "flood_window"),
    ("iv", "00060", "2022-10-01", "2023-10-31", "flood_window"),
    ("dv", "63160", "2021-01-01", "2023-12-31", "dv_wide"),
    ("dv", "00065", "1990-01-01", "2023-12-31", "dv_peaks"),
    ("dv", "00060", "1990-01-01", "2023-12-31", "dv_peaks"),
    ("iv", "63160", "2021-08-01", "2021-12-31", "record_start_check"),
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
            with urllib.request.urlopen(
                    urllib.request.Request(url, headers={"User-Agent": UA}),
                    timeout=600) as r:
                data = r.read()
                rec["http"] = r.status
            if not data:
                raise ValueError("empty response")
            if data[:1] != b"#":
                raise ValueError("not RDB")
            os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
            with open(dest, "wb") as f:
                f.write(data)
            rec.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                       elapsed=round(time.time() - t0, 2),
                       dest_bytes=os.path.getsize(dest), verdict="ok")
            log(rec)
            return True, len(data)
        except Exception as e:
            rec.update(http=0, error=f"{type(e).__name__}: {e}",
                       elapsed=round(time.time() - t0, 2), verdict="FAIL")
            log(rec)
            last = e
            time.sleep(min(30, 5 * (i + 1)))
    return False, str(last)


def main():
    ok = fail = 0
    for svc, pc, s, e, tag in JOBS:
        url = (f"https://waterservices.usgs.gov/nwis/{svc}/?format=rdb"
               f"&sites={SITEARG}&parameterCd={pc}"
               f"&startDT={s}&endDT={e}&siteStatus=all")
        dest = os.path.join(OUT, f"ALL_{svc}_{pc}_{tag}.rdb")
        print(f"{svc} {pc} {tag} ({s}..{e}) ...", end=" ", flush=True)
        good, info = grab(url, dest, f"multi-site {svc} {pc} {tag} {s}..{e}")
        if good:
            print(f"{info} bytes")
            ok += 1
        else:
            print(f"FAIL {info}")
            fail += 1
    print(f"\nDONE ok={ok} fail={fail}")


if __name__ == "__main__":
    main()
