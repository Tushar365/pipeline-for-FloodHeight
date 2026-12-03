import json, glob, os
h=json.load(open("usgs_gauges/hydrograph_summary.json"))
print("== gauge crests (ft / m NAVD88) ==")
for s in h["stations"]:
    print(f"  {s['site']:<11}{s['name']:<13}{s['peak_ft']:>9.2f}{s['peak_m']:>10.3f}  {s['peak_local']}")
d=json.load(open("dem/coverage_plan_corrected_2km.json"))
have=set(os.listdir("dem/tiles"))
got=[t for t in d["tiles"] if os.path.basename(t["tile"]) in have]
print(f"\n== DEM ==\n  correct corridor set: {len(d['tiles'])} tiles {d['total_bytes']:,} B")
print(f"  downloaded          : {len(got)} tiles {sum(t['bytes'] for t in got):,} B")
print(f"  northing cells needed: {d['northing_cells']}")
print(f"  northing cells held  : {sorted({t['Y'] for t in got})}")
s=json.load(open("sentinel1/cdse_sizes.json"))
ok=[r for r in s if r.get("bytes")]
print(f"\n== S1 candidates: {len(ok)} products, {sum(r['bytes'] for r in ok):,} B")
