import json
# recompute which rtc20m tiles are currently broken by the bad zoneB overwrite
import sys, glob; sys.path.insert(0,r"_tools\pylibs")
import numpy as np, rasterio
print("current state of rise tiles in rtc20m:")
for f in sorted(glob.glob("sentinel1/rtc20m/rise_vh_seg*.tif")):
    with rasterio.open(f) as ds:
        a=ds.read(1)
    print(f"  {f.split(chr(92))[-1]:<28} fill={100*np.mean(a==-32768.0):6.1f}%")
