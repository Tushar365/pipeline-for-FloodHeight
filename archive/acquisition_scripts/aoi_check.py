gauges = {
 "Fargo":      (46.8611, -96.7833),
 "Halstad":    (47.3519, -96.8433),
 "GrandForks": (47.9269, -97.0289),
 "Oslo":       (48.1939, -97.1403),
}
LON=(-97.60,-96.35); LAT=(46.20,48.60)
print(f"AOI bbox: lon {LON[0]}..{LON[1]}  lat {LAT[0]}..{LAT[1]}")
print(f"width  = {LON[1]-LON[0]:.2f} deg   height = {LAT[1]-LAT[0]:.2f} deg\n")
allok=True
for n,(la,lo) in gauges.items():
    inlon = LON[0] <= lo <= LON[1]
    inlat = LAT[0] <= la <= LAT[1]
    ok = inlon and inlat
    allok &= ok
    print(f"  {n:<11} lat={la:>8.4f} lon={lo:>9.4f}  lon_in={inlon}  lat_in={inlat}  -> {'PASS' if ok else 'FAIL'}")
print(f"\nAOI covers all four named gauges: {allok}")
# margin to bbox edges
print("\nmargins (deg):")
for n,(la,lo) in gauges.items():
    print(f"  {n:<11} W={lo-LON[0]:.3f} E={LON[1]-lo:.3f} S={la-LAT[0]:.3f} N={LAT[1]-la:.3f}")
