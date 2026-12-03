import urllib.request, re
UA="Mozilla/5.0"
u="https://www.mrlc.gov/geoserver/mrlc_download/wcs?request=GetCapabilities&version=2.0.1"
with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=120) as r:
    x=r.read().decode("utf8","replace")
i=x.find("mrlc_download__NLCD_2021_Land_Cover_L48")
print(x[max(0,i-1200):i+2200])
