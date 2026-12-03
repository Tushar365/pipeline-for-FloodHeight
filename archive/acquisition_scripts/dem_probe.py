import struct
path="dem/pilot/USGS_1M_14_x65y525_MN_RedRiver_D23.tif"
f=open(path,"rb")
hdr=f.read(16)
assert hdr[:2]==b"II", "not little-endian"
off=struct.unpack_from("<I",hdr,4)[0]
f.seek(off); n=struct.unpack("<H",f.read(2))[0]
f.seek(off+2); d=f.read(n*12)
names={256:"ImageWidth",257:"ImageLength",258:"BitsPerSample",259:"Compression",262:"Photometric",
       277:"SamplesPerPixel",339:"SampleFormat",33550:"ModelPixelScale",33922:"ModelTiepoint",
       34264:"ModelTransformation",34735:"GeoKeyDirectory",34736:"GeoDoubleParams",34737:"GeoAsciiParams",
       42113:"GDAL_NODATA"}
info={}
for i in range(n):
    p=i*12
    tag,typ,cnt=struct.unpack_from("<HHI",d,p)
    raw=d[p+8:p+12]
    nm=names.get(tag,str(tag))
    if typ==2:
        o=struct.unpack("<I",raw)[0]; f.seek(o); info[nm]=f.read(cnt).rstrip(b"\x00").decode("latin1")
    elif typ==12:
        o=struct.unpack("<I",raw)[0]; f.seek(o); info[nm]=struct.unpack("<%dd"%cnt,f.read(8*cnt))
    elif typ==3:
        if cnt==1: info[nm]=struct.unpack("<H",raw[:2])[0]
        else:
            o=struct.unpack("<I",raw)[0]; f.seek(o); info[nm]=struct.unpack("<%dH"%cnt,f.read(2*cnt))
    elif typ==4 and cnt==1: info[nm]=struct.unpack("<I",raw)[0]
    else: info[nm]=f"typ={typ} cnt={cnt}"
for k in ("ImageWidth","ImageLength","BitsPerSample","Compression","SampleFormat","SamplesPerPixel","GDAL_NODATA","ModelPixelScale","ModelTiepoint"):
    print(f"  {k:<20} = {info.get(k)}")
print("\n  GeoKeyDirectory raw =", info.get("GeoKeyDirectory"))
print("  GeoAsciiParams      =", info.get("GeoAsciiParams"))
gk=info.get("GeoKeyDirectory")
if gk:
    nk=gk[3]
    proj=gk[4:]
    print("\n  parsed keys:")
    for i in range(nk):
        key,loc,cnt,val=proj[i*4:i*4+4]
        print(f"    key {key} (loc={loc} count={cnt}) value={val}")
