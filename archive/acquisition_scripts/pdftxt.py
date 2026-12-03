import sys; sys.path.insert(0,r"_tools\pylibs")
from pypdf import PdfReader
r=PdfReader(r"hwm\ofr2024-1048_STN.pdf")
print("pages:", len(r.pages))
t="\n".join((p.extract_text() or "") for p in r.pages[:6])
print(t[:3500])
