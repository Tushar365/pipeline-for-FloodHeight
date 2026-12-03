#!/usr/bin/env python
"""Scene-keyed snow/ice assessment for the Sentinel-1 candidate images.

For each Sentinel-1 acquisition (UTC), report corridor station snow depth and
temperature at the corresponding LOCAL day, and classify the before-image usability.
Acquisition at 00:15 UTC occurs on the previous local (CDT = UTC-5) evening, so the
relevant SNWD is the observation for the UTC date minus one day.
"""
import datetime as dt
import gzip
import json
import os

STATIONS = {
    "USW00014914": ("FARGO HECTOR INTL AP", "FAR"),
    "USW00014916": ("GRAND FORKS INTL AP", "GFK"),
    "USC00213104": ("GEORGETOWN 1 E", "GEO"),
    "USC00321408": ("CASSELTON AGRONOMY FARM", "CAS"),
}
EL = {"TMAX", "TMIN", "SNOW", "SNWD", "PRCP"}


def load():
    data = {}
    for sid in STATIONS:
        p = f"weather/{sid}.csv.gz"
        if not os.path.exists(p):
            continue
        per = {}
        with gzip.open(p, "rt", encoding="utf8", errors="replace") as f:
            for line in f:
                parts = line.rstrip("\n").split(",")
                if len(parts) < 4 or parts[2] not in EL:
                    continue
                d = parts[1]
                per.setdefault(f"{d[0:4]}-{d[4:6]}-{d[6:8]}", {})[parts[2]] = parts[3]
        data[sid] = per
    return data


def get(data, sid, isodate, el):
    v = data.get(sid, {}).get(isodate, {}).get(el)
    if v is None:
        return None
    v = float(v)
    return v / 10.0 if el in ("TMAX", "TMIN") else v / 10.0  # C, and mm->cm


# Candidate Sentinel-1 acquisitions (UTC), rel orbit 63 ASCENDING, full-reach frame
SCENES = [
    ("2022-09-10T00:15:36Z", "autumn 2022 reference"),
    ("2022-10-04T00:15:36Z", "autumn 2022 reference"),
    ("2022-10-28T00:15:36Z", "autumn 2022 reference"),
    ("2022-11-09T00:15:36Z", "autumn 2022 reference"),
    ("2023-02-25T00:15:32Z", "winter, pre-melt"),
    ("2023-03-09T00:15:32Z", "winter, pre-melt"),
    ("2023-03-21T00:15:32Z", "winter, pre-melt"),
    ("2023-04-02T00:15:33Z", "rise begins"),
    ("2023-04-14T00:15:33Z", "rise"),
    ("2023-04-26T00:15:33Z", "near crest"),
    ("2023-05-08T00:15:34Z", "falling limb"),
    ("2023-05-20T00:15:35Z", "falling limb"),
    ("2023-06-01T00:15:35Z", "post-flood"),
    ("2023-06-25T00:15:37Z", "post-flood"),
]


def main():
    data = load()
    print("SNWD / TMIN / TMAX at the LOCAL day of acquisition (CDT = UTC-5).")
    print("For 00:15Z scenes the local date is the previous UTC day.\n")
    hdr = f"{'UTC acquisition':<22} {'local day':<11} {'tag':<22}"
    for sid in STATIONS:
        hdr += f" | {STATIONS[sid][1]}: SNWD/Tmin"
    print(hdr)
    print("-" * len(hdr))
    out = []
    for utc, tag in SCENES:
        t = dt.datetime.strptime(utc, "%Y-%m-%dT%H:%M:%SZ")
        local = (t - dt.timedelta(hours=5)).date().isoformat()
        row = f"{utc:<22} {local:<11} {tag:<22}"
        rec = {"utc": utc, "local_date": local, "tag": tag, "stations": {}}
        for sid in STATIONS:
            snwd = get(data, sid, local, "SNWD")
            tmin = get(data, sid, local, "TMIN")
            tmax = get(data, sid, local, "TMAX")
            snwd_s = "n/a" if snwd is None else f"{snwd:5.1f}"
            tmin_s = "n/a" if tmin is None else f"{tmin:5.1f}"
            row += f" | {snwd_s}/{tmin_s}"
            rec["stations"][STATIONS[sid][1]] = {"snwd_cm": snwd, "tmin_c": tmin, "tmax_c": tmax}
        print(row)
        # classify
        fa = rec["stations"].get("FAR", {}).get("snwd_cm")
        gk = rec["stations"].get("GFK", {}).get("snwd_cm")
        vals = [v for v in (fa, gk) if v is not None]
        if not vals:
            cls = "UNKNOWN (no observation)"
        elif max(vals) >= 5.0:
            cls = f"SNOW-COVERED (up to {max(vals):.0f} cm) - unusable as water reference"
        elif max(vals) > 0:
            cls = f"patchy snow ({max(vals):.1f} cm) - marginal"
        else:
            cls = "SNOW-FREE - usable"
        rec["classification"] = cls
        print(f"{'':<22} -> {cls}")
        out.append(rec)

    with open("weather/snow_ice_assessment.json", "w") as f:
        json.dump(out, f, indent=1)
    print("\nwrote weather/snow_ice_assessment.json")

    # Also: when did the snowpack finally ablate?
    print("\n=== Fargo SNWD ablation, Apr 8 - Apr 30 2023 ===")
    d = dt.date(2023, 4, 8)
    while d <= dt.date(2023, 4, 30):
        iso = d.isoformat()
        snwd = get(data, "USW00014914", iso, "SNWD")
        snow = get(data, "USW00014914", iso, "SNOW")
        tmax = get(data, "USW00014914", iso, "TMAX")
        print(f"  {iso}  SNWD={('n/a' if snwd is None else f'{snwd:5.1f}cm'):>8}  "
              f"new_snow={('n/a' if snow is None else f'{snow:4.1f}cm'):>7}  Tmax={('n/a' if tmax is None else f'{tmax:5.1f}C')}")
        d += dt.timedelta(days=1)


if __name__ == "__main__":
    main()
