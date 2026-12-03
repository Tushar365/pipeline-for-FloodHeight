import sys, re
sys.path.insert(0, r"_tools")
from rdb import parse_rdb

rows, hdr = parse_rdb(r"usgs_gauges\nwis_series_ND.rdb")
print("ND series rows:", len(rows))
print("cols:", hdr)
# find 63160 series
s63160 = [r for r in rows if r.get("parm_cd")=="63160"]
print("ND 63160 series:", len(s63160))
for r in s63160[:40]:
    print(" ", r["site_no"], "|", r["station_nm"][:60], "|", r.get("data_type_cd"), "|", r.get("begin_date"), "->", r.get("end_date"), "|", r.get("count_nu"))
