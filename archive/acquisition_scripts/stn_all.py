import json
j=json.load(open("hwm/stn_events.json",encoding="utf8"))
lst=j if isinstance(j,list) else j.get("items",[])
print("ALL events (id | start | name) sorted by start:")
for e in sorted(lst,key=lambda x:x.get("start_date") or ""):
    print(f"  {e['id']:<5} {(e.get('start_date') or '')[:10]}  {e.get('name')}")
