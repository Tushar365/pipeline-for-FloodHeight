L=146.0
for half,res in ((9,20),(9,10)):
    w=2*half
    px=(w*1000*L*1000)/(res*res)
    print(f"half={half}km res={res}m: {px/1e6:5.2f} Mpx/band -> {px*4/1e6:5.1f} MB/band -> {px*8/1e6:5.1f} MB/scene (VV+VH, no mask)")
    print(f"   5 scenes total = {px*8*5/1e6:.0f} MB")
