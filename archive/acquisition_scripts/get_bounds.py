import urllib.request, urllib.parse, json
UA="Mozilla/5.0"
def query(svc,lid,where="1=1",fields="*",fmt="geojson",geom=True):
    p={"f":fmt,"where":where,"outFields":fields,"returnGeometry":"true" if geom else "false",
       "outSR":"4326","geometry":"-97.6,46.6,-96.35,48.4","geometryType":"esriGeometryEnvelope",
       "inSR":"4326","spatialRel":"esriSpatialRelIntersects"}
    u=f"{svc}/{lid}/query?"+urllib.parse.urlencode(p)
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=180) as r:
        b=r.read()
    return b,u

svc="https://carto.nationalmap.gov/arcgis/rest/services/govunits/MapServer"
for lid,name,out in ((22,"states","context/govunits_states_reach.geojson"),
                     (23,"counties","context/govunits_counties_reach.geojson")):
    b,u=query(svc,lid)
    open(out,"wb").write(b)
    j=json.loads(b)
    print(f"{name}: {len(b):,} bytes, {len(j.get('features',[]))} features -> {out}")
    if j.get("error"): print("   ERROR:",j["error"])
