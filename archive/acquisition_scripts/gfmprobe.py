import sys, glob, math; sys.path.insert(0,r"_tools\pylibs")
import numpy as np, rasterio
G={"Fargo":(-96.7833,46.8611),"Halstad":(-96.8433,47.3519),
   "GrandForks":(-97.0289,47.9269),"Oslo":(-97.1403,48.1939)}
for f in sorted(glob.glob("flood_extent/gfm/*.tif")):
    tag=f.split("_")[2][:8]
    with rasterio.open(f) as ds:
        a=ds.read(1)
        for nm,(lon,lat) in G.items():
            c,r=ds.index(lon,lat)
            if not (0<=r<ds.height and 0<=c<ds.width):
                print(f"{tag} {nm}: gauge OUTSIDE tile (r={r},c={c})"); continue
            v=a[r,c]
            # any flood class in a +-5km box (250 px at 20m)
            box=a[max(0,r-250):r+250, max(0,c-250):c+250]
            uniq,cnt=np.unique(box,return_counts=True)
            print(f"{tag} {nm:<11} at-gauge={v} box classes={dict(zip(uniq.tolist(),cnt.tolist()))}")
