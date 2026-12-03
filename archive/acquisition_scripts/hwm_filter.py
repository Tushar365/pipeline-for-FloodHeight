#!/usr/bin/env python
"""Filter the national USGS STN high-water-mark set to the Red River of the North reach.

The STN /hwms endpoint ignores bbox parameters and returns all ~40k marks nationally,
so we filter locally on coordinates. Also reports which STN *event* each in-reach HWM
belongs to, which is the direct test of 'are there 2023 Red River HWMs?'.
"""
import collections
import json

LONS = (-97.60, -96.35)
LATS = (46.20, 48.60)


def main():
    with open("hwm/stn_hwms_all.json", encoding="utf8") as f:
        j = json.load(f)
    hwms = j if isinstance(j, list) else j.get("items", [])
    print(f"national STN HWM count: {len(hwms)}")

    inreach = []
    for h in hwms:
        try:
            lat = float(h["latitude_dd"])
            lon = float(h["longitude_dd"])
        except (KeyError, TypeError, ValueError):
            continue
        if LONS[0] <= lon <= LONS[1] and LATS[0] <= lat <= LATS[1]:
            inreach.append(h)

    print(f"HWMs inside the Red River corridor bbox {LONS}/{LATS}: {len(inreach)}")
    if not inreach:
        print("\n*** NO STN high-water marks anywhere in the Red River of the North corridor. ***")
        with open("hwm/stn_hwm_reach_subset.json", "w") as f:
            json.dump([], f, indent=1)
        return

    def evname(h):
        e = h.get("event")
        if isinstance(e, dict):
            return e.get("name") or str(e.get("id"))
        return str(e)

    by_event = collections.Counter(evname(h) for h in inreach)
    print("\nby event:")
    for k, v in by_event.most_common():
        print(f"   {v:>5}  {k}")

    print("\nby vertical datum:")
    print("  ", collections.Counter(str(h.get("hdatum", {}).get("name") if isinstance(h.get("hdatum"), dict) else h.get("hdatum")) for h in inreach))

    print(f"\n{'lat':>10}{'lon':>11}{'elev_ft':>10}  {'datum':<10}{'event':<32}{'type':<16}")
    for h in inreach[:60]:
        hd = h.get("hdatum")
        hd = hd.get("name") if isinstance(hd, dict) else hd
        ht = h.get("hwm_type")
        ht = ht.get("name") if isinstance(ht, dict) else ht
        print(f"{h.get('latitude_dd'):>10}{h.get('longitude_dd'):>11}"
              f"{str(h.get('elev_ft')):>10}  {str(hd):<10}{evname(h)[:31]:<32}{str(ht):<16}")

    with open("hwm/stn_hwm_reach_subset.json", "w") as f:
        json.dump(inreach, f, indent=1)
    print(f"\nwrote hwm/stn_hwm_reach_subset.json ({len(inreach)} marks)")


if __name__ == "__main__":
    main()
