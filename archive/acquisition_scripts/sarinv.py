import glob, hashlib, json, os
def sha(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for b in iter(lambda: f.read(1<<20), b""): h.update(b)
    return h.hexdigest()
rows=[]
for pat in ("sentinel1/rtc/*.tif","sentinel1/rtc_utm15/*.tif","dem/dem10m/*.tif"):
    for f in sorted(glob.glob(pat)):
        rows.append({"path":f.replace("\\\\","/"),"bytes":os.path.getsize(f),"sha256":sha(f)})
tot=sum(r["bytes"] for r in rows)
json.dump({"n_files":len(rows),"total_bytes":tot,"files":rows},
          open("_logs/sar_dem_inventory.json","w"), indent=1)
print(f"{len(rows)} files, {tot:,} bytes")
for r in rows[:3]+rows[-2:]: print(f"  {r['bytes']:>12,}  {r['sha256'][:16]}  {r['path']}")
