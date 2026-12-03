#!/usr/bin/env python
"""Measure how wide the 2023 flood actually was, to size the SAR corridor defensibly.

Method: for each in-reach gauge, take the 10 m DEM in a window around the gauge and
find every cell whose ground elevation is BELOW the gauge's 2023 crest water-surface
elevation. That is, to first order, the inundated footprint. Report the cross-river
extent (E-W) and along-river extent (N-S) of that footprint.

This is sizing information for data acquisition, not a flood map product.
"""
import json
import math
import sys

sys.path.insert(0, r"_tools\pylibs")

import numpy as np
import rasterio

DEM = "dem/dem10m/dem10m_redriver_fargo_oslo.tif"

# gauge: lon, lat, 2023 crest water-surface elevation (m NAVD88) from DATA_MANIFEST
GAUGES = {
    "Fargo": (-96.7833, 46.8611, 272.019),
    "Halstad": (-96.8433, 47.3519, 262.640),
    "GrandForks": (-97.0289, 47.9269, 250.180),
    "Oslo": (-97.1403, 48.1939, 246.888),
}
# window half-size in metres around each gauge
HALF_M = 8000.0


def main():
    with rasterio.open(DEM) as ds:
        A = ds.read(1)
        T = ds.transform
        H, W = A.shape
        # metres per pixel at ~47.4 N
        mlat = abs(T.e) * 111320.0
        mlon = abs(T.a) * 111320.0 * math.cos(math.radians(47.4))
        print(f"DEM pixel: {mlon:.2f} m E-W x {mlat:.2f} m N-S")
        print(f"search window: +/-{HALF_M/1000:.0f} km around each gauge\n")
        print(f"{'gauge':<12}{'crest m':>9}{'cells<crest':>12}{'E-W extent':>12}{'N-S extent':>12}"
              f"{'N-S allowed':>13}{'width used':>12}")
        print("-" * 95)
        out = {}
        for nm, (lon, lat, crest) in GAUGES.items():
            c0, r0 = ~T * (lon, lat)
            c0, r0 = int(c0), int(r0)
            dr = int(HALF_M / mlat)
            dc = int(HALF_M / mlon)
            r1, r2 = max(0, r0 - dr), min(H, r0 + dr)
            c1, c2 = max(0, c0 - dc), min(W, c0 + dc)
            win = A[r1:r2, c1:c2]
            wet = (win > -9999) & (win < crest)
            n = int(wet.sum())
            if n == 0:
                print(f"{nm:<12}{crest:>9.2f}{0:>12}   (no cells below crest)")
                continue
            # bounding extents of wet cells, in metres
            rows = np.where(wet.any(axis=1))[0]
            cols = np.where(wet.any(axis=0))[0]
            ns_km = (rows.max() - rows.min() + 1) * mlat / 1000
            ew_km = (cols.max() - cols.min() + 1) * mlon / 1000
            # a large N-S extent just means the window caught river both upstream and
            # downstream; the E-W extent is the cross-river flood width we care about
            print(f"{nm:<12}{crest:>9.2f}{n:>12,}{ew_km:>11.2f}km{ns_km:>11.2f}km"
                  f"{'  (window-limited)':>13}{ew_km:>11.2f}km")
            out[nm] = {"crest_m": crest, "cells_below_crest": n,
                       "ew_extent_km": round(ew_km, 2), "ns_extent_km": round(ns_km, 2)}

        if not out:
            print("\nno inundation footprint recoverable - crest may be below local ground")
            return
        ew = [v["ew_extent_km"] for v in out.values()]
        print(f"\ncross-river (E-W) flood width measured: "
              f"{min(ew):.2f} .. {max(ew):.2f} km")
        # half-width needed, with margin for SAR geolocation error (~50 m) and DEM error
        half = max(ew) / 2 + 1.0
        print(f"-> a corridor of +/-{half:.1f} km ({2*half:.1f} km wide) covers the widest "
              f"measured footprint with ~1 km margin")
        json.dump({"gauges": out, "max_ew_km": max(ew), "suggested_half_width_km": round(half, 2)},
                  open("sentinel1/flood_width_measure.json", "w"), indent=1)
        print("wrote sentinel1/flood_width_measure.json")


if __name__ == "__main__":
    main()
