import sys; sys.path.insert(0,r"_tools\pylibs")
import tifffile, numpy as np
p="context/nlcd2021_landcover_reach.tif"
with tifffile.TiffFile(p) as tf:
    pg=tf.pages[0]
    print("page:",pg.shape,pg.dtype)
    for tag in pg.tags.values():
        if tag.code in (256,257,258,259,33550,33922,34735,34737,42113):
            v=tag.value
            print(f"  {tag.name} = {str(v)[:160]}")
    a=pg.asarray()
vals,counts=np.unique(a,return_counts=True)
print("\nNLCD class codes present:", dict(zip(vals.tolist(),counts.tolist())))
