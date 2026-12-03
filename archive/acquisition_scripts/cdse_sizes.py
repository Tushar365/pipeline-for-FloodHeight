#!/usr/bin/env python
"""Query the Copernicus Data Space Ecosystem (CDSE) OData catalogue, which needs NO
authentication for metadata search, to obtain EXACT product sizes for the Sentinel-1
GRD candidates identified via ASF.

Provides a second, independent statement of what exists and how big it is.
"""
import json
import os
import time
import urllib.parse
import urllib.request

UA = "Mozilla/5.0"
API = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"

# ASF scene IDs chosen for possible download (S1A, rel orbit 63, ASCENDING, 00:15 UTC)
CANDIDATES = [
    "S1A_IW_GRDH_1SDV_20220910T001536_20220910T001611_044935_055E1B_4B5E",
    "S1A_IW_GRDH_1SDV_20221004T001536_20221004T001611_045285_0569E6_EFD0",
    "S1A_IW_GRDH_1SDV_20221028T001536_20221028T001612_045635_0574EF_BC01",
    "S1A_IW_GRDH_1SDV_20221109T001536_20221109T001611_045810_057AE0_1200",
    "S1A_IW_GRDH_1SDV_20230225T001532_20230225T001607_047385_05B01F_FDE4",
    "S1A_IW_GRDH_1SDV_20230309T001532_20230309T001607_047560_05B60C_A174",
    "S1A_IW_GRDH_1SDV_20230321T001532_20230321T001607_047735_05BBF8_C5BB",
    "S1A_IW_GRDH_1SDV_20230402T001533_20230402T001608_047910_05C1D3_6F8C",
    "S1A_IW_GRDH_1SDV_20230414T001533_20230414T001552_048085_05C7C2_F8BD",
    "S1A_IW_GRDH_1SDV_20230426T001533_20230426T001608_048260_05CDA0_7E36",
    "S1A_IW_GRDH_1SDV_20230508T001534_20230508T001609_048435_05D37D_B3AA",
    "S1A_IW_GRDH_1SDV_20230520T001535_20230520T001610_048610_05D8B1_9749",
    "S1A_IW_GRDH_1SDV_20230601T001535_20230601T001610_048785_05DDEF_435A",
    "S1A_IW_GRDH_1SDV_20230625T001537_20230625T001612_049135_05E88E_31D9",
]


def q(flt, top=10, select=None):
    # NOTE: $select with a navigation property (Collection/Name) makes CDSE return
    # HTTP 400, so we omit $select entirely and read the fields we need.
    params = {"$filter": flt, "$top": str(top)}
    if select:
        params["$select"] = select
    url = API + "?" + urllib.parse.urlencode(params)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(
                    urllib.request.Request(url, headers={
                        "User-Agent": UA, "Accept": "application/json"}), timeout=120) as r:
                return json.loads(r.read()), url
        except Exception as e:
            print(f"   retry {attempt+1}: {e}")
            time.sleep(4)
    return None, url


def main():
    out = []
    print(f"{'scene':<66}{'exact bytes':>14}  online  cdse name")
    print("-" * 130)
    for sid in CANDIDATES:
        flt = f"Collection/Name eq 'SENTINEL-1' and contains(Name,'{sid}')"
        j, url = q(flt, top=10)
        if not j:
            print(f"{sid:<66}   QUERY FAILED")
            continue
        vals = j.get("value", [])
        if not vals:
            print(f"{sid:<66}   NOT FOUND on CDSE")
            out.append({"asf_scene_id": sid, "cdse": None, "status": "not found"})
            continue
        # prefer the plain .SAFE (or _COG.SAFE) GRD product
        grd = [v for v in vals if "GRDH" in v["Name"]]
        pick = sorted(grd, key=lambda v: (("_COG" in v["Name"]), v["ContentLength"]))[0] if grd else vals[0]
        print(f"{sid:<66}{pick['ContentLength']:>14,}  {str(pick['Online']):<7} {pick['Name']}")
        out.append({"asf_scene_id": sid, "cdse_name": pick["Name"],
                    "bytes": pick["ContentLength"], "online": pick["Online"],
                    "start": pick["ContentDate"]["Start"], "status": "ok",
                    "all_variants": [{"name": v["Name"], "bytes": v["ContentLength"]} for v in vals]})
        time.sleep(1.0)

    os.makedirs("sentinel1", exist_ok=True)
    with open("sentinel1/cdse_sizes.json", "w") as f:
        json.dump(out, f, indent=1)
    tot = sum(r.get("bytes", 0) for r in out)
    print(f"\ntotal across {sum(1 for r in out if r.get('bytes'))} products: {tot:,} bytes ({tot/1e9:.2f} GB)")
    print("wrote sentinel1/cdse_sizes.json")


if __name__ == "__main__":
    main()
