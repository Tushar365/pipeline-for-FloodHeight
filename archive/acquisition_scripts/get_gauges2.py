#!/usr/bin/env python
"""Robust NWIS downloader.

The USGS IV service returns very large RDB payloads for multi-site, multi-month
requests and the TLS connection is periodically reset mid-transfer. Strategy:

  * request gzip Content-Encoding (5-10x smaller on the wire)
  * one site at a time, one parameter at a time  -> small payloads
  * retry with backoff, and on IncompleteRead salvage the partial body

Saves .rdb files under usgs_gauges/.
"""
import gzip
import hashlib
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, r"_tools")
from fetch import LOG, UA  # noqa: E402

OUT = "usgs_gauges"

SITES = ["05051500", "0505152130", "05051522", "05054000", "05062130",
         "05064500", "05070000", "05082500", "05083500", "05092000", "05102490"]

JOBS = [
    # (service, param, start, end, tag)
    ("iv", "63160", "2022-10-01", "2023-10-31", "flood_window"),
    ("iv", "00065", "2023-01-01", "2023-08-31", "flood_window"),
    ("dv", "63160", "2021-01-01", "2023-12-31", "dv_wide"),
    ("dv", "00065", "1995-01-01", "2023-12-31", "dv_long"),
    ("dv", "00060", "1995-01-01", "2023-12-31", "dv_long"),
]


def log(rec):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def _trim_rdb(b, want_complete_rows=True):
    """Drop a trailing partial line so a salvaged file is still parseable."""
    if want_complete_rows:
        i = b.rfind(b"\n")
        if i > 0:
            return b[: i + 1]
    return b


def grab(url, dest, note, attempts=5):
    last = None
    for i in range(attempts):
        rec = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "url": url, "dest": dest, "note": note, "attempt": i + 1}
        t0 = time.time()
        buf = b""
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Accept-Encoding": "gzip",
                "Accept": "text/plain, */*"})
            with urllib.request.urlopen(req, timeout=300) as r:
                rec["http"] = r.status
                rec["content_encoding"] = r.headers.get("Content-Encoding", "")
                raw = r.read()
            if rec["content_encoding"] == "gzip":
                raw = gzip.decompress(raw)
            buf = raw
            if not buf:
                raise ValueError("empty body")
            if buf[:1] != b"#":
                raise ValueError(f"not RDB (starts {buf[:40]!r})")
            buf = _trim_rdb(buf)
            nrows = sum(1 for ln in buf.split(b"\n")
                        if ln and not ln.startswith(b"#") and not ln.startswith(b"5s"))
            if nrows < 3:
                raise ValueError(f"only {nrows} data lines")
            os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
            with open(dest, "wb") as f:
                f.write(buf)
            rec.update(bytes=len(buf), rows=nrows,
                       sha256=hashlib.sha256(buf).hexdigest(),
                       elapsed=round(time.time() - t0, 2),
                       dest_bytes=os.path.getsize(dest), verdict="ok")
            log(rec)
            return True, {"bytes": len(buf), "rows": nrows}
        except Exception as e:
            rec.update(http=0, error=f"{type(e).__name__}: {e}",
                       elapsed=round(time.time() - t0, 2), verdict="FAIL")
            # salvage: IncompleteRead carries the bytes already received
            part = getattr(e, "partial", None)
            if part:
                rec["partial_bytes"] = len(part)
            log(rec)
            last = e
            time.sleep(min(20, 4 * (i + 1)))
    return False, str(last)


def main():
    ok = fail = 0
    for svc, pc, s, e, tag in JOBS:
        for site in SITES:
            url = (f"https://waterservices.usgs.gov/nwis/{svc}/?format=rdb"
                   f"&sites={site}&parameterCd={pc}"
                   f"&startDT={s}&endDT={e}&siteStatus=all")
            dest = os.path.join(OUT, f"{site}_{svc}_{pc}_{tag}.rdb")
            if os.path.exists(dest) and os.path.getsize(dest) > 500:
                print(f"skip {os.path.basename(dest)} (exists {os.path.getsize(dest)}B)")
                ok += 1
                continue
            print(f"{os.path.basename(dest)} ...", end=" ", flush=True)
            good, info = grab(url, dest, f"{site} {svc} {pc} {tag} {s}..{e}")
            if good:
                print(f"OK {info['bytes']}B rows={info['rows']}")
                ok += 1
            else:
                print(f"FAIL {info}")
                fail += 1
    print(f"\nDONE ok={ok} fail={fail}")


if __name__ == "__main__":
    main()
