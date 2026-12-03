import json
j=json.load(open("sentinel1/pc_rtc_search.json",encoding="utf8"))
print("Footprint latitude ranges per scene (UTM-14N items):")
for role,d in j["targets"].items():
    for it in d["items"]:
        if it["proj_epsg"]==32614:
            b=it["bbox"]
            print(f"  {role:<24} lat {b[1]:.3f} .. {b[3]:.3f}   lon {b[0]:.3f} .. {b[2]:.3f}")
print("\nPlan corner lat: Oslo 48.1939, corridor half-width 9 km = 0.0808 deg")
print(f"  seg6 top latitude = {48.1939} .. approx {48.1939:.4f} (corridor top)")
print("  rise scene max lat = 48.273")
print(f"  margin available in rise scene at Oslo: {48.273-48.1939:.3f} deg = {(48.273-48.1939)*111.32:.1f} km")
