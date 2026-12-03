import os
for root,dirs,files in os.walk("_tools/_pip"):
    for f in files:
        p=os.path.join(root,f)
        try: print(os.path.getsize(p), p)
        except Exception as e: print("ERR",p,e)
print("walk done")
