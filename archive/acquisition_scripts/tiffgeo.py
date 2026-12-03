import struct
def vals(path):
    f=open(path,"rb"); b=f.read(16)
    off=struct.unpack_from("<I",b,4)[0]
    f.seek(off); n=struct.unpack("<H",f.read(2))[0]
    d=f.read(n*12)
    out={}
    for i in range(n):
        p=i*12
        tag,typ,cnt=struct.unpack_from("<HHI",d,p)
        raw=d[p+8:p+12]
        if typ==12 and cnt<=2:
            o=struct.unpack("<I",raw)[0]
            f.seek(o); out[tag]=struct.unpack("<%dd"%cnt, f.read(8*cnt))
        elif typ==3 and cnt>1:
            o=struct.unpack("<I",raw)[0]
            f.seek(o); out[tag]=struct.unpack("<%dH"%cnt, f.read(2*cnt))
    return out
for p in ("permanent_water/occurrence_100W_40Nv1_4_2021.tif","permanent_water/seasonality_100W_40Nv1_4_2021.tif"):
    v=vals(p)
    print("="*60); print(p)
    print("  PixelScale (x,y,z m) =", v.get(33550))
    print("  ModelTiepoint        =", v.get(33922))
    gk=v.get(34735)
    if gk:
        nk=gk[3]
        keys={gk[4+i*4]: (gk[4+i*4+1], gk[4+i*4+2], gk[4+i*4+3]) for i in range(nk)}
        print("  GeoKeys (id:(loc,count,val)) =", keys)
