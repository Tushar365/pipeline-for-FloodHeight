import json
j=json.load(open(r"D:\projects\flood-depth-FH_D\0001\flood-depth-pipeline\data\sentinel1\pc_rtc_search.json",encoding="utf8"))
G={"Fargo":(46.8611,-96.7833),"Halstad":(47.3519,-96.8433),"GrandForks":(47.9269,-97.0289),"Oslo":(48.1939,-97.1403)}
AOI=(-97.60,46.20,-96.35,48.60)
print(f"AOI lon {AOI[0]}..{AOI[2]}  lat {AOI[1]}..{AOI[3]}\n")
for role,d in j["targets"].items():
    print(f"=== {role} ===")
    for it in d["items"]:
        b=it["bbox"]  # lon_min, lat_min, lon_max, lat_max
        cov={n:(b[0]<=lo<=b[2] and b[1]<=la<=b[3]) for n,(la,lo) in G.items()}
        ncov=sum(cov.values())
        aoi_lon = max(0, min(AOI[2],b[2])-max(AOI[0],b[0]))
        aoi_lat = max(0, min(AOI[3],b[3])-max(AOI[1],b[1]))
        print(f"  epsg={it['proj_epsg']}  {it['id'][-30:]}")
        print(f"     scene lon {b[0]:.3f}..{b[2]:.3f}  lat {b[1]:.3f}..{b[3]:.3f}")
        print(f"     gauges covered: {ncov}/4 {cov}")
        print(f"     AOI-overlap area: {aoi_lon:.3f} x {aoi_lat:.3f} deg  "
              f"({100*aoi_lon/(AOI[2]-AOI[0]):.0f}% of AOI width, {100*aoi_lat/(AOI[3]-AOI[1]):.0f}% of height)")
    print()
