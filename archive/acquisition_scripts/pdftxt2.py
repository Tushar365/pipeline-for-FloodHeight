import sys; sys.path.insert(0,r"_tools\pylibs")
from pypdf import PdfReader
for f in ("hwm/NWS_FGF_2023_03_23_red_flood_outlook.pdf","hwm/NWS_FGF_2023_01_26_briefing.pdf"):
    r=PdfReader(f)
    print("="*70); print(f, "pages:",len(r.pages))
    for i,p in enumerate(r.pages):
        t=(p.extract_text() or "").strip()
        if t: print(f"--- p{i+1} ---"); print(t[:1400])
