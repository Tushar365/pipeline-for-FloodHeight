import json, collections
inv=json.load(open("_logs/file_inventory.json"))
d=collections.Counter(); b=collections.Counter()
for f in inv["files"]:
    top=f["path"].split("/")[0] if "/" in f["path"] else "(root)"
    d[top]+=1; b[top]+=f["bytes"]
for k in sorted(b, key=lambda x:-b[x]):
    print(f"  {k:<18}{d[k]:>5} files  {b[k]:>15,} bytes")
print(f"  {'TOTAL':<18}{inv['n_files']:>5} files  {inv['total_bytes']:>15,} bytes")
