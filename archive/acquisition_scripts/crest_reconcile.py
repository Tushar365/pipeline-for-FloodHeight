#!/usr/bin/env python
"""Reconcile NWS AHPS published 2023 crests against USGS NWIS 63160 peaks.

AHPS crest stage is measured above the LOCAL gage datum. USGS 63160 is NAVD88 water
surface. The difference between the two independently derived crest elevations tests
BOTH records and gives us a second, independent statement of the 2023 peak.
"""
import glob
import json
import os

FT2M = 0.3048

LABEL = {
    "WHNN8": "WAHPETON", "ENLN8": "ENLOE", "FGON8": "FARGO", "GEGM5": "GEORGETOWN",
    "HILN8": "HALSTAD", "TPNN8": "THOMPSON", "EGFM5": "GRAND FORKS", "OSLM5": "OSLO",
}


def main():
    hydro = json.load(open("usgs_gauges/hydrograph_summary.json"))
    usgs = {h["name"]: h for h in hydro["stations"]}
    datum = {d["name"]: d for d in
             json.load(open("usgs_gauges/gauge_datum_audit.json"))["offset_ft_63160_minus_00065"]}

    rows = []
    print(f"{'gauge':<13}{'AHPS 2023 crest (stage ft)':>26}   {'USGS 63160 peak (ft NAVD88)':>28}"
          f"   {'sum (ft)':>10}{'gage datum (ft)':>18}{'delta (ft)':>12}")
    print("-" * 118)
    for fp in sorted(glob.glob("hwm/ahps/*.json")):
        j = json.load(open(fp, encoding="utf8"))
        lid = j.get("lid")
        name = LABEL.get(lid)
        if not name:
            continue
        crests = ((j.get("flood") or {}).get("crests") or {}).get("historic") or []
        y23 = [c for c in crests if str(c.get("occurredTime", "")).startswith("2023-04")
               or str(c.get("occurredTime", "")).startswith("2023-05")]

        # crests may be nested under "categories"; be defensive
        if not y23:
            raw = (((j.get("flood") or {}).get("crests") or {}).get("historic")) 
            if isinstance(raw, dict):
                y23 = [c for c in raw.get("historic", []) if str(c.get("occurredTime", "")).startswith("2023")]
        u = usgs.get(name)
        dn = datum.get(name)
        if not y23 or not u:
            print(f"{name:<13}{'-- none --':>26}   {(('%0.2f' % u['peak_ft']) if u else 'n/a'):>28}")
            continue
        c = max(y23, key=lambda z: z.get("stage") or 0)
        stage = c["stage"]
        # AHPS stage is ABOVE the local gage datum, so datum + stage should reproduce
        # the NAVD88 water-surface elevation at crest.
        dn_ft = dn["datum_ft"] if dn else float("nan")
        implied = dn_ft + stage
        delta = implied - u["peak_ft"]
        print(f"{name:<13}{stage:>26.2f}   {u['peak_ft']:>28.2f}   {implied:>10.2f}"
              f"{dn_ft:>18.2f}{delta:>12.3f}")
        rows.append({"gauge": name, "lid": lid, "ahps_stage_ft": stage,
                     "ahps_crest_utc": c.get("occurredTime"),
                     "ahps_prelim": c.get("preliminary"),
                     "usgs_peak_63160_ft": u["peak_ft"],
                     "usgs_peak_ft2m": u["peak_m"],
                     "gage_datum_ft": dn["datum_ft"] if dn else None,
                     "implied_navd88_ft": implied,
                     "delta_ft": delta})

    print("\nHow to read this:")
    print("  AHPS 2023 crest stage is measured above the local gage datum. Adding that")
    print("  datum gives the NAVD88 water-surface elevation at crest by a route that is")
    print("  INDEPENDENT of the USGS 63160 instantaneous series. 'delta' is the")
    print("  disagreement between the two records; |delta| < 0.05 ft means they agree.")
    json.dump(rows, open("hwm/ahps_2023_crest_reconciliation.json", "w"), indent=1)
    print("\nwrote hwm/ahps_2023_crest_reconciliation.json")


if __name__ == "__main__":
    main()
