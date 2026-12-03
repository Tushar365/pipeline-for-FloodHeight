import json, os
inv=json.load(open("_logs/file_inventory.json"))
bad=[f for f in inv["files"] if f["bytes"]<=0]
print("zero-byte files:", len(bad))
# known-good small JSON/summary files are fine; flag any .tif/.zip/.rdb/.pdf that looks wrong
import glob
susp=[]
for f in inv["files"]:
    p=f["path"]
    if p.endswith((".tif",".zip",".rdb",".pdf",".gz")):
        with open(p,"rb") as fh: head=fh.read(8)
        ok = (head[:2] in (b"II",b"MM")) or head[:2]==b"PK" or head[:1]==b"#" or head[:4]==b"%PDF" or head[:2]==b"\x1f\x8b"
        if not ok: susp.append((p,head))
print("suspicious headers:", susp if susp else "none")
print(f"total files: {inv['n_files']}, bytes: {inv['total_bytes']:,}")
