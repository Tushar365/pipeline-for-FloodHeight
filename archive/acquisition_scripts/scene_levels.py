#!/usr/bin/env python
"""Cross-table: for every candidate Sentinel-1 acquisition, the observed water-surface
elevation (NAVD88) at each reach gauge, snapped to the nearest 15-min NWIS record.

This is how we decide which scenes form rise / crest / fall pairs - from the
hydrograph, not the calendar.
"""
import datetime as dt
import glob
import json
import os
import re
import sys
import bisect

FT2M = 0.3048
REACH = ["05054000", "05062130", "05064500", "05082500", "05083500"]
NAMES = {"05054000": "FARGO", "05062130": "GEORGETOWN", "05064500": "HALSTAD",
         "05082500": "GRAND FORKS", "05083500": "OSLO"}

# Sentinel-1 S1A rel orbit 63 ASCENDING, frame covering the whole reach (00:15 UTC)
ASC = [
    "2022-09-10T00:15:36Z", "2022-10-04T00:15:36Z", "2022-10-28T00:15:36Z",
    "2022-11-09T00:15:36Z", "2023-02-25T00:15:32Z", "2023-03-09T00:15:32Z",
    "2023-03-21T00:15:32Z", "2023-04-02T00:15:33Z", "2023-04-14T00:15:33Z",
    "2023-04-26T00:15:33Z", "2023-05-08T00:15:34Z", "2023-05-20T00:15:35Z",
    "2023-06-01T00:15:35Z", "2023-06-25T00:15:37Z",
]


def read_iv(path):
    rows = []
    header = None
    fmt = None
    with open(path, encoding="utf8", errors="replace") as f:
        for line in f:
            line = line.rstrip("\n").rstrip("\r")
            if line.startswith("#") or not line.strip():
                continue
            parts = line.split("\t")
            if header is None:
                header = parts
                continue
            if fmt is None and parts[0].startswith("5"):
                fmt = parts
                continue
            d = dict(zip(header, parts))
            vcol = [h for h in header if re.match(r"^\d+_63160$", h)]
            if not vcol:
                continue
            raw = d.get(vcol[0], "")
            try:
                v = float(raw)
            except ValueError:
                continue
            rows.append((dt.datetime.strptime(d["datetime"], "%Y-%m-%d %H:%M"), v))
    rows.sort()
    return rows


def nearest(rows, when_utc):
    # NWIS datetime is LOCAL (CDT = UTC-5 in April/May, CST = UTC-6 in Oct-Mar)
    t = when_utc
    month = t.month
    offset = 5 if 3 <= month <= 10 else 6
    local = t - dt.timedelta(hours=offset)
    times = [r[0] for r in rows]
    i = bisect.bisect_left(times, local)
    best = None
    for j in (i - 1, i, i + 1):
        if 0 <= j < len(rows):
            d = abs((rows[j][0] - local).total_seconds())
            if best is None or d < best[0]:
                best = (d, rows[j])
    return best[1] if best else (None, None)


def main():
    series = {}
    for site in REACH:
        fp = glob.glob(f"usgs_gauges/{site}_iv_63160_flood_window.rdb")
        if fp:
            series[site] = read_iv(fp[0])

    print("Water-surface elevation (m NAVD88) at each gauge for each S1A rel-orbit-63")
    print("ASCENDING acquisition (00:15 UTC). Gauge rows snap to nearest 15-min value.\n")
    hdr = f"{'UTC acquisition':<22}" + "".join(f"{NAMES[s]:>12}" for s in REACH)
    print(hdr)
    print("-" * len(hdr))
    out = []
    for utc in ASC:
        t = dt.datetime.strptime(utc, "%Y-%m-%dT%H:%M:%SZ")
        row = f"{utc:<22}"
        rec = {"utc": utc, "levels_m_navd88": {}}
        for s in REACH:
            if s not in series:
                row += f"{'n/a':>12}"
                continue
            tt, v = nearest(series[s], t)
            if v is None:
                row += f"{'n/a':>12}"
            else:
                m = v * FT2M
                row += f"{m:>12.3f}"
                rec["levels_m_navd88"][NAMES[s]] = round(m, 3)
        print(row)
        out.append(rec)

    print("\nPeak (crest) reference per gauge, m NAVD88:")
    crest = {}
    for s in REACH:
        if s in series:
            pk = max(series[s], key=lambda r: r[1])
            crest[NAMES[s]] = {"peak_m": round(pk[1] * FT2M, 3),
                               "peak_ft": pk[1], "peak_local": pk[0].isoformat()}
            print(f"   {NAMES[s]:<12} {pk[1]*FT2M:8.3f} m   ({pk[0]:%Y-%m-%d %H:%M} local)")

    with open("sentinel1/scene_water_levels.json", "w") as f:
        json.dump({"note": "NWIS 63160 published in feet above NAVD88; m = ft*0.3048",
                   "orbit": "S1A rel-orbit 63 ASCENDING", "scenes": out, "crest": crest}, f, indent=1)
    print("\nwrote sentinel1/scene_water_levels.json")


if __name__ == "__main__":
    main()
