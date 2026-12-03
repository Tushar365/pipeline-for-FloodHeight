import sys, glob; sys.path.insert(0,r"_tools\pylibs")
import numpy as np, rasterio
# Use the ACTUAL downloaded 20m tiles - ground truth, no bbox subtleties.
G={"Fargo":(46.8611,-96.7833),"Halstad":(47.3519,-96.8433),
   "GrandForks":(47.9269,-97.0289),"Oslo":(48.1939,-97.1403)}
roles=["autumn2022_reference","rise","near_crest","falling_limb","post_flood"]
print("Checking downloaded rtc20m tiles at each gauge (fill=-32768):")
print(f"{'scene':<24}" + "".join(f"{k:>12}" for k in G))
for r in roles:
    files=sorted(glob.glob(f"sentinel1/rtc20m/{r}_vh_seg*.tif"))
    row=f"{r:<24}"
    for g,(lat,lon) in G.items():
        val=None
        for f in files:
            with rasterio.open(f) as ds:
                from rasterio.warp import transform
                xs,ys=transform("EPSG:4326","EPSG:32614",[lon],[lat])
                try:
                    row_,col_=ds.index(xs[0],ys[0])
                except Exception:
                    continue
                if 0<=row_<ds.height and 0<=col_<ds.width:
                    a=ds.read(1,window=((row_,row_+1),(col_,col_+1)))
                    v=float(a[0,0])
                    if v!=-32768.0:
                        val=v; break
                    elif val is None:
                        val=-32768.0
        row += f"{('%.3f'%val if val not in (None,-32768.0) else ('FILL' if val==-32768.0 else 'n/a')):>12}"
    print(row)
