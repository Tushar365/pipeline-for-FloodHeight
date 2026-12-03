import sys, urllib.request; sys.path.insert(0,r"_tools\pylibs")
import rasterio, numpy as np, io
UA="Mozilla/5.0"
API="https://planetarycomputer.microsoft.com/api/data/v1/item"
G={"Fargo":(46.8611,-96.7833),"Halstad":(47.3519,-96.8433),
   "GrandForks":(47.9269,-97.0289),"Oslo":(48.1939,-97.1403)}
# Candidate rise substitutes that reach Oslo. Test with a SMALL box (±0.004 deg)
cands=[
 ("0414 asc r63 utm14","S1A_IW_GRDH_1SDV_20230414T001533_20230414T001552_048085_05C7C2_rtc"),
 ("0410 desc r12 utm14","S1A_IW_GRDH_1SDV_20230410T124317_20230410T124342_048034_05C617_rtc"),
 ("0422 desc r12 utm14","S1A_IW_GRDH_1SDV_20230422T124317_20230422T124342_048209_05CBF0_rtc"),
 ("0417 desc r114","S1A_IW_GRDH_1SDV_20230417T123448_20230417T123508_048136_05C989_rtc"),
]
print("Small-box (±0.004 deg) fill test — the reliable way:")
print(f"{'candidate':<22}"+"".join(f"{k:>12}" for k in G))
for nm,item in cands:
    row=f"{nm:<22}"
    for g,(lat,lon) in G.items():
        q=f"collection=sentinel-1-rtc&item={item}&assets=vh&asset_as_band=true&width=20&height=20"
        u=f"{API}/bbox/{lon-0.004},{lat-0.004},{lon+0.004},{lat+0.004}.tif?{q}"
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=180).read()
            with rasterio.open(io.BytesIO(b)) as ds: a=ds.read(1)
            f=100*np.mean(a==-32768.0)
            row+=f"{f'{f:.0f}%':>12}"
        except Exception as e:
            row+=f"{'ERR':>12}"
    print(row)
