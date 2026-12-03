import json, sys
sys.path.insert(0,r"_tools\pylibs")
import numpy as np
# reconstruct the seg1 request exactly as get_rtc.py did, and inspect the response
plan=json.load(open("sentinel1/final_acquisition_plan.json"))
seg=plan["segments"][0]
print("seg1:",seg)
import urllib.request, urllib.parse
UA="Mozilla/5.0"
item="S1A_IW_GRDH_1SDV_20230426T001533_20230426T001608_048260_05CDA0_rtc"
bb=seg["bbox_lonlat"]; wpx,hpx=seg["px_20m"]
q=(f"collection=sentinel-1-rtc&item={item}&assets=vh&asset_as_band=true"
   f"&dst_crs=EPSG:32614&width={wpx}&height={hpx}&return_mask=true")
url=("https://planetarycomputer.microsoft.com/api/data/v1/item/bbox/"
     f"{bb[0]},{bb[1]},{bb[2]},{bb[3]}.tif?{q}")
with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":UA}),timeout=300) as r:
    b=r.read()
open("seg1_dbg.tif","wb").write(b)
import rasterio
with rasterio.open("seg1_dbg.tif") as ds:
    a=ds.read(1); m=ds.read_masks(1)
    print("size",ds.width,ds.height,"bands",ds.count,"crs",ds.crs)
    print("bounds",ds.bounds)
    print("nodata",ds.nodata)
    print("unique values:",np.unique(a)[:10],"count",np.unique(a).size)
    print("min",a.min(),"max",a.max())
    print("mask unique:",np.unique(m),"valid%",100*m.mean()/255)
    print("frac zero:",100*np.mean(a==0))
