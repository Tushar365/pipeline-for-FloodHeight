import urllib.request, json
UA="Mozilla/5.0"
def post(url, body):
    req=urllib.request.Request(url, data=json.dumps(body).encode(),
        headers={"User-Agent":UA,"Content-Type":"application/json","Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=180) as r:
        return json.loads(r.read())
body={"collections":["GFM"],
      "bbox":[-97.40,46.70,-96.60,48.30],
      "datetime":"2023-03-01T00:00:00Z/2023-06-30T00:00:00Z",
      "limit":200}
j=post("https://stac.eodc.eu/api/v1/search", body)
feats=j.get("features",[])
print("GFM items over reach, 2023-03-01..2023-06-30:",len(feats))
rows=[]
for f in feats:
    dt=f.get("properties",{}).get("datetime") or f.get("id","")[len("ENSEMBLE_FLOOD_"):][:15]
    assets=f.get("assets",{})
    print(f"  {str(dt):<26} {f['id']}")
    rows.append({"id":f["id"],"datetime":dt,"bbox":f.get("bbox"),
                 "assets":{k:v.get("href") for k,v in assets.items()}})
json.dump({"query_bbox":[-97.40,46.70,-96.60,48.30],
           "datetime":"2023-03-01/2023-06-30","n":len(rows),"items":rows},
          open("flood_extent/gfm_2023_reach_items.json","w"), indent=1)
print("\nwrote flood_extent/gfm_2023_reach_items.json")
