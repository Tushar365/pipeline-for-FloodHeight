import urllib.request, urllib.parse, json
UA="Mozilla/5.0"
def query(svc,lid,where="1=1",fields="*"):
    p={"f":"geojson","where":where,"outFields":fields,"returnGeometry":"true",
       "outSR":"4326","geometry":"-97.60,46.60,-96.35,48.40","geometryType":"esriGeometryEnvelope",
       "inSR":"4326","spatialRel":"esriSpatialRelIntersects"}
    u=f"{svc}/{lid}/query?"+urllib.parse.urlencode(p)
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=300) as r:
        return r.read(),u

svc="https://hydro.nationalmap.gov/arcgis/rest/services/nhd/MapServer"
# layer 6 = Flowline large scale; layer 12 = Waterbody large scale
for lid,name,out in ((6,"flowlines","context/nhd_flowlines_reach.geojson"),
                     (12,"waterbodies","context/nhd_waterbodies_reach.geojson")):
    try:
        b,u=query(svc,lid)
        j=json.loads(b)
        open(out,"wb").write(b)
        print(f"{name}: {len(b):,} bytes, {len(j.get('features',[]))} features")
        if j.get("error"): print("   ERR",j["error"])
    except Exception as e:
        print(name,"ERR",type(e).__name__,e)
