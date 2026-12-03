import sys; sys.path.insert(0,r"_tools\pylibs")
from pypdf import PdfReader
import re
for f in ("hwm/ND_SWC_2023-2025_Biennial_Report.pdf","hwm/ND_SWC_historic_river_crests_map.pdf"):
    r=PdfReader(f); print("="*70); print(f,"pages:",len(r.pages))
    hits=0
    for i,p in enumerate(r.pages):
        t=(p.extract_text() or "")
        low=t.lower()
        if "high water" in low or "high-water" in low or "hwm" in low:
            hits+=1
            if hits<=4:
                idx=low.find("high water") if "high water" in low else low.find("high-water")
                print(f"  p{i+1}: ...{t[max(0,idx-200):idx+400]}...")
    print(f"  pages mentioning high water mark: {hits}")
