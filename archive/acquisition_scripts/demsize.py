import urllib.request, urllib.parse, urllib.error, time, sys
sys.path.insert(0,r"_tools\pylibs")
import rasterio, numpy as np
UA="Mozilla/5.0"
SVC="https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
# find a workable request size: vary pixel count
for (w,h) in ((2000,2000),(3000,3000),(4000,4000),(5000,5000),(6000,6000)):
    p={"f":"image","bbox":"-97.25,47.00,-96.65,47.30","bboxSR":"4326","imageSR":"4326",
       "size":f"{w},{h}","format":"tiff","pixelType":"F32","noData":"-999999",
       "interpolation":"RSP_BilinearInterpolation"}
    u=SVC+"?"+urllib.parse.urlencode(p)
    t0=time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=600) as r:
            b=r.read()
        print(f"{w}x{h}: OK {len(b):,}B in {time.time()-t0:.1f}s")
    except urllib.error.HTTPError as e:
        print(f"{w}x{h}: HTTP {e.code} after {time.time()-t0:.1f}s")
    except Exception as e:
        print(f"{w}x{h}: ERR {type(e).__name__} after {time.time()-t0:.1f}s")
