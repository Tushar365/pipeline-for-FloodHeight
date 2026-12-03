import sys, urllib.request; sys.path.insert(0,r"_tools\pylibs")
import rasterio, numpy as np, io
UA="Mozilla/5.0"
API="https://planetarycomputer.microsoft.com/api/data/v1/item"
rise="S1A_IW_GRDH_1SDV_20230414T001533_20230414T001552_048085_05C7C2_rtc"
print("Latitude bisect at the river (lon -97.03 to -97.00, GF area) and at -96.80 (Fargo):")
for lonc,label in ((-97.03,"GrandForks lon"),(-96.78,"Fargo lon")):
    print(f"\n-- {label} --")
    for lat in np.arange(47.70,48.05,0.025):
        q=f"collection=sentinel-1-rtc&item={rise}&assets=vh&asset_as_band=true&width=20&height=20"
        u=f"{API}/bbox/{lonc-0.01:.3f},{lat-0.012:.3f},{lonc+0.01:.3f},{lat+0.012:.3f}.tif?{q}"
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=120).read()
            with rasterio.open(io.BytesIO(b)) as ds: a=ds.read(1)
            f=100*np.mean(a==-32768.0)
            print(f"  {lat:6.3f} fill={f:6.1f}%")
        except Exception as e:
            print(f"  {lat:6.3f} ERR {e}")
