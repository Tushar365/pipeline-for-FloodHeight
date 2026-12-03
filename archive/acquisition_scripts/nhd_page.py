import urllib.request, urllib.parse, json, os
UA="Mozilla/5.0"
svc="https://hydro.nationalmap.gov/arcgis/rest/services/nhd/MapServer"
def page(lid,extra,out,maxfeat=None):
    feats=[]
    off=0
    while True:
        p={"f":"geojson","outSR":"4326","geometry":"-97.60,46.60,-96.35,48.40",
           "geometryType":"esriGeometryEnvelope","inSR":"4326",
           "spatialRel":"esriSpatialRelIntersects","resultOffset":str(off),
           "resultRecordCount":"1000"}
        p.update(extra)
        u=f"{svc}/{lid}/query?"+urllib.parse.urlencode(p)
        with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=300) as r:
            j=json.loads(r.read())
        f=j.get("features",[])
        feats.extend(f)
        if not f or len(f)<1000: break
        off+=1000
        if maxfeat and len(feats)>=maxfeat: break
    gj={"type":"FeatureCollection","features":feats}
    open(out,"w",encoding="utf8").write(json.dumps(gj))
    print(f"  {out}: {len(feats)} features, {os.path.getsize(out):,} bytes")
    return feats

print("flowlines (all):")
page(6,{"where":"1=1","outFields":"*"},"context/nhd_flowlines_reach.geojson")
print("waterbodies (all):")
page(12,{"where":"1=1","outFields":"*"},"context/nhd_waterbodies_reach.geojson")
