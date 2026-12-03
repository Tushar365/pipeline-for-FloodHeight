import json, sys
sys.path.insert(0,r"_tools")
from dem_coverage import utm_forward, CENTRELINE, head, BUCKET, REACH_NAMES
import itertools

pts=[(CENTRELINE[i], REACH_NAMES[i-3]) for i in range(3,len(CENTRELINE))]
projs=["MN_RedRiver_D23","ND_3DEPProcessing_D22"]
for buf in (1000,2000,3000):
    cells=set()
    for (lon,lat),nm in pts:
        e,n=utm_forward(lon,lat)
        for de in (-buf,0,buf):
            for dn in (-buf,0,buf):
                cells.add((int((e+de)//10000),int((n+dn)//10000)))
    total=0; tiles=0; missing=[]
    for X,Y in sorted(cells):
        ok=False
        for p in projs:
            name=f"USGS_1M_14_x{X}y{Y}_{p}.tif"
            st,sz=head(BUCKET+f"StagedProducts/Elevation/1m/Projects/{p}/TIFF/{name}")
            if st==200 and sz>0:
                total+=sz; tiles+=1; ok=True; break
        if not ok: missing.append((X,Y))
    print(f"buffer {buf:>5} m -> {tiles:3d} tiles, {total:>12,} bytes ({total/1e9:.2f} GB), missing={missing}")
