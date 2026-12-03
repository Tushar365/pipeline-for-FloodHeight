import json, urllib.request
UA="Mozilla/5.0"
STAC="https://planetarycomputer.microsoft.com/api/stac/v1/search"
def q(bbox,dt):
    body={"collections":["sentinel-1-rtc"],"bbox":bbox,"datetime":dt,"limit":200}
    req=urllib.request.Request(STAC,data=json.dumps(body).encode(),
        headers={"User-Agent":UA,"Content-Type":"application/json"})
    return json.loads(urllib.request.urlopen(req,timeout=180).read())["features"]

# 1) does ANY 2023-04-14 item touch lat 48.1..48.3?
for bb,lab in (([-97.30,48.10,-96.90,48.30],"Oslo box"),
               ([-97.20,47.88,-96.90,48.30],"GF+Oslo box")):
    fs=q(bb,"2023-04-14T00:00:00Z/2023-04-14T23:59:59Z")
    print(f"{lab}: {len(fs)} items on 2023-04-14")
    for f in fs:
        p=f["properties"]
        print(f"   {p['datetime'][:19]} orbit={p.get('sat:relative_orbit')} {p.get('sat:orbit_state')} epsg={p.get('proj:epsg')}")
        print(f"      {f['id']}")
