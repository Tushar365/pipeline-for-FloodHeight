import struct
def tiff_info(path):
    f=open(path,"rb")
    b=f.read(16)
    assert b[:2]==b"II"
    off=struct.unpack_from("<I",b,4)[0]
    f.seek(off); nb=f.read(2)
    n=struct.unpack("<H",nb)[0]
    d=f.read(n*12)
    tags={}
    for i in range(n):
        p=i*12
        tag,typ,cnt=struct.unpack_from("<HHI",d,p)
        raw=d[p+8:p+12]
        if typ==3 and cnt==1: val=struct.unpack("<H",raw[:2])[0]
        elif typ==4 and cnt==1: val=struct.unpack("<I",raw)[0]
        elif typ==2:
            o=struct.unpack("<I",raw)[0]; f.seek(o); val=f.read(cnt).rstrip(b"\x00")
        elif typ==12 and cnt==1:
            val=struct.unpack("<d",raw)[0]
        else: val=("typ%d cnt%d"%(typ,cnt))
        tags[tag]=val
    names={256:"Width",257:"Height",258:"BitsPerSample",259:"Compression",262:"Photometric",
           277:"SamplesPerPixel",339:"SampleFormat",42113:"GDAL_NODATA",33550:"PixelScale(m)",
           33922:"ModelTiepoint",34735:"GeoKeyDir",34737:"GeoAscii"}
    return {names.get(t,t):v for t,v in sorted(tags.items())}
for p in ("permanent_water/occurrence_100W_40Nv1_4_2021.tif","permanent_water/seasonality_100W_40Nv1_4_2021.tif"):
    print("="*60); print(p)
    for k,v in tiff_info(p).items():
        print(f"   {k} = {v}")
