import struct, glob, os
def tags(path):
    f=open(path,"rb"); h=f.read(16)
    assert h[:2]==b"II", "big-endian"
    off=struct.unpack_from("<I",h,4)[0]
    f.seek(off); n=struct.unpack("<H",f.read(2))[0]
    d=f.read(n*12); out={}
    for i in range(n):
        p=i*12; tag,typ,cnt=struct.unpack_from("<HHI",d,p); raw=d[p+8:p+12]
        if typ in (3,4) and cnt==1:
            out[tag]=struct.unpack("<H" if typ==3 else "<I", raw[:2] if typ==3 else raw)[0]
        elif typ==2:
            o=struct.unpack("<I",raw)[0]; f.seek(o); out[tag]=f.read(cnt).rstrip(b"\x00").decode("latin1")
        elif typ==11:
            o=struct.unpack("<I",raw)[0]; f.seek(o); out[tag]=struct.unpack("<%df"%cnt,f.read(4*cnt))
        elif typ==12:
            o=struct.unpack("<I",raw)[0]; f.seek(o); out[tag]=struct.unpack("<%dd"%cnt,f.read(8*cnt))
    return out
for p in sorted(glob.glob("flood_extent/gfm/*.tif")):
    t=tags(p)
    print(f"{os.path.basename(p)}")
    print(f"   {t.get(256)}x{t.get(257)} bits={t.get(258)} compress={t.get(259)} nodata={t.get(42113)!r}")
    print(f"   scale={t.get(33550)} tie={t.get(33922)}  geoascii={t.get(34737)!r}")
