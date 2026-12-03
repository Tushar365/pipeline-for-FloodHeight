#!/usr/bin/env python
"""Hydrograph analysis: derive the 2023 flood window and crest timing from NWIS 63160.

Reads the multi-site-capable RDB files produced by get_gauges2.py and reports, per
gauge, the peak water-surface elevation (NAVD88, in BOTH feet and metres), the UTC and
local time of the peak, and the 2023 hydrograph shape. This is what the Sentinel-1
before/after dates are derived from - not the calendar.
"""
import datetime as dt
import glob
import os
import re
import sys

sys.path.insert(0, r"_tools")
from rdb import parse_rdb  # noqa

STATIONS = {
    "05051500": "WAHPETON",
    "0505152130": "ENLOE",
    "05051522": "HICKSON",
    "05054000": "FARGO",
    "05062130": "GEORGETOWN",
    "05064500": "HALSTAD",
    "05070000": "THOMPSON",
    "05082500": "GRAND FORKS",
    "05083500": "OSLO",
    "05092000": "DRAYTON",
    "05102490": "PEMBINA",
}
FT2M = 0.3048


def read_iv(path):
    """Return list of (datetime_local, value_ft, qual)."""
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
            ccol = [h for h in header if re.match(r"^\d+_63160_cd$", h)]
            if not vcol:
                continue
            raw = d.get(vcol[0], "")
            if raw in ("", "Ice", "Eqp", "Mnt", "Ssn", "Dis", "Bkw", "***"):
                continue
            try:
                v = float(raw)
            except ValueError:
                continue
            dtl = dt.datetime.strptime(d["datetime"], "%Y-%m-%d %H:%M")
            rows.append((dtl, v, d.get(ccol[0], "") if ccol else ""))
    return rows


def main():
    files = sorted(glob.glob("usgs_gauges/*_iv_63160_*.rdb"))
    print(f"{len(files)} 63160 iv files\n")
    summary = []
    print(f"{'site':<12}{'name':<14}{'n':>7} {'first':<17}{'last':<17}"
          f"{'peak_ft':>9}{'peak_m':>9}  {'peak local time':<17}{'qual':>5}")
    print("-" * 118)
    for site, name in STATIONS.items():
        fp = [f for f in files if os.path.basename(f).startswith(site)]
        if not fp:
            print(f"{site:<12}{name:<14}  MISSING")
            continue
        rows = read_iv(fp[0])
        if not rows:
            print(f"{site:<12}{name:<14}  NO DATA")
            continue
        rows.sort()
        peak = max(rows, key=lambda r: r[1])
        print(f"{site:<12}{name:<14}{len(rows):>7} "
              f"{rows[0][0]:%Y-%m-%d %H:%M}  {rows[-1][0]:%Y-%m-%d %H:%M}  "
              f"{peak[1]:>9.2f}{peak[1]*FT2M:>9.3f}  {peak[0]:%Y-%m-%d %H:%M}  {peak[2]:>5}")
        summary.append({"site": site, "name": name, "n": len(rows),
                        "first": rows[0][0].isoformat(), "last": rows[-1][0].isoformat(),
                        "peak_ft": peak[1], "peak_m": peak[1] * FT2M,
                        "peak_local": peak[0].isoformat(), "qual": peak[2],
                        "units": "ft above NAVD88, converted to m via 0.3048"})

    # Study reach only: Fargo -> Oslo
    print("\n=== STUDY REACH (Fargo -> Oslo) crest chronology, local time (CDT/CDT->CST) ===")
    reach = ["FARGO", "GEORGETOWN", "HALSTAD", "THOMPSON", "GRAND FORKS", "OSLO"]
    seq = [s for s in summary if s["name"] in reach]
    for s in seq:
        print(f"  {s['name']:<13} crest {s['peak_local']}  {s['peak_ft']:.2f} ft = {s['peak_m']:.3f} m NAVD88")

    import json
    with open("usgs_gauges/hydrograph_summary.json", "w") as f:
        json.dump({"units_note": "NWIS 63160 is published in FEET above NAVD88; metres = ft * 0.3048",
                   "stations": summary}, f, indent=1)
    print("\nwrote usgs_gauges/hydrograph_summary.json")


if __name__ == "__main__":
    main()
