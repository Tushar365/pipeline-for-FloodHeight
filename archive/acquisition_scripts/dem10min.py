import sys; sys.path.insert(0,r"_tools\pylibs")
import numpy as np, rasterio, math
f="dem/dem10m/dem10m_redriver_fargo_oslo.tif"
GAUGES={"Fargo":(-96.7833,46.8611,262.95),"Halstad":(-96.8433,47.3519,252.15),
        "GrandForks":(-97.0289,47.9269,237.74),"Oslo":(-97.1403,48.1939,235.83)}
with rasterio.open(f) as ds:
    A=ds.read(1)
    for nm,(lon,lat,exp) in GAUGES.items():
        c,r=~ds.transform*(lon,lat); c=int(c); r=int(r)
        # local minimum in +-300 m (river bed / low water channel)
        # 300 m ~ 43 px lat, 29 px lon
        win=A[max(0,r-45):r+45, max(0,c-30):c+30]
        w=win[win>-9999]
        print(f"{nm:<11} gage_datum={exp:7.2f}  DEM@pt={A[r,c]:7.2f}  "
              f"DEM_min(300m)={w.min():7.2f}  diff_vs_datum={w.min()-exp:+6.2f} m")
