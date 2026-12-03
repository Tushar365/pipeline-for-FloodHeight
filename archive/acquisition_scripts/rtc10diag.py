import json, collections
recs=[json.loads(l) for l in open("_logs/download_log.jsonl") if "rtc10m" in l]
by=collections.Counter(r.get("verdict","?") for r in recs)
print("10m pull outcomes:",dict(by))
ok=sum(r.get("bytes",0) or 0 for r in recs if r.get("verdict")=="ok")
print("bytes OK:",f"{ok:,} ({ok/1e6:.1f} MB)")
fails=[r for r in recs if r.get("verdict","").startswith("FAIL")]
print("failures:",len(fails))
for f in fails[:8]:
    print("  ",f.get("dest"),"|",f.get("verdict"),"|",f.get("error","")[:80])
