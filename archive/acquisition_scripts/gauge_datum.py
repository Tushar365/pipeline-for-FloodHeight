#!/usr/bin/env python
"""Datum audit for the gauge network.

Quantifies, per gauge, the offset between:
  * 63160  stream water level elevation above NAVD 1988 (feet)
  * 00065  gage height = stage above the LOCAL gage datum (feet)

The offset (63160 - 00065) IS the local gage datum expressed as an NAVD88 elevation.
Where 63160 exists the conversion is unnecessary; where only 00065 exists we would need
that offset, and this shows how stable it is (it should be near-constant).
"""
import glob
import os
import re
import statistics
import sys

FT2M = 0.3048
NAMES = {
    "05051500": "WAHPETON", "0505152130": "ENLOE", "05051522": "HICKSON",
    "05054000": "FARGO", "05062130": "GEORGETOWN", "05064500": "HALSTAD",
    "05070000": "THOMPSON", "05082500": "GRAND FORKS", "05083500": "OSLO",
    "05092000": "DRAYTON", "05102490": "PEMBINA",
}


def read_series(path, parm):
    """Return dict {(date,hour,minute): value} keyed on local datetime string."""
    out = {}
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
            vcol = [h for h in header if re.match(r"^\d+_%s$" % parm, h)]
            if not vcol:
                continue
            d = dict(zip(header, parts))
            try:
                v = float(d.get(vcol[0], ""))
            except (ValueError, TypeError):
                continue
            out[d["datetime"]] = v
    return out


def main():
    print("Offset  (63160 NAVD88 water-surface elev) - (00065 gage height)")
    print("This offset equals the local gage datum as an NAVD88 elevation.\n")
    print(f"{'site':<12}{'name':<13}{'n_pairs':>8}{'median_ft':>11}{'stdev_ft':>10}"
          f"{'median_m':>10}  gage datum (NAVD88)")
    print("-" * 105)
    rows = []
    for site, name in NAMES.items():
        f63160 = glob.glob(f"usgs_gauges/{site}_iv_63160_flood_window.rdb")
        f00065 = glob.glob(f"usgs_gauges/{site}_iv_00065_flood_window.rdb")
        if not f63160 or not f00065:
            print(f"{site:<12}{name:<13}   MISSING one of 63160/00065")
            continue
        a = read_series(f63160[0], "63160")
        b = read_series(f00065[0], "00065")
        common = sorted(set(a) & set(b))
        diffs = [a[k] - b[k] for k in common]
        if not diffs:
            print(f"{site:<12}{name:<13}   0 overlapping timestamps")
            continue
        med = statistics.median(diffs)
        sd = statistics.pstdev(diffs) if len(diffs) > 1 else 0.0
        print(f"{site:<12}{name:<13}{len(diffs):>8}{med:>11.3f}{sd:>10.4f}{med*FT2M:>10.3f}  "
              f"{med:.2f} ft = {med*FT2M:.3f} m")
        rows.append({"site": site, "name": name, "n": len(diffs),
                     "datum_ft": med, "datum_m": med * FT2M, "stdev_ft": sd})

    print("\nInterpretation:")
    print("  * 63160 is the quantity the pipeline outputs -> direct validation, no conversion.")
    print("  * 00065 alone would need the above offset to become NAVD88.")
    print("  * stdev ~0 means the datum is a stable constant, so 00065-only gauges COULD be")
    print("    converted, but the offset must be derived from a co-located 63160 series or")
    print("    from USGS site metadata - not guessed.")

    import json
    with open("usgs_gauges/gauge_datum_audit.json", "w") as f:
        json.dump({"note": "63160 in feet above NAVD88; 00065 in feet above local gage datum",
                   "offset_ft_63160_minus_00065": rows}, f, indent=1)
    print("\nwrote usgs_gauges/gauge_datum_audit.json")


if __name__ == "__main__":
    main()
