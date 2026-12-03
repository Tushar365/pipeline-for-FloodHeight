#!/usr/bin/env python
"""Snow / ice assessment for Sentinel-1 candidate before-images.

Reads GHCN-Daily by_station CSVs (gzipped) and reports, for each candidate
acquisition date, the observed TMAX/TMIN/SNOW/SNWD at the corridor stations.
This is the evidence for whether a pre-flood SAR scene is a snow-on-ground scene
(change detection would then measure snowmelt, not flooding).
"""
import datetime as dt
import gzip
import json
import os
import sys

STATIONS = {
    "USW00014914": "FARGO HECTOR INTL AP",
    "USW00014916": "GRAND FORKS INTL AP",
    "USC00323621": "GRAND FORKS UNIV (NWS)",
    "USC00213104": "GEORGETOWN 1 E",
    "USC00322860": "FARGO 3S",
    "USC00321408": "CASSELTON AGRONOMY FARM",
    "USC00211891": "CROOKSTON NW EXP STN",
    "USC00217228": "SABIN",
    "USC00218674": "WARREN WSD",
}
# GHCN-D element -> unit conversion. TMAX/TMIN are tenths degC; SNOW/SNWD are mm.
EL = {"TMAX", "TMIN", "SNOW", "SNWD", "PRCP", "AWND", "WDF2", "WDF5", "WSF2", "WSF5"}


def load():
    data = {}
    for sid in STATIONS:
        p = f"weather/{sid}.csv.gz"
        if not os.path.exists(p):
            continue
        per = {}
        with gzip.open(p, "rt", encoding="utf8", errors="replace") as f:
            for line in f:
                parts = line.rstrip("\n").split(",")
                if len(parts) < 4:
                    continue
                st, date, el, val = parts[0], parts[1], parts[2], parts[3]
                if el not in EL:
                    continue
                iso = f"{date[0:4]}-{date[4:6]}-{date[6:8]}"
                per.setdefault(iso, {})[el] = val
        data[sid] = per
    return data


def f2c(v):
    return float(v) / 10.0


def mm2cm(v):
    return float(v) / 10.0


def main():
    data = load()
    print(f"stations loaded: {len(data)}")
    # sanity: show 2023-03-01 .. 2023-05-31 for Fargo and Grand Forks
    dates = []
    d = dt.date(2023, 2, 20)
    while d <= dt.date(2023, 5, 31):
        dates.append(d.isoformat())
        d += dt.timedelta(days=1)

    hdr = f"{'date':<12}"
    for sid in ("USW00014914", "USW00014916"):
        hdr += f" | {STATIONS[sid][:14]:<14} Tmax/Tmin  SNWD  SNOW"
    print(hdr)
    print("-" * len(hdr))
    for ds in dates:
        row = f"{ds:<12}"
        for sid in ("USW00014914", "USW00014916"):
            r = data.get(sid, {}).get(ds, {})
            tmax = f"{f2c(r['TMAX']):5.1f}" if "TMAX" in r else "  n/a"
            tmin = f"{f2c(r['TMIN']):5.1f}" if "TMIN" in r else "  n/a"
            snwd = f"{mm2cm(r['SNWD']):5.1f}" if "SNWD" in r else "  n/a"
            snow = f"{mm2cm(r['SNOW']):5.1f}" if "SNOW" in r else "  n/a"
            row += f" | {tmax}/{tmin}  {snwd} {snow}"
        print(row)


if __name__ == "__main__":
    main()
