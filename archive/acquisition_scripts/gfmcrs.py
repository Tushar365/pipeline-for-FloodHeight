import sys, glob; sys.path.insert(0,r"_tools\pylibs")
import rasterio, numpy as np
f=sorted(glob.glob("flood_extent/gfm/*20230426*.tif"))[0]
print("file:",f)
with rasterio.open(f) as ds:
    print("crs:",ds.crs)
    print("transform:",ds.transform)
    print("bounds:",ds.bounds)
    print("size:",ds.width,ds.height)
    try:
        from rasterio.warp import transform_bounds
        wb=transform_bounds(ds.crs,"EPSG:4326",*ds.bounds)
        print("bounds in 4326:",[round(x,3) for x in wb])
    except Exception as e:
        print("transform_bounds ERR:",e)
