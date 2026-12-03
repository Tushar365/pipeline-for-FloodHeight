#!/usr/bin/env python
"""Final Sentinel-1 RTC AOI acquisition plan.

CONSTRAINTS ESTABLISHED BY PROBING
  * Planetary Computer's titiler endpoints cap output at 1024x2048 = 2,097,152 px per
    request. A single bbox request over the whole AOI therefore yields ~110-131 m
    pixels - useless for SAR. max_size / width / height do not raise the cap.
  * EPSG:4326 output gives degrees, so metre resolution varies with latitude; and
    x/y resolution differ. For a consistent metric grid we request dst_crs=EPSG:32614
    (UTM 14N, the same CRS as the RTC product) with explicit width/height.
  * /feature clips to a polygon but does NOT reduce the raster extent, so it does not
    help with the pixel budget; /bbox with explicit width/height does.

DESIGN
  * Centreline = the mainstem gauge chain, Fargo -> Oslo plus one gauge of margin each
    way (Hickson upstream, and Oslo as the downstream end).
  * Non-overlapping latitudinal segments split at the midpoints between gauges, so
    consecutive tiles share an edge rather than overlapping.
  * Buffer +-5 km around the centreline longitude at each segment's mid-latitude,
    which is wider than the Red River floodplain on this reach.
  * Target 20 m pixels: RTC native is ~10 m, so this is a 2x downsample that keeps
    flood-edge detail while cutting transfer 4x.
"""
import json
import math

LAT_M_PER_DEG = 111320.0

# name, lat, lon
CTRL = [
    ("Hickson", 46.6595, -96.7964),
    ("Fargo", 46.8611, -96.7833),
    ("Georgetown", 47.0928, -96.8169),
    ("Halstad", 47.3519, -96.8433),
    ("Thompson", 47.7589, -96.9436),
    ("GrandForks", 47.9269, -97.0289),
    ("Oslo", 48.1939, -97.1403),
]

HALF_WIDTH_KM = 5.0
TARGET_M = 20.0
CAP_PX = 1024 * 2048
DST_CRS = "EPSG:32614"  # NAD83(2011)/UTM 14N - the RTC product CRS for this AOI


def m_per_deg_lon(lat):
    return 111320.0 * math.cos(math.radians(lat))


def utm_forward(lon, lat, zone=14, a=6378137.0, f=1 / 298.257223563):
    k0 = 0.9996
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
    lon0 = math.radians((zone - 1) * 6 - 180 + 3)
    phi = math.radians(lat)
    lam = math.radians(lon)
    N = a / math.sqrt(1 - e2 * math.sin(phi) ** 2)
    T = math.tan(phi) ** 2
    C = ep2 * math.cos(phi) ** 2
    A = (lam - lon0) * math.cos(phi)
    e4, e6 = e2 ** 2, e2 ** 3
    M = a * ((1 - e2 / 4 - 3 * e4 / 64 - 5 * e6 / 256) * phi
             - (3 * e2 / 8 + 3 * e4 / 32 + 45 * e6 / 1024) * math.sin(2 * phi)
             + (15 * e4 / 256 + 45 * e6 / 1024) * math.sin(4 * phi)
             - (35 * e6 / 3072) * math.sin(6 * phi))
    east = k0 * N * (A + (1 - T + C) * A ** 3 / 6
                     + (5 - 18 * T + T ** 2 + 72 * C - 58 * ep2) * A ** 5 / 120) + 500000.0
    north = k0 * (M + N * math.tan(phi) * (A ** 2 / 2 + (5 - T + 9 * C + 4 * C ** 2) * A ** 4 / 24
                   + (61 - 58 * T + T ** 2 + 600 * C - 330 * ep2) * A ** 6 / 720))
    return east, north


def main():
    # split points: midpoints between consecutive control points
    bounds = []
    for i in range(len(CTRL) - 1):
        if i == 0:
            lo_lat = CTRL[0][1]
        else:
            lo_lat = 0.5 * (CTRL[i][1] + CTRL[i - 1][1])
        if i == len(CTRL) - 2:
            hi_lat = CTRL[-1][1]
        else:
            hi_lat = 0.5 * (CTRL[i][1] + CTRL[i + 1][1])
        lons = [CTRL[i][2], CTRL[i + 1][2]]
        bounds.append((CTRL[i][0], CTRL[i + 1][0], lo_lat, hi_lat, min(lons), max(lons)))

    segs = []
    total_px = 0
    print(f"half-width {HALF_WIDTH_KM} km, target {TARGET_M:.0f} m, dst_crs {DST_CRS}")
    print(f"per-request cap {CAP_PX:,} px\n")
    print(f"{'segment':<24}{'lat range':<20}{'lon range':<22}{'km':>12}{'px@20m':>14}{'Mpx':>7} reqs")
    print("-" * 120)
    for n0, n1, la0, la1, lo_lo, lo_hi in bounds:
        latm = 0.5 * (la0 + la1)
        dlon = HALF_WIDTH_KM * 1000.0 / m_per_deg_lon(latm)
        bbox = (lo_lo - dlon, la0, lo_hi + dlon, la1)
        # metric size via UTM at the segment corners
        e0, n_0 = utm_forward(bbox[0], bbox[1])
        e1, n_1 = utm_forward(bbox[2], bbox[3])
        w_m = abs(e1 - e0)
        h_m = abs(n_1 - n_0)
        wpx = int(round(w_m / TARGET_M))
        hpx = int(round(h_m / TARGET_M))
        # split along the long axis until under cap
        reqs = 1
        ww, hh = wpx, hpx
        while ww * hh > CAP_PX:
            if hh >= ww:
                hh = hh // 2
            else:
                ww = ww // 2
            reqs *= 2
        real_px = int(round(w_m / TARGET_M)) * int(round(h_m / TARGET_M))
        total_px += real_px
        segs.append({"from": n0, "to": n1,
                     "bbox_lonlat": [round(x, 5) for x in bbox],
                     "lat_range": [round(la0, 4), round(la1, 4)],
                     "km": [round(w_m / 1000, 1), round(h_m / 1000, 1)],
                     "px_20m": [wpx, hpx], "mpx": round(real_px / 1e6, 2),
                     "requests": reqs})
        print(f"{n0+'->'+n1:<24}{f'{la0:.3f}..{la1:.3f}':<20}"
              f"{f'{bbox[0]:.3f}..{bbox[2]:.3f}':<22}"
              f"{f'{w_m/1000:.1f}x{h_m/1000:.1f}':>12}"
              f"{f'{wpx}x{hpx}':>14}{real_px/1e6:>7.2f} {reqs:>4}")

    mb_per_band = total_px * 4 / 1e6
    print(f"\ncorridor total: {total_px/1e6:.1f} Mpx at {TARGET_M:.0f} m")
    print(f"  float32 = {mb_per_band:.1f} MB per band")
    print(f"  VV+VH   = {mb_per_band*2:.1f} MB per scene")
    print(f"  + mask band = {mb_per_band*3:.1f} MB per scene (upper bound, masks compress)")
    print(f"  x5 scenes   = {mb_per_band*2*5:.0f} MB (VV+VH)")
    print(f"\n  total requests = {sum(s['requests'] for s in segs)} per band per scene")
    print(f"  = {sum(s['requests'] for s in segs)*2*5} requests for 5 scenes x 2 bands")

    with open("sentinel1/final_acquisition_plan.json", "w") as f:
        json.dump({"half_width_km": HALF_WIDTH_KM, "target_m": TARGET_M,
                   "dst_crs": DST_CRS, "cap_px": CAP_PX,
                   "control_points": [{"name": n, "lat": la, "lon": lo} for n, la, lo in CTRL],
                   "segments": segs, "total_mpx": round(total_px / 1e6, 2),
                   "mb_per_band": round(mb_per_band, 1)}, f, indent=1)
    print("\nwrote sentinel1/final_acquisition_plan.json")


if __name__ == "__main__":
    main()
