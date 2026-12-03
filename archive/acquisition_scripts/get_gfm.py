#!/usr/bin/env python
"""Download Copernicus Global Flood Monitoring (GFM) flood-extent rasters for the
2023 crest window over the Fargo->Oslo reach.

These are CROSS-CHECK-ONLY extent products (never height truth). GFM is free and needs
no account. Each item is a COG on data.eodc.eu.
"""
import hashlib
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, r"_tools")
from fetch import LOG, UA  # noqa

OUT = "flood_extent/gfm"
# crest window: 2023-04-21 (asc 00:07Z) through 2023-05-08
WANT = [
    "20230421T000731", "20230424T003208", "20230426T001533",
    "20230503T000732", "20230506T003209", "20230508T001534",
]


def log(rec):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def main():
    os.makedirs(OUT, exist_ok=True)
    items = json.load(open("flood_extent/gfm_2023_reach_items.json"))["items"]
    byid = {i["id"]: i for i in items}
    picked = []
    for w in WANT:
        for i in items:
            if w in i["id"]:
                picked.append(i)
                break
        else:
            print(f"  WARN no item for {w}")

    print(f"selected {len(picked)} GFM items\n")
    meta = []
    for it in picked:
        href = None
        for k, v in it["assets"].items():
            if k == "data" or (v and v.endswith(".tif")):
                href = v
                break
        if not href:
            # fall back to the tilejson URL which embeds the raw COG url
            tj = it["assets"].get("tilejson")
            if tj:
                import urllib.parse as up
                q = up.parse_qs(up.urlparse(tj).query)
                href = q.get("url", [None])[0]
        if not href:
            print(f"  {it['id']}: no raster asset found; assets={list(it['assets'])}")
            continue
        name = it["id"] + ".tif"
        dest = os.path.join(OUT, name)
        rec = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "url": href, "dest": dest, "note": f"GFM flood extent {it['id']}"}
        t0 = time.time()
        try:
            with urllib.request.urlopen(
                    urllib.request.Request(href, headers={"User-Agent": UA}),
                    timeout=300) as r:
                data = r.read()
            if not (data[:2] == b"II" or data[:2] == b"MM"):
                raise ValueError(f"not TIFF, got {data[:40]!r}")
            if data.rstrip()[-200:].lower().find(b"<html") >= 0 or b"<html" in data[:50].lower():
                raise ValueError("HTML instead of raster")
            with open(dest, "wb") as f:
                f.write(data)
            rec.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                       elapsed=round(time.time() - t0, 1), verdict="ok")
            log(rec)
            print(f"  {name}  {len(data):,} bytes")
            meta.append({**it, "local": dest, "bytes": len(data),
                         "sha256": rec["sha256"]})
        except Exception as e:
            rec.update(error=f"{type(e).__name__}: {e}", verdict="FAIL")
            log(rec)
            print(f"  {name}  FAIL {e}")

    json.dump(meta, open("flood_extent/gfm_downloaded.json", "w"), indent=1)
    print(f"\ndownloaded {len(meta)} rasters, "
          f"{sum(m['bytes'] for m in meta):,} bytes")
    print("wrote flood_extent/gfm_downloaded.json")


if __name__ == "__main__":
    main()
