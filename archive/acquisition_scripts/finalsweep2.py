import glob, os, sys
sys.path.insert(0,r"_tools\pylibs")
import numpy as np, rasterio
FILL=-32768.0
bad=[]
files=sorted(glob.glob("sentinel1/rtc/*.tif"))+sorted(glob.glob("sentinel1/rtc_utm15/*.tif"))
print(f"verifying {len(files)} RTC tiles...")
for f in files:
    try:
        with rasterio.open(f) as ds:
            a=ds.read(1)
            if ds.count<1 or a.size==0: bad.append((f,"empty"))
            uniq=np.unique(a).size
            if uniq<5: bad.append((f,f"degenerate uniq={uniq}"))
            if os.path.getsize(f)==0: bad.append((f,"0 bytes"))
    except Exception as e:
        bad.append((f,f"open failed {e}"))
print("problems:", bad if bad else "NONE")
# DEM check
for f in ["dem/dem10m/dem10m_redriver_corridor.tif","dem/dem10m/dem10m_redriver_fargo_oslo.tif"]:
    with rasterio.open(f) as ds:
        a=ds.read(1); v=a[a>-9999]
        print(f"{os.path.basename(f)}: {ds.width}x{ds.height} valid={100*v.size/a.size:.1f}% range={v.min():.1f}..{v.max():.1f} m")
