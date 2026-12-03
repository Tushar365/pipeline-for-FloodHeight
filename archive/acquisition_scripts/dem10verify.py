import sys; sys.path.insert(0,r"_tools\pylibs")
import numpy as np, rasterio
f="dem/dem10m/dem10m_redriver_fargo_oslo.tif"
with rasterio.open(f) as ds:
    print("size",ds.width,"x",ds.height,"px =",f"{ds.width*ds.height/1e6:.1f} Mpx")
    print("crs",ds.crs,"nodata",ds.nodata)
    print("res deg",ds.res)
    import math
    lat=47.4
    print(f"res metres: {ds.res[1]*111320:.2f} m (lat) x {ds.res[0]*111320*math.cos(math.radians(lat)):.2f} m (lon)")
    print("bounds",ds.bounds)
    print("file size",__import__("os").path.getsize(f))
    # check a known gauge point: Fargo gage alt 862.70 ft NAVD88 = 262.95 m
    from rasterio.warp import transform as wt
    for nm,(lon,lat2),exp in (("Fargo",(-96.7833,46.8611),262.95),
                              ("Halstad",(-96.8433,47.3519),252.15),
                              ("GrandForks",(-97.0289,47.9269),237.74),
                              ("Oslo",(-97.1403,48.1939),235.83)):
        c,r=~ds.transform*(lon,lat2)
        c=int(c); r=int(r)
        a=ds.read(1,window=((r-2,r+3),(c-2,c+3)))
        print(f"  {nm:<11} DEM@gage={np.nanmean(a):8.2f} m   gage datum(NAVD88)={exp:8.2f} m   diff={np.nanmean(a)-exp:+7.2f} m")
