import json
j=json.load(open("sentinel1/pc_rtc_search.json",encoding="utf8"))
used={
 "autumn_2022_reference":"S1A_IW_GRDH_1SDV_20221109T001536_20221109T001611_045810_057AE0_rtc",
 "rise":"S1A_IW_GRDH_1SDV_20230414T001533_20230414T001552_048085_05C7C2_rtc",
 "near_crest":"S1A_IW_GRDH_1SDV_20230426T001533_20230426T001608_048260_05CDA0_rtc",
 "falling_limb":"S1A_IW_GRDH_1SDV_20230508T001534_20230508T001609_048435_05D37D_rtc",
 "post_flood":"S1A_IW_GRDH_1SDV_20230601T001535_20230601T001610_048785_05DDEF_rtc",
}
rows=[]
print("Orbit metadata for the EXACT items downloaded (UTM-14N primary):")
for role,d in j["targets"].items():
    for it in d["items"]:
        if it["id"]==used.get(role):
            print(f"  {role:<22} rel_orbit={it['rel_orbit']} {it['orbit_state']} plat={it['platform']}")
            print(f"     acquisition_dt={it['datetime']}")
            print(f"     epsg={it['proj_epsg']} mode={it['instrument']} pol={it['polarizations']} product={it['product_type']}")
            rows.append(it)
json.dump(rows, open("sentinel1/rtc_items_used.json","w"), indent=1)
print("\nwrote sentinel1/rtc_items_used.json")
