import json, os
plan=json.load(open("dem/coverage_plan_corrected_2km.json"))
have={f for f in os.listdir("dem/tiles")}
need=[]; rem=[]
for t in plan["tiles"]:
    (have_name:=os.path.basename(t["tile"]))
    if have_name in have:
        need.append(t)
    else:
        rem.append(t)
htot=sum(t["bytes"] for t in need); rtot=sum(t["bytes"] for t in rem)
print(f"CORRECT total : {len(plan['tiles'])} tiles, {plan['total_bytes']:,} bytes ({plan['total_bytes']/1e9:.3f} GB)")
print(f"already have  : {len(need)} tiles, {htot:,} bytes ({htot/1e9:.3f} GB)")
print(f"still required: {len(rem)} tiles, {rtot:,} bytes ({rtot/1e9:.3f} GB)")
print("\nremaining tiles:")
for t in rem: print(f"   {t['bytes']:>12,}  {os.path.basename(t['tile'])}")
json.dump({"remaining":rem,"remaining_bytes":rtot,"total_bytes":plan["total_bytes"]},
          open("dem/remaining_tiles.json","w"), indent=1)
