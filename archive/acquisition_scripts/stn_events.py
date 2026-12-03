import json
j=json.load(open("hwm/stn_events.json",encoding="utf8"))
lst=j if isinstance(j,list) else j.get("items",[])
print("total events:",len(lst))
print("\nevents mentioning red/river north/2023 in name:")
for e in lst:
    n=(e.get("name") or "")
    sd=(e.get("start_date") or "")
    if ("red" in n.lower()) or (sd.startswith("2023") and ("flood" in n.lower() or "spring" in n.lower())):
        print(f"  id={e['id']:<6} {sd[:10]}  {n}")
print("\nALL events starting in 2023 (first 40):")
for e in lst:
    if (e.get("start_date") or "").startswith("2023"):
        print(f"  id={e['id']:<6} {e['start_date'][:10]}  {e.get('name')}")
