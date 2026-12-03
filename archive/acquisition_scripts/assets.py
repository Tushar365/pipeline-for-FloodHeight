import json
j=json.load(open("sentinel1/pc_rtc_search.json",encoding="utf8"))
it=j["targets"]["near_crest"]["items"][0]
for k,v in it["assets"].items():
    print(f"{k}: {v['href']}")
    print()
