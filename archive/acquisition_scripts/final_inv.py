import glob, os, sys
sys.path.insert(0,r"_tools\pylibs")
import numpy as np, rasterio
print("=== FINAL RTC INVENTORY ===")
tot=0; n=0
roles=["autumn2022_reference","rise","near_crest","falling_limb","post_flood"]
for r in roles:
    files=sorted(glob.glob(f"sentinel1/rtc/{r}_*.tif"))+sorted(glob.glob(f"sentinel1/rtc_utm15/{r}_*.tif"))
    b=sum(os.path.getsize(f) for f in files)
    tot+=b; n+=len(files)
    print(f"  {r:<22} {len(files):>2} files  {b:>12,} bytes")
print(f"  {'TOTAL':<22} {n:>2} files  {tot:>12,} bytes ({tot/1e6:.1f} MB)")
print()
print("=== DEM INVENTORY ===")
for f in ["dem/dem10m/dem10m_redriver_corridor.tif","dem/dem10m/dem10m_redriver_fargo_oslo.tif"]:
    with rasterio.open(f) as ds:
        print(f"  {os.path.basename(f):<42} {os.path.getsize(f):>12,} B  {ds.width}x{ds.height} {ds.crs}")
blocks=glob.glob("dem/dem10m/blk_*.tif")
print(f"  intermediate blocks: {len(blocks)} files, {sum(os.path.getsize(b) for b in blocks):,} bytes")
