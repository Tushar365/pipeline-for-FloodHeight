# Verify every figure quoted in DATA_MANIFEST_SAR.md
sent=507610580; dem_xfer=487414920
print("SAR actual        :", f"{sent:,}")
print("full-scene min    :", f"{4926295996:,}")
print("full-scene 5-scene:", f"{11153646060:,}")
print(f"reduction vs min   : {100*(1-sent/4926295996):.1f}%  ({4926295996/sent:.1f}x)")
print(f"reduction vs 5scn  : {100*(1-sent/11153646060):.1f}%  ({11153646060/sent:.1f}x)")
print("new total xfer    :", f"{sent+dem_xfer:,}", f"({(sent+dem_xfer)/1e6:.1f} MB)")
print("on disk 62 files  :", f"{886479508:,}")
print("  SAR on disk     :", f"{sent:,}")
print("  DEM on disk     :", f"{92695988+286172940:,}", f"({92695988+286172940:,})")
print("  sum check       :", f"{sent+92695988+286172940:,}", "== 886479508 ->", sent+92695988+286172940==886479508)
