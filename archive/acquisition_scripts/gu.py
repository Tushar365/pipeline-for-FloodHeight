import urllib.request, json, urllib.parse
UA="Mozilla/5.0"
svc="https://carto.nationalmap.gov/arcgis/rest/services/govunits/MapServer"
j=json.loads(urllib.request.urlopen(urllib.request.Request(svc+"?f=json",headers={"User-Agent":UA}),timeout=90).read())
for l in j.get("layers",[]): print(l["id"], l["name"])
