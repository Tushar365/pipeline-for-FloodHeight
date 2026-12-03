#!/usr/bin/env python
"""Build a corridor-aligned AOI for the Fargo->Oslo reach and a tiling plan that
stays under Planetary Computer's 1024x2048 px per-request output cap.

WHY: the supplied AOI bbox (-97.60..-96.35, 46.20..48.60) is 94 x 267 km = 25,164 km2,
which is 43x the 146 x 4 km corridor the brief describes. At 10 m that bbox is 251 Mpx
~= 1.0 GB per band per scene, which cannot be what "20-50 MB per scene" means.

The river runs NW-SE diagonally, so its bounding box is mostly empty. We instead
follow the gauge chain centreline and take a fixed-width corridor, which is what the
reach actually needs.
"""
import json
import math

# River centreline, from the 11 mainstem gauges (upstream -> downstream).
# v1 reach = Fargo -> Oslo, but we include a margin upstream/downstream.
CENTRELINE = [
    ("Hickson", 46.6595, -96.7964),
    ("Fargo", 46.8611, -96.7833),
    ("Georgetown", 47.0928, -96.8169),
    ("Halstad", 47.3519, -96.8433),
    ("Thompson", 47.7589, -96.9436),
    ("GrandForks", 47.9269, -97.0289),
    ("Oslo", 48.1939, -97.1403),
]

# 5 km either side of the centreline = 10 km wide corridor.
# The Red River floodplain on this reach is several km wide; 5 km per side comfortably
# contains it plus the SAR geolocation error margin.
HALF_WIDTH_KM = 5.0

LAT_M_PER_DEG = 111320.0


def m_per_deg_lon(lat):
    return 111320.0 * math.cos(math.radians(lat))


def main():
    # Build a chain of overlapping bbox segments: each segment spans between
    # consecutive centreline points, expanded by the half-width.
    segs = []
    for (n0, la0, lo0), (n1, la1, lo1) in zip(CENTRELINE, CENTRELINE[1:]):
        latm = 0.5 * (la0 + la1)
        dlat = HALF_WIDTH_KM * 1000.0 / LAT_M_PER_DEG
        dlon = HALF_WIDTH_KM * 1000.0 / m_per_deg_lon(latm)
        bb = (min(lo0, lo1) - dlon, min(la0, la1) - dlat,
              max(lo0, lo1) + dlon, max(la0, la1) + dlat)
        # physical size + px at 10 m
        w_km = (bb[2] - bb[0]) * m_per_deg_lon(latm) / 1000
        h_km = (bb[3] - bb[1]) * LAT_M_PER_DEG / 1000
        wpx = w_km * 100
        hpx = h_km * 100
        segs.append({"from": n0, "to": n1, "bbox": [round(x, 5) for x in bb],
                     "w_km": round(w_km, 1), "h_km": round(h_km, 1),
                     "px_10m": [int(wpx), int(hpx)], "mpx": round(wpx * hpx / 1e6, 2)})

    CAP_MPX = 1024 * 2048 / 1e6
    print(f"corridor half-width: {HALF_WIDTH_KM} km (total {2*HALF_WIDTH_KM} km wide)")
    print(f"PC per-request output cap: {CAP_MPX:.2f} Mpx\n")
    print(f"{'segment':<26}{'bbox':<46}{'km':>12}{'px@10m':>14}{'Mpx':>7}  fits")
    print("-" * 115)
    total_mpx = 0.0
    for s in segs:
        fits = s["mpx"] <= CAP_MPX
        total_mpx += s["mpx"]
        print(f"{s['from']+'->'+s['to']:<26}{str(s['bbox']):<46}"
              f"{s['w_km']:>6.1f}x{s['h_km']:<5.1f}"
              f"{str(s['px_10m'][0])+'x'+str(s['px_10m'][1]):>14}{s['mpx']:>7.2f}  "
              f"{'YES' if fits else 'no - needs split'}")
    print(f"\ntotal if fully downloaded at 10 m: {total_mpx:.1f} Mpx "
          f"= {total_mpx*4:.0f} MB per band (float32)")
    print(f"x2 bands (VV+VH) = {total_mpx*4*2:.0f} MB per scene")

    plan = {"half_width_km": HALF_WIDTH_KM, "px_cap_mpx": CAP_MPX,
            "centreline": [{"name": n, "lat": la, "lon": lo} for n, la, lo in CENTRELINE],
            "segments": segs, "total_mpx": round(total_mpx, 2)}
    with open("sentinel1/corridor_plan.json", "w") as f:
        json.dump(plan, f, indent=1)
    print("\nwrote sentinel1/corridor_plan.json")


if __name__ == "__main__":
    main()
