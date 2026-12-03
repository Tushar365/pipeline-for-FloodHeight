# Cost model for candidate corridors. Measured flood E-W width was 10.9-16.0 km.
L_km=146.0
print(f"{'half-w':>7}{'width':>8}{'res':>6}{'Mpx/band':>10}{'MB/band':>9}{'MB/scene(2b)':>14}{'MB/scene(3b+mask)':>19}")
print("-"*80)
for half in (5,8,10):
    w=2*half
    for res in (10,20):
        area_m2=w*1000*L_km*1000
        px=area_m2/(res*res)
        mb=px*4/1e6
        print(f"{half:>7}{w:>7}km{res:>5}m{px/1e6:>10.2f}{mb:>9.1f}{mb*2:>14.1f}{mb*3:>19.1f}")
print()
print("measured max flood E-W width = 16.0 km -> half-width 8 km == 16 km wide")
print("with 1 km margin each side -> half-width 9-10 km")
