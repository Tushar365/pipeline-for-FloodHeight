import json
sz={r["asf_scene_id"]:r["bytes"] for r in json.load(open("sentinel1/cdse_sizes.json")) if r.get("bytes")}
# Recommended minimal set: 1 autumn reference + 1 rise + 1 crest + 1 fall = 4 pairs basis
rec=[("autumn 2022 clean reference","S1A_IW_GRDH_1SDV_20221109T001536_20221109T001611_045810_057AE0_1200"),
     ("rise 2 wk pre-crest","S1A_IW_GRDH_1SDV_20230414T001533_20230414T001552_048085_05C7C2_F8BD"),
     ("near-crest","S1A_IW_GRDH_1SDV_20230426T001533_20230426T001608_048260_05CDA0_7E36"),
     ("falling limb","S1A_IW_GRDH_1SDV_20230508T001534_20230508T001609_048435_05D37D_B3AA"),
     ("post-flood","S1A_IW_GRDH_1SDV_20230601T001535_20230601T001610_048785_05DDEF_435A")]
tot=0
print("RECOMMENDED MINIMAL SENTINEL-1 SET (all S1A rel-orbit 63 ASCENDING, VV+VH GRDH)")
for lbl,s in rec:
    b=sz[s]; tot+=b
    print(f"  {lbl:<28} {b:>14,} bytes  {s}")
print(f"\n  TOTAL: {tot:,} bytes ({tot/1e9:.2f} GB)  for {len(rec)} scenes")
print(f"  -> as 2 pairs minimum (autumn ref + crest), 3 scenes = {sz[rec[0][1]]+sz[rec[2][1]]:,} bytes")
