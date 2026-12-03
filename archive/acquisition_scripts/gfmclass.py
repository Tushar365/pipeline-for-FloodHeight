import sys, glob; sys.path.insert(0,r"_tools\pylibs")
import numpy as np, rasterio
from rasterio.warp import transform_bounds
for f in sorted(glob.glob("flood_extent/gfm/*.tif")):
    tag=f.split("_")[2][:8]
    with rasterio.open(f) as ds:
        a=ds.read(1)
        for cls in (1,2,3):
            m=a==cls
            if m.sum()==0: continue
            rows,cols=np.where(m)
            wb=transform_bounds(ds.crs,"EPSG:4326",
                ds.transform.c+cols.min()*20, ds.transform.f-(rows.max()+1)*20,
                ds.transform.c+(cols.max()+1)*20, ds.transform.f-rows.min()*20)
            print(f"{tag} class{cls}: n={int(m.sum()):>9,} bbox4326={[round(x,2) for x in wb]}")
