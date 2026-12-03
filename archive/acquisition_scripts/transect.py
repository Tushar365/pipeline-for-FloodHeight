import sys, urllib.request; sys.path.insert(0,r"_tools\pylibs")
import rasterio, numpy as np, io
UA="Mozilla/5.0"
API="https://planetarycomputer.microsoft.com/api/data/v1/item"
rise="S1A_IW_GRDH_1SDV_20230414T001533_20230414T001552_048085_05C7C2_rtc"
print("Fine lon transect at Oslo latitude 48.1939 (river at -97.1403):")
print(f"{'lon':>9} {'fill%':>7}")
for lon in np.arange(-97.30,-97.00,0.02):
    q=f"collection=sentinel-1-rtc&item={rise}&assets=vh&asset_as_band=true&width=20&height=20"
    u=f"{API}/bbox/{lon-0.01:.3f},48.183,{lon+0.01:.3f},48.205.tif?{q}"
    try:
        b=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=120).read()
        with rasterio.open(io.BytesIO(b)) as ds: a=ds.read(1)
        f=100*np.mean(a==-32768.0)
        mark=" <-- RIVER/OSLO" if abs(lon+97.1403)<0.012 else ""
        print(f"{lon:9.3f} {f:7.1f}{mark}")
    except Exception as e:
        print(f"{lon:9.3f} ERR {e}")
