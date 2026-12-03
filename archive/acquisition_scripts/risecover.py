import sys, urllib.request; sys.path.insert(0,r"_tools\pylibs")
import rasterio, numpy as np, io
UA="Mozilla/5.0"
API="https://planetarycomputer.microsoft.com/api/data/v1/item"
items={
 "rise_utm14":"S1A_IW_GRDH_1SDV_20230414T001533_20230414T001552_048085_05C7C2_rtc",
 "rise_utm15":"S1A_IW_GRDH_1SDV_20230414T001508_20230414T001533_048085_05C7C2_rtc",
}
print("Does ANY item cover Grand Forks (47.9269) and Oslo (48.1939) for 2023-04-14?")
for nm,item in items.items():
    for label,lat in (("GrandForks",47.9269),("Oslo",48.1939)):
        q=f"collection=sentinel-1-rtc&item={item}&assets=vh&asset_as_band=true&width=60&height=60"
        u=f"{API}/bbox/-97.20,{lat-0.02},-97.08,{lat+0.02}.tif?{q}"
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=120).read()
            with rasterio.open(io.BytesIO(b)) as ds: a=ds.read(1)
            print(f"  {nm:<11} {label:<11} fill={100*np.mean(a==-32768.0):6.1f}%  uniq={np.unique(a).size}")
        except Exception as e:
            print(f"  {nm:<11} {label:<11} ERR {e}")
print()
print("Also check whether some OTHER acquisition covers 2023-04-14 ascent north of 47.85")
