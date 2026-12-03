#!/usr/bin/env python
"""Identify Red River of the North MAINSTEM gauges by NWIS station name, and audit 63160."""
import sys
sys.path.insert(0, r"_tools")
from rdb import parse_rdb

MAINSTEM_PATTERNS = [
    "RED RIVER OF THE NORTH",
    "RED RIVER OF THE",           # some stations use variants
]

TRIBUTARY_NAMES = ("WILD RICE", "SHEYENNE", "MAPLE", "MAUVAIS", "PELICAN",
                   "BOIS DE SIOUX", "OTTER TAIL", "BUFFALO", "SNAKE", "GOOSE",
                   "PARK", "TONGUE", "PEMBINA", "FOREST", "ROSEAU", "TWO RIVERS")


def load():
    allrows = []
    for f in (r"usgs_gauges\nwis_series_ND.rdb", r"usgs_gauges\nwis_series_MN.rdb"):
        rows, _ = parse_rdb(f)
        allrows.extend(rows)
        print(f, len(rows), file=sys.stderr)
    return allrows


def main():
    rows = load()
    # collapse to per-site info
    sites = {}
    for r in rows:
        s = r["site_no"]
        d = sites.setdefault(s, {"station_nm": r["station_nm"], "lat": r["dec_lat_va"],
                                 "lon": r["dec_long_va"], "datum": r["dec_coord_datum_cd"],
                                 "alt_va": r.get("alt_va"), "alt_datum": r.get("alt_datum_cd"),
                                 "huc": r.get("huc_cd"), "parms": {}})
        key = (r["parm_cd"], r["data_type_cd"], r.get("stat_cd"))
        d["parms"][key] = (r.get("begin_date"), r.get("end_date"), r.get("count_nu"))
    print("total sites:", len(sites), file=sys.stderr)

    hits = []
    for s, d in sites.items():
        nm = d["station_nm"].upper()
        if any(p in nm for p in MAINSTEM_PATTERNS):
            hits.append((s, d))
    print(f"mainstem name matches: {len(hits)}")

    hits.sort(key=lambda x: x[0])
    print(f"\n{'site_no':<12} {'lat':<10} {'lon':<11} {'63160':<32} {'00065':<24} station")
    print("-" * 150)
    for s, d in hits:
        p63160 = [(k, v) for k, v in d["parms"].items() if k[0] == "63160"]
        p00065 = [(k, v) for k, v in d["parms"].items() if k[0] == "00065"]
        def fmt(lst):
            if not lst:
                return "-- none --"
            k, v = lst[0]
            return f"{k[1]}/{k[2]} {v[0]}..{v[1]}"
        print(f"{s:<12} {d['lat']:<10} {d['lon']:<11} {fmt(p63160):<32} {fmt(p00065):<24} {d['station_nm'][:52]}")

    # also list which parm codes appear overall for mainstem
    print("\nAll param codes present on mainstem sites:")
    pc = {}
    for s, d in hits:
        for k in d["parms"]:
            pc[k[0]] = pc.get(k[0], 0) + 1
    for k in sorted(pc):
        print("  ", k, pc[k])


if __name__ == "__main__":
    main()
