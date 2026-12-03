import sys, glob; sys.path.insert(0,r"_tools\pylibs")
import numpy as np, rasterio, math
from rasterio.warp import transform_bounds
# What classes actually exist, and where? Check the 0424 scene which had classes 0,1,2,3
for f in sorted(glob.glob("flood_extent/gfm/*.tif")):
    with rasterio.open(f) as ds:
        a=ds.read(1)
        u,c=np.unique(a,return_counts=True)
        d=dict(zip(u.tolist(),c.tolist()))
        print(f"{f.split('_')[2]}: {d}")
        # where are class==1 pixels, in 4326?
        m=a==1
        if m.sum():
            rows,cols=np.where(m)
            r0,r1=rows.min(),rows.max(); c0,c1=cols.min(),cols.max()
            # convert window bounds to 4326
            wb=transform_bounds(ds.crs,"EPSG:4326",
                ds.transform.c+ (c0)*20, ds.transform.f-(r1+1)*20,
                ds.transform.c+(c1+1)*20, ds.transform.f-r0*20)
            print(f"    class1 n={int(m.sum()):,} bbox4326={[round(x,2) for x in wb]}")
