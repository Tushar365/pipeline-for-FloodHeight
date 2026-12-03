import urllib.request, urllib.parse, json
UA="Mozilla/5.0"
def q(svc,lid,extra):
    p={"f":"geojson","outSR":"4326","geometry":"-97.60,46.60,-96.35,48.40",
       "geometryType":"esriGeometryEnvelope","inSR":"4326","spatialRel":"esriSpatialRelIntersects"}
    p.update(extra)
    u=f"{svc}/{lid}/query?"+urllib.parse.urlencode(p)
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=300) as r:
        return r.read()
svc="https://hydro.nationalmap.gov/arcgis/rest/services/nhd/MapServer"
for lid,nm in ((6,"flowlines"),(12,"waterbodies")):
    b=q(svc,lid,{"where":"1=1","returnCountOnly":"true"})
    print(nm,"total count in bbox:",b.decode()[:200])
# Try to fetch just the Red River mainstem by GNIS name
b=q(svc,6,{"where":"gnis_name = 'Red River of the North'","outFields":"*","returnGeometry":"true"})
j=json.loads(b)
print("mainstem flowlines:",len(j.get("features",[])))
if j.get("features"):
    f=j["features"][0]["properties"]
    print("  sample props:",{k:f[k] for k in list(f)[:14]})
    open("context/nhd_redriver_mainstem.geojson","wb").write(b)
    print("  bytes:",len(b))
