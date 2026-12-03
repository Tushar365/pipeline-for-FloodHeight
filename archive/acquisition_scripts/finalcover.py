import sys, glob, json; sys.path.insert(0,r"_tools\pylibs")
import numpy as np, rasterio
G={"Fargo":(46.8611,-96.7833),"Halstad":(47.3519,-96.8433),"GrandForks":(47.9269,-97.0289),"Oslo":(48.1939,-97.1403)}
roles=["autumn2022_reference","rise","near_crest","falling_limb","post_flood"]
from rasterio.warp import transform
print("FINAL rtc20m coverage at the 4 named gauges (using downloaded tiles):")
print(f"{'scene':<24}"+"".join(f"{k:>13}" for k in G))
state={}
for r in roles:
    files=sorted(glob.glob(f"sentinel1/rtc20m/{r}_vh_seg*.tif"))
    row=f"{r:<24}"; st={}
    for g,(lat,lon) in G.items():
        val=None
        for f in files:
            with rasterio.open(f) as ds:
                xs,ys=transform("EPSG:4326","EPSG:32614",[lon],[lat])
                try: rr,cc=ds.index(xs[0],ys[0])
                except Exception: continue
                if 0<=rr<ds.height and 0<=cc<ds.width:
                    a=ds.read(1,window=((rr,rr+1),(cc,cc+1)))
                    v=float(a[0,0])
                    if v!=-32768.0: val="ok"; break
                    val="FILL"
        row += f"{(val or 'n/a'):>13}"
        st[g]=val
    print(row); state[r]=st
json.dump(state,open("sentinel1/final_gauge_coverage.json","w"),indent=1)
print()
for r,st in state.items():
    miss=[g for g,v in st.items() if v!="ok"]
    print(f"  {r:<24} {'ALL 4 OK' if not miss else 'MISSING: '+', '.join(miss)}")
