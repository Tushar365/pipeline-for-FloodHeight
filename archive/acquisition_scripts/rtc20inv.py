import glob, hashlib, json, os
def sha(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for b in iter(lambda: f.read(1<<20), b""): h.update(b)
    return h.hexdigest()
tot=0; n=0
for f in sorted(glob.glob("sentinel1/rtc20m/*.tif")):
    tot+=os.path.getsize(f); n+=1
print(f"rtc20m: {n} files, {tot:,} bytes ({tot/1e6:.1f} MB)")
import collections
roles=collections.defaultdict(int)
for f in glob.glob("sentinel1/rtc20m/*.tif"):
    b=os.path.basename(f)
    for r in ("autumn2022_reference","rise","near_crest","falling_limb","post_flood"):
        if b.startswith(r): roles[r]+=os.path.getsize(f)
for r,v in roles.items(): print(f"  {r:<24}{v:>12,} B  ({v/8/1e6:.1f} MB/scene if /2 bands)")
