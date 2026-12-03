import glob, re, os
def nrows(path, parm):
    n=0; hdr=None; fmt=None
    for line in open(path,encoding="utf8",errors="replace"):
        line=line.rstrip("\n").rstrip("\r")
        if line.startswith("#") or not line.strip(): continue
        p=line.split("\t")
        if hdr is None: hdr=p; continue
        if fmt is None and p[0].startswith("5"): fmt=p; continue
        n+=1
    return n
for label,pat,parm in [
  ("IV 63160","usgs_gauges/*_iv_63160_flood_window.rdb","63160"),
  ("IV 00065","usgs_gauges/*_iv_00065_flood_window.rdb","00065"),
  ("DV 00065/00060","usgs_gauges/*_dv_*_dv_long.rdb",None)]:
    ns=[]
    for f in sorted(glob.glob(pat)):
        ns.append((nrows(f,parm), os.path.basename(f)))
    ns.sort()
    print(f"{label}: min={ns[0][0]:,} ({ns[0][1]})  max={ns[-1][0]:,} ({ns[-1][1]})")
