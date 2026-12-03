import glob, json
import sys; sys.path.insert(0,r"_tools\pylibs")
import rasterio
# 1) are all scene grids IDENTICAL? (key property for change detection)
ref=None; ident=True
for f in sorted(glob.glob("sentinel1/rtc/*_vh_seg*.tif")):
    with rasterio.open(f) as ds:
        key=(ds.width,ds.height,tuple(round(x,4) for x in ds.transform)[:6],str(ds.crs))
    if ref is None: ref=(key,f)
    elif key!=ref[0]:
        ident=False; print("MISMATCH",f,"\n   ",key,"\n   vs",ref[0])
print("all VH grids identical:",ident)
print("reference:",ref[1]); print("   ",ref[0])
# 2) VV vs VH same grid?
for role in ("near_crest",):
    for si in (2,6):
        a=f"sentinel1/rtc/{role}_vh_seg{si}.tif"; b=f"sentinel1/rtc/{role}_vv_seg{si}.tif"
        with rasterio.open(a) as da, rasterio.open(b) as db:
            print(f"{role} seg{si} VH/VV same grid:", (da.width,da.height,da.transform)==(db.width,db.height,db.transform))
