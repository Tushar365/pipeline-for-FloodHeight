import glob, os
import sys; sys.path.insert(0,r"_tools\pylibs")
import rasterio
roles=["autumn2022_reference","rise","near_crest","falling_limb","post_flood"]
print("Per-segment grid identity ACROSS the 5 scenes (the property that matters):")
allok=True
for si in (2,3,4,5,6):
    keys={}
    for r in roles:
        f=f"sentinel1/rtc/{r}_vh_seg{si}.tif"
        with rasterio.open(f) as ds:
            keys[r]=(ds.width,ds.height,
                     tuple(round(v,4) for v in ds.transform)[:6],str(ds.crs))
    uniq=set(keys.values())
    ok = len(uniq)==1
    allok &= ok
    print(f"  seg{si}: {'IDENTICAL' if ok else 'DIFFER'}  -> {list(uniq)[0] if ok else uniq}")
print(f"\nALL segments consistent across scenes: {allok}")
# VV vs VH across all
vvok=True
for si in (2,3,4,5,6):
    for r in roles:
        with rasterio.open(f"sentinel1/rtc/{r}_vh_seg{si}.tif") as a, \
             rasterio.open(f"sentinel1/rtc/{r}_vv_seg{si}.tif") as b:
            if (a.width,a.height,a.transform)!=(b.width,b.height,b.transform):
                vvok=False; print("  VV/VH mismatch",r,si)
print("VV and VH share grids everywhere:",vvok)
# segment adjacency in northing
print("\nSegment northing bands (EPSG:32614), check for gaps/overlaps:")
prev=None
for si in (2,3,4,5,6):
    with rasterio.open(f"sentinel1/rtc/near_crest_vh_seg{si}.tif") as ds:
        b=ds.bounds
        gap = None if prev is None else b.bottom-prev
        print(f"  seg{si}: N {b.bottom:.0f}..{b.top:.0f}  E {b.left:.0f}..{b.right:.0f}  "
              f"adjacency_vs_prev={gap if gap is None else round(gap,1)}")
        prev=b.top
