"""Fetch USGS NWIS annual peak-flow records and derive crest water-surface elevation.

WHAT THIS IS AND IS NOT
-----------------------
This pulls the published annual peak for each gauge: crest gage height in feet above the
local datum, and peak discharge. Combined with the local datum from
gauge_datum_audit.json it gives a crest water-surface elevation in NAVD88 metres.

It is a SECOND-SOURCE check of the datum arithmetic, NOT ground truth:
  * same agency (USGS) as the 63160 series we already validate against
  * same local datum chain, so a datum error cancels rather than being exposed
  * peak-flow values are derived from the same stage record

What it DOES establish: that stage -> feet -> metres -> NAVD88 conversion is consistent
across two independent USGS products, and that our scene-time values sit below the crest
by an amount consistent with the 1-4 day timing offset. See docs/GROUND_TRUTH.md.

    python scripts/fetch_peak_crests.py
    python scripts/fetch_peak_crests.py --year 2023 --scene 2023-04-26T00:15:51Z
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA = REPO.parent
sys.path.insert(0, str(REPO / "src"))

PEAK_URL = "https://nwis.waterdata.usgs.gov/nwis/peak?site_no={site}&agency_cd=USGS&format=rdb"
UA = "flooddepth-peak/1.0"
FT_TO_M = 0.3048

IN_REACH = {
    "05054000": "Fargo",
    "05062130": "Georgetown",
    "05064500": "Halstad",
    "05070000": "Thompson",
    "05082500": "Grand Forks",
    "05083500": "Oslo",
}


def fetch_peak_rows(site: str, timeout: int = 40) -> list[str]:
    req = urllib.request.Request(PEAK_URL.format(site=site),
                                 headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        text = r.read().decode("utf-8", errors="replace")
    return [ln for ln in text.splitlines() if ln.startswith("USGS")]


def parse_peak(row: str) -> dict | None:
    """Parse one RDB peak row. Column spacing varies, so find the stage by shape.

    Standard columns: agency site_no peak_dt peak_tm peak_va peak_cd gage_ht gage_ht_cd ...
    gage_ht is the last plain decimal in the row (peak_va can have a ':' in large values).
    """
    parts = re.split(r"\s+", row.strip())
    if len(parts) < 6:
        return None
    site = parts[1]
    date = parts[2] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", parts[2]) else None
    if date is None:
        return None
    decimals = [p for p in parts if re.fullmatch(r"\d+\.\d+", p)]
    stage_ft = float(decimals[-1]) if decimals else None
    return {"site": site, "date": date,
            "time": parts[3] if len(parts) > 3 else "",
            "stage_ft": stage_ft, "raw": row.strip()}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--year", default="2023")
    ap.add_argument("--scene", default="2023-04-26T00:15:51Z")
    ap.add_argument("--out", type=Path,
                    default=REPO / "outputs" / "peak_crests.json")
    args = ap.parse_args()

    audit = json.loads((DATA / "usgs_gauges/gauge_datum_audit.json").read_text())
    datum = {r["site"]: r["datum_m"]
             for r in audit["offset_ft_63160_minus_00065"]}

    # optional: our scene-time values for the timing comparison
    scene_wse: dict[str, float] = {}
    try:
        from flooddepth.sources.gauges import GaugeAdapter
        ga = GaugeAdapter(DATA, DATA / "_logs/gauge_lonlat.json").load_all()
        for site in IN_REACH:
            if site in ga:
                v = GaugeAdapter.at_time(ga[site], args.scene)
                if v is not None:
                    scene_wse[site] = v
    except Exception as exc:  # noqa: BLE001
        print(f"(scene comparison unavailable: {exc})", file=sys.stderr)

    print("=" * 84)
    print(f"USGS NWIS ANNUAL PEAK -> CREST WSE  (year {args.year})")
    print("Second-source check of the datum arithmetic. NOT ground truth.")
    print("=" * 84)
    print(f"{'gauge':13s} {'crest date':12s} {'stage_ft':>9s} {'datum_m':>8s} "
          f"{'crest WSE':>10s} {'scene WSE':>10s} {'diff':>7s}")
    print("-" * 84)

    out = []
    for site, name in IN_REACH.items():
        try:
            rows = fetch_peak_rows(site)
        except Exception as exc:  # noqa: BLE001
            print(f"{name:13s} FETCH FAILED: {type(exc).__name__}")
            continue
        row = next((r for r in rows if args.year in r), None)
        if row is None:
            print(f"{name:13s} no {args.year} peak record")
            continue
        pk = parse_peak(row)
        if pk is None or pk["stage_ft"] is None or site not in datum:
            print(f"{name:13s} unparsed")
            continue
        crest = datum[site] + pk["stage_ft"] * FT_TO_M
        sw = scene_wse.get(site)
        diff = f"{sw - crest:+7.2f}" if sw is not None else "    n/a"
        sws = f"{sw:10.2f}" if sw is not None else "       n/a"
        print(f"{name:13s} {pk['date']:12s} {pk['stage_ft']:9.2f} {datum[site]:8.2f} "
              f"{crest:10.2f} {sws} {diff}")
        out.append({"site": site, "name": name, "crest_date": pk["date"],
                    "stage_ft": pk["stage_ft"], "datum_m": datum[site],
                    "crest_wse_m": round(crest, 3),
                    "scene_wse_m": round(sw, 3) if sw is not None else None,
                    "scene_minus_crest_m": round(sw - crest, 3) if sw is not None else None})

    if out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(out, indent=2), encoding="utf-8")
        print("-" * 84)
        diffs = [o["scene_minus_crest_m"] for o in out if o["scene_minus_crest_m"] is not None]
        if diffs:
            print(f"all scene-minus-crest differences negative? "
                  f"{all(d < 0 for d in diffs)}  (expected: the crest came AFTER the pass)")
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
