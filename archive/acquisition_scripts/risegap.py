import sys, urllib.request; sys.path.insert(0,r"_tools\pylibs")
import rasterio, numpy as np, io
UA="Mozilla/5.0"
API="https://planetarycomputer.microsoft.com/api/data/v1/item"
rise="S1A_IW_GRDH_1SDV_20230414T001533_20230414T001552_048085_05C7C2_rtc"
crest="S1A_IW_GRDH_1SDV_20230426T001533_20230426T001608_048260_05CDA0_rtc"
# probe a ladder of small boxes going north near the river at Oslo lon
print("Probing northward at Oslo longitude (-97.14), 0.05 deg tall boxes:")
for lat in (48.10,48.16,48.19,48.22,48.25,48.28):
    lo,hi=-97.20,-97.08
    for nm,item in (("rise",rise),("crest",crest)):
        q=(f"collection=sentinel-1-rtc&item={item}&assets=vh&asset_as_band=true"
           f"&width=60&height=60")
        u=f"{API}/bbox/{lo},{lat-0.02},{hi},{lat+0.02}.tif?{q}"
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=120).read()
            with rasterio.open(io.BytesIO(b)) as ds:
                a=ds.read(1)
            fill=100*np.mean(a==-32768.0)
            print(f"  lat {lat:.2f} {nm:<6} fill={fill:6.1f}%")
        except Exception as e:
            print(f"  lat {lat:.2f} {nm:<6} ERR {e}")
