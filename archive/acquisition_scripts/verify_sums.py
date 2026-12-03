# Verify every sum quoted in the manifest
import json, glob, os
def tot(pat): 
    fs=glob.glob(pat); return len(fs), sum(os.path.getsize(f) for f in fs)
checks=[]
for label,pat in [
 ("IV 63160 (11)", "usgs_gauges/*_iv_63160_flood_window.rdb"),
 ("IV 00065 (11)", "usgs_gauges/*_iv_00065_flood_window.rdb"),
 ("DV 00065+00060 (20)", "usgs_gauges/*_dv_*_dv_long.rdb"),
 ("NWIS catalogues (2)", "usgs_gauges/nwis_series_*.rdb"),
 ("AHPS (8)", "hwm/ahps/*.json"),
 ("GHCN (9)", "weather/US*.csv.gz"),
]:
    n,b=tot(pat); checks.append((label,n,b)); print(f"{label:<24}{n:>4} files {b:>15,}")
n,b=tot("weather/U*C*.csv.gz"); print(f"{'GHCN all 9':<24}{n:>4} files {b:>15,}")
n,b=tot("dem/tiles/*.tif"); print(f"{'DEM tiles':<24}{n:>4} files {b:>15,}")
n,b=tot("dem/tiles/*.tif"); print(f"{'DEM + pilot':<24}{n:>4} files {b+4106357:>15,}")
n,b=tot("hwm/*.pdf"); print(f"{'NWS+SWC pdfs':<24}{n:>4} files {b:>15,}")
n,b=tot("flood_extent/gfm/*.tif"); print(f"{'GFM':<24}{n:>4} files {b:>15,}")
n,b=tot("context/nhd_*.geojson"); print(f"{'NHD':<24}{n:>4} files {b:>15,}")
n,b=tot("context/govunits_*.geojson"); print(f"{'govunits':<24}{n:>4} files {b:>15,}")
