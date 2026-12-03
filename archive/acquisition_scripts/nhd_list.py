import urllib.request, urllib.parse, json
UA="Mozilla/5.0"
def layer_list(svc):
    j=json.loads(urllib.request.urlopen(urllib.request.Request(svc+"?f=json",headers={"User-Agent":UA}),timeout=120).read())
    return j.get("layers",[])
for svc in ["https://hydro.nationalmap.gov/arcgis/rest/services/nhd/MapServer"]:
    print("==",svc)
    for l in layer_list(svc): print("  ",l["id"],l["name"])
