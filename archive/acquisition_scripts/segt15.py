import json, sys, urllib.request
sys.path.insert(0,r"_tools\pylibs")
import numpy as np, rasterio, io
UA="Mozilla/5.0"
API="https://planetarycomputer.microsoft.com/api/data/v1/item"
# the UTM-15 item for the same acquisition
item15="S1A_IW_GRDH_1SDV_20230426T001533_20230426T001533_048260_05CDA0_rtc"
# from search: ..._20230426T001508_20230426T001533_048260_05CDA0_rtc (epsg 32615)
item15="S1A_IW_GRDH_1SDV_20230426T001508_20230426T001533_048260_05CDA0_rtc"
# seg1 bbox from plan
plan=json.load(open("sentinel1/final_acquisition_plan.json"))
bb=plan["segments"][0]["bbox_lonlat"]
w,h=plan["segments"][0]["px_20m"]
q=(f"collection=sentinel-1-rtc&item={item15}&assets=vh&asset_as_band=true"
   f"&width={w}&height={h}&return_mask=true")
url=f"{API}/bbox/{bb[0]},{bb[1]},{bb[2]},{bb[3]}.tif?{q}"
try:
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":UA}),timeout=300) as r:
        b=r.read()
    print("HTTP 200",len(b),"bytes")
    with rasterio.open(io.BytesIO(b)) as ds:
        a=ds.read(1)
        print("crs",ds.crs,"size",ds.width,ds.height)
        print("bounds",ds.bounds)
        FILL=-32768.0
        print(f"fill frac: {100*np.mean(a==FILL):.1f}%")
        v=a[a!=FILL]
        if v.size: print(f"valid range {v.min():.4f}..{v.max():.4f} uniq={np.unique(a).size}")
except Exception as e:
    print("ERR",type(e).__name__,e)
    if hasattr(e,"read"): print(e.read()[:300])
