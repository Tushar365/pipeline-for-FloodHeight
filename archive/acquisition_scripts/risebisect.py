import sys, urllib.request; sys.path.insert(0,r"_tools\pylibs")
import rasterio, numpy as np, io
UA="Mozilla/5.0"
API="https://planetarycomputer.microsoft.com/api/data/v1/item"
rise="S1A_IW_GRDH_1SDV_20230414T001533_20230414T001552_048085_05C7C2_rtc"
print("Bisecting the northern limit of usable data in the RISE scene:")
print(f"{'lat':>7} {'fill%':>7}")
last_good=None
for lat in np.arange(47.60,48.30,0.05):
    lo,hi=-97.20,-97.08
    q=(f"collection=sentinel-1-rtc&item={rise}&assets=vh&asset_as_band=true&width=60&height=60")
    u=f"{API}/bbox/{lo},{lat-0.025:.3f},{hi},{lat+0.025:.3f}.tif?{q}"
    try:
        b=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=120).read()
        with rasterio.open(io.BytesIO(b)) as ds: a=ds.read(1)
        fill=100*np.mean(a==-32768.0)
        tag=""
        if fill<50: last_good=lat
        print(f"{lat:7.2f} {fill:7.1f} {tag}")
    except Exception as e:
        print(f"{lat:7.2f} ERR {e}")
print(f"\nlast latitude with usable data: {last_good:.2f}")
if last_good: print(f"Oslo is at 48.1939 -> shortfall = {(48.1939-last_good)*111.32:.1f} km")
