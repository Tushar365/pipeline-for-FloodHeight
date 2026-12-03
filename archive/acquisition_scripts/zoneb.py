import sys, urllib.request; sys.path.insert(0,r"_tools\pylibs")
import rasterio, numpy as np, io
UA="Mozilla/5.0"
API="https://planetarycomputer.microsoft.com/api/data/v1/item"
# The 001317-001342 variants are the SAME orbit-12 descending acquisition, other UTM zone
cands=[
 ("0410 desc r12 zoneB","S1A_IW_GRDH_1SDV_20230410T124252_20230410T124317_048034_05C617_rtc"),
 ("0422 desc r12 zoneB","S1A_IW_GRDH_1SDV_20230422T124252_20230422T124317_048209_05CBF0_rtc"),
 ("0414 asc r63 zoneB","S1A_IW_GRDH_1SDV_20230414T001508_20230414T001533_048085_05C7C2_rtc"),
]
G={"Fargo":(46.8611,-96.7833),"Halstad":(47.3519,-96.8433),"GrandForks":(47.9269,-97.0289),"Oslo":(48.1939,-97.1403)}
print(f"{'candidate':<24}"+"".join(f"{k:>12}" for k in G))
for nm,item in cands:
    row=f"{nm:<24}"
    for g,(lat,lon) in G.items():
        q=f"collection=sentinel-1-rtc&item={item}&assets=vh&asset_as_band=true&width=24&height=24"
        u=f"{API}/bbox/{lon-0.006},{lat-0.006},{lon+0.006},{lat+0.006}.tif?{q}"
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=180).read()
            with rasterio.open(io.BytesIO(b)) as ds: a=ds.read(1)
            row += f"{f'{100*np.mean(a==-32768.0):.0f}%':>12}"
        except Exception as e:
            row += f"{'ERR':>12}"
    print(row)
