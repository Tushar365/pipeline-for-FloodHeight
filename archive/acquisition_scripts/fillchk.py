import glob, os, sys
sys.path.insert(0,r"_tools\pylibs")
import numpy as np, rasterio
FILL=-32768.0
print("Fill (-32768) fraction per tile, and whether Fargo/Halstad/GF/Oslo fall on real data:")
G={"Fargo":(5192114.4,668959.5),"Halstad":(5246526.0,662881.6),
   "GrandForks":(5310055.9,647239.9),"Oslo":(5339523.9,638202.0)}
for si in (2,3,4,5,6):
    f=f"sentinel1/rtc/near_crest_vh_seg{si}.tif"
    with rasterio.open(f) as ds:
        a=ds.read(1); b=ds.bounds; T=ds.transform
        fill=100*np.mean(a==FILL)
        print(f"  seg{si}: fill={fill:5.2f}%  N {b.bottom:.0f}..{b.top:.0f}")
        for n,(y,x) in G.items():
            if b.left<=x<=b.right and b.bottom<=y<=b.top:
                col=int((x-T.c)/T.a); row=int((y-T.f)/T.e)
                col=max(0,min(ds.width-1,col)); row=max(0,min(ds.height-1,row))
                v=a[row,col]
                print(f"      {n:<11} px=({row},{col}) value={v:.3f} {'FILL!' if v==FILL else 'real data'}")
