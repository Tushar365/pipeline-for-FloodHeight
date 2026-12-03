import sys, urllib.request; sys.path.insert(0,r"_tools\pylibs")
import rasterio, numpy as np, io
UA="Mozilla/5.0"
API="https://planetarycomputer.microsoft.com/api/data/v1/item"
tests={
 "rise_001533_utm14":"S1A_IW_GRDH_1SDV_20230414T001533_20230414T001552_048085_05C7C2_rtc",
 "rise_001508_utm15":"S1A_IW_GRDH_1SDV_20230414T001508_20230414T001533_048085_05C7C2_rtc",
 "crest_001533_utm14":"S1A_IW_GRDH_1SDV_20230426T001533_20230426T001608_048260_05CDA0_rtc",
}
print("Oslo box with DIFFERENT box shapes (fill depends on the requested bbox):")
for nm,item in tests.items():
    for (lo,hi,lat0,lat1,tag) in ((-97.35,-97.00,48.15,48.24,"wide 0.35x0.09"),
                                  (-97.20,-97.08,48.175,48.215,"narrow 0.12x0.04")):
        q=f"collection=sentinel-1-rtc&item={item}&assets=vh&asset_as_band=true&width=40&height=40"
        u=f"{API}/bbox/{lo},{lat0},{hi},{lat1}.tif?{q}"
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=120).read()
            with rasterio.open(io.BytesIO(b)) as ds:
                a=ds.read(1); bnds=ds.bounds
            print(f"  {nm:<20} {tag:<16} fill={100*np.mean(a==-32768.0):6.1f}% bounds={tuple(round(x,2) for x in bnds)}")
        except Exception as e:
            print(f"  {nm:<20} {tag:<16} ERR {e}")
