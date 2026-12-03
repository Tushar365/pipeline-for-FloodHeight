import urllib.request, json
UA="Mozilla/5.0"
with urllib.request.urlopen(urllib.request.Request("https://pypi.org/pypi/tifffile/json",headers={"User-Agent":UA}),timeout=60) as r:
    j=json.loads(r.read())
v=j["info"]["version"]
for f in j["releases"][v]:
    if f["filename"].endswith(".whl"):
        print(f["url"]); print(f["size"])
        break
