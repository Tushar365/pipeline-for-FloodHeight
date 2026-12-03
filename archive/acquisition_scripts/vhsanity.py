import sys; sys.path.insert(0,r"_tools\pylibs")
import numpy as np, rasterio, glob
# Sanity: does VH show the expected water signature (low backscatter over river)?
f="sentinel1/rtc/near_crest_vh_seg6.tif"
FILL=-32768.0
with rasterio.open(f) as ds:
    a=ds.read(1); m=ds.read(1,window=None)
    valid=a!=FILL
    v=a[valid]
    print(f"{f}")
    print(f"  valid px: {v.size:,}")
    print(f"  percentiles: p1={np.percentile(v,1):.4f} p5={np.percentile(v,5):.4f} "
          f"p50={np.percentile(v,50):.4f} p95={np.percentile(v,95):.4f} p99={np.percentile(v,99):.4f}")
    print(f"  linear gamma0 range {v.min():.4f}..{v.max():.4f}")
    db=10*np.log10(np.clip(v,1e-6,None))
    print(f"  in dB: p5={np.percentile(db,5):.1f} p50={np.percentile(db,50):.1f} p95={np.percentile(db,95):.1f}")
    print(f"  fraction below -15 dB (candidate water): {100*np.mean(db<-15):.1f}%")
    print(f"  fraction below -20 dB: {100*np.mean(db<-20):.1f}%")
