import json, urllib.request
UA="Mozilla/5.0"
STAC="https://planetarycomputer.microsoft.com/api/stac/v1/search"
body={"collections":["sentinel-1-rtc"],"bbox":[-97.60,48.00,-96.60,48.40],
      "datetime":"2023-04-12T00:00:00Z/2023-04-16T23:59:59Z","limit":100}
req=urllib.request.Request(STAC,data=json.dumps(body).encode(),
    headers={"User-Agent":UA,"Content-Type":"application/json"})
feats=json.loads(urllib.request.urlopen(req,timeout=180).read())["features"]
print(f"{len(feats)} items intersecting the NORTHERN reach (lat>=48.0) on 2023-04-12..16:")
for f in feats:
    p=f["properties"]; b=f["bbox"]
    print(f"  {p['datetime'][:19]} orbit={p.get('sat:relative_orbit')} {p.get('sat:orbit_state')}")
    print(f"     epsg={p.get('proj:epsg')} bbox lat {b[1]:.3f}..{b[3]:.3f} lon {b[0]:.3f}..{b[2]:.3f}")
    print(f"     {f['id']}")
