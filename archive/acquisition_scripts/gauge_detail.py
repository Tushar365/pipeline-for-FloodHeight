#!/usr/bin/env python
"""Focused audit of Red River of the North mainstem gauge series (63160 / 00065 / 00060)."""
import sys
sys.path.insert(0, r"_tools")
from rdb import parse_rdb

WANT = ("63160", "00065", "00060")


def load():
    rows = []
    for f in (r"usgs_gauges\nwis_series_ND.rdb", r"usgs_gauges\nwis_series_MN.rdb"):
        rows.extend(parse_rdb(f)[0])
    return rows


def main():
    rows = load()
    sites = {}
    for r in rows:
        if "RED RIVER OF THE NORTH" not in r["station_nm"].upper():
            continue
        s = r["site_no"]
        d = sites.setdefault(s, {"nm": r["station_nm"], "lat": r["dec_lat_va"],
                                 "lon": r["dec_long_va"], "huc": r.get("huc_cd"),
                                 "alt": r.get("alt_va"), "altd": r.get("alt_datum_cd"),
                                 "series": []})
        if r["parm_cd"] in WANT:
            d["series"].append(r)

    # order north to south by latitude desc is wrong; river flows north so sort lat ascending
    order = sorted(sites.items(), key=lambda kv: float(kv[1]["lat"]))
    for s, d in order:
        has = sorted({r["parm_cd"] for r in d["series"]})
        flag = "63160" if "63160" in has else ("stage-only" if "00065" in has else "no-stage")
        print(f"\n{s}  {d['nm']}")
        print(f"   lat={d['lat']} lon={d['lon']} huc={d['huc']} gage_alt={d['alt']} ({d['altd']})  [{flag}]")
        if not d["series"]:
            print("   (no 63160/00065/00060 series)")
        for r in sorted(d["series"], key=lambda x: (x["parm_cd"], x["data_type_cd"], x["begin_date"])):
            print(f"     parm {r['parm_cd']} {r['data_type_cd']}/{r['stat_cd']:<6} "
                  f"{r['begin_date']} -> {r['end_date']}  n={r['count_nu']}")


if __name__ == "__main__":
    main()
