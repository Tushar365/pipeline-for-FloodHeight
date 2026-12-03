import sys, glob, math; sys.path.insert(0,r"_tools\pylibs")
import numpy as np, rasterio
from rasterio.warp import transform_bounds
G={"Fargo":(-96.7833,46.8611),"Halstad":(-96.8433,47.3519),
   "GrandForks":(-97.0289,47.9269),"Oslo":(-97.1403,48.1939)}
HALF=12000.0
for f in sorted(glob.glob("flood_extent/gfm/*.tif")):
    tag=f.split("_")[2][:8]
    with rasterio.open(f) as ds:
        a=ds.read(1)
        for cls in (1,2,3):
            m=a==cls
            if m.sum()==0: continue
            for nm,(lon,lat) in G.items():
                dlon=HALF/(111320*math.cos(math.radians(lat))); dlat=HALF/111320
                # gauge -> source pixel
                c,r=ds.index(lon,lat)
                dc=int(dlon/ (20/(111320*math.cos(math.radians(lat)))) )
                dc=int(dlon*111320*math.cos(math.radians(lat))/20)
                dr=int(dlat*111320/20)
                sub=m[max(0,r-dr):r+dr, max(0,c-dc):c+dc]
                n=int(sub.sum())
                if n>200:
                    cols=np.where(sub.any(axis=0))[0]
                    ew_m=(cols.max()-cols.min()+1)*20
                    print(f"{tag} class{cls} {nm:<11} px={n:>6,} E-W={ew_m/1000:5.2f} km")
