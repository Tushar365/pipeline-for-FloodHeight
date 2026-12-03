import glob, os
def s(pat): 
    fs=glob.glob(pat); return len(fs), sum(os.path.getsize(f) for f in fs)
print("IV63160", s("usgs_gauges/*_iv_63160_flood_window.rdb"))
print("IV00065", s("usgs_gauges/*_iv_00065_flood_window.rdb"))
print("DV", s("usgs_gauges/*_dv_*_dv_long.rdb"))
print("AHPS", s("hwm/ahps/*.json"))
print("GHCN9", s("weather/USW00014914.csv.gz"), s("weather/USW00014916.csv.gz"))
import itertools
gh=[f for f in glob.glob("weather/*.csv.gz")]
print("GHCN all", len(gh), sum(os.path.getsize(f) for f in gh))
print("ghcn lists", s("weather/ghcnd-*.txt"))
for f in sorted(glob.glob("hwm/*.pdf")): print("  ", os.path.getsize(f), os.path.basename(f))
