# stations within the reach corridor
lons=(-97.35,-96.55); lats=(46.70,48.30)
rows=[]
for line in open("weather/ghcnd-stations.txt",encoding="utf8",errors="replace"):
    sid=line[0:11].strip(); lat=float(line[12:20]); lon=float(line[21:30])
    name=line[41:71].strip(); gs=line[72:75].strip()
    if lons[0]<=lon<=lons[1] and lats[0]<=lat<=lats[1]:
        rows.append((sid,name,lat,lon,gs))
print(f"stations in reach bbox: {len(rows)}")
# inventory: which have TMAX/TMIN/SNOW/SNWD/PRCP
inv={}
for line in open("weather/ghcnd-inventory.txt",encoding="utf8",errors="replace"):
    sid=line[0:11].strip(); el=line[31:35].strip()
    fy=int(line[36:40]); ly=int(line[41:45])
    inv.setdefault(sid,{})[el]=(fy,ly)
want=("TMAX","TMIN","SNOW","SNWD","PRCP")
print(f"\n{'ID':<12}{'name':<28}{'lat':>9}{'lon':>10} {'elems (first-last yr)'}")
for sid,name,lat,lon,gs in sorted(rows,key=lambda r:-r[2]):
    e=inv.get(sid,{})
    have=[f"{w}:{e[w][0]}-{e[w][1]}" for w in want if w in e and e[w][1]>=2023]
    if "TMAX" in e and e["TMAX"][1]>=2023:
        print(f"{sid:<12}{name[:27]:<28}{lat:>9.4f}{lon:>10.4f} {' '.join(have)}")
