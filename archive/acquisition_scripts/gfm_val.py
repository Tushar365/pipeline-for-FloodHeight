import sys; sys.path.insert(0,r"_tools\pylibs")
import numpy as np, glob, os
import tifffile
# GFM azimuthal equidistant: pixel 20 m, tie (-100W,90N) -> for zone E081N042T3
# crop a window around the reach; simplest: histogram whole tile + a central window
for p in sorted(glob.glob("flood_extent/gfm/*.tif")):
    a = tifffile.imread(p)
    vals,counts = np.unique(a, return_counts=True)
    d = dict(zip(vals.tolist(), counts.tolist()))
    print(f"{os.path.basename(p)}: shape={a.shape} dtype={a.dtype}")
    print(f"   class counts: {d}")
    # what fraction is flood?
    tot=a.size
    for k,v in d.items():
        print(f"     value {k}: {v:,} px ({100*v/tot:.4f}%)")
