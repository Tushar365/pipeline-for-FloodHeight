import math
LON0,LAT0,LON1,LAT1=-97.60,46.20,-96.35,48.60
latm=0.5*(LAT0+LAT1)
mlat=111320.0; mlon=111320.0*math.cos(math.radians(latm))
print("AOI bbox physical size:")
print(f"  width  = {(LON1-LON0)*mlon/1000:8.1f} km")
print(f"  height = {(LAT1-LAT0)*mlat/1000:8.1f} km")
print(f"  area   = {((LON1-LON0)*mlon)*((LAT1-LAT0)*mlat)/1e6:8.1f} km2")
print()
print("brief describes reach as 146 km x 4 km:")
print(f"  corridor area = {146*4} km2")
print(f"  bbox/corridor ratio = {((LON1-LON0)*mlon)*((LAT1-LAT0)*mlat)/1e6/(146*4):.1f}x")
print()
for w_km,l_km in ((4,146),(5,146),(6,150)):
    px=(w_km*1000/10)*(l_km*1000/10)
    print(f"  corridor {w_km} x {l_km} km @10m = {px/1e6:5.2f} Mpx = {px*4/1e6:6.1f} MB/band float32")
