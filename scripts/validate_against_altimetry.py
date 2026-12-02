"""Independent validation of the water surface against satellite altimetry.

WHY THIS EXISTS
---------------
Every number this pipeline reports is a comparison between two estimates. The 6 USGS
gauges are the best available check, but they are:
  * point measurements in the CHANNEL, whereas FwDET gives a FLOODPLAIN surface;
  * tied to a local datum that is a bookkeeping offset (see gauge_datum_audit.json);
  * only 6 points over 151 km, so everything between them is interpolation.

A satellite altimeter measures water surface height by a completely different physical
principle (photon timing for ICESat-2, radar ranging for SWOT), from a different platform,
with no dependence on the gauge datum. Agreement is therefore genuine cross-validation.

STATUS: BLOCKED ON CREDENTIALS
------------------------------
The granules exist and are located (see docs/HOW_TO_GET_WATER_HEIGHT.md Part 3):
  ICESat-2 ATL13 2023-04-14T00:01:13  bracket the 2023-04-26 crest
  ICESat-2 ATL13 2023-05-06T12:36:51
  SWOT L2 HR RiverSP, 20 granules Mar-Jul 2023
Downloading requires a valid Earthdata Login. The .netrc on this machine is present but
the credentials are REJECTED by EDL (HTTP 401), so the reader below is complete but has
not been run against real data.

Usage once credentials work:

    # 1. authenticate (creates a .netrc entry or uses EDL token)
    # 2. download the two ATL13 granules
    python scripts/validate_against_altimetry.py --atl13 path/to/ATL13_*.h5

Requires: earthaccess or h5py. Neither is currently installed.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA = REPO_ROOT.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from flooddepth.grid import build_grid  # noqa: E402
from flooddepth.sources.gauges import GaugeAdapter  # noqa: E402
from flooddepth.stages.s04_channel import (  # noqa: E402
    build_channel_prior, load_river_mask,
)

# ATL13 fields we need. See the ATL13 ATBD: ht_ortho is orthometric height of the water
# surface; ht_water_surf is the ellipsoidal height; both in metres.
ATL13_VARS = {
    "lat": "segment_lat",
    "lon": "segment_lon",
    "ht_ortho": "ht_ortho",
    "ht_water_surf": "ht_water_surf",
    "quality": "quality_fit",
    "water_body": "water_body_id",
}


def read_atl13(path: Path) -> dict:
    """Extract water surface heights from an ATL13 granule.

    Returns arrays of lat, lon, orthometric height and a quality flag. Filtering rules:
      * quality_fit == 0 is the good-fit class;
      * heights outside a plausible range for this reach are dropped.
    """
    try:
        import h5py
    except ImportError as exc:  # pragma: no cover
        raise SystemExit(
            "h5py is required to read ATL13 granules: uv pip install h5py") from exc

    out: dict[str, np.ndarray] = {}
    with h5py.File(path, "r") as f:
        # ATL13 is organised per water body; collect the along-track groups.
        keys = [k for k in f.keys() if k.startswith("water_body_")] or list(f.keys())
        lat, lon, ht, q = [], [], [], []
        for k in keys:
            grp = f[k]
            try:
                lat.append(np.asarray(grp[ATL13_VARS["lat"]][:]))
                lon.append(np.asarray(grp[ATL13_VARS["lon"]][:]))
                ht.append(np.asarray(grp[ATL13_VARS["ht_ortho"]][:]))
                if ATL13_VARS["quality"] in grp:
                    q.append(np.asarray(grp[ATL13_VARS["quality"]][:]))
            except KeyError:
                continue
        if not lat:
            raise SystemExit(f"{path.name}: no ATL13 water-body groups matched")
        out["lat"] = np.concatenate(lat).astype("float64")
        out["lon"] = np.concatenate(lon).astype("float64")
        out["ht_ortho"] = np.concatenate(ht).astype("float64")
        out["quality"] = (np.concatenate(q).astype("int32") if q
                          else np.zeros_like(out["lat"], dtype="int32"))
    return out


def summarise(atl: dict, grid, river) -> dict:
    """Restrict the altimetry track to this reach and summarise it."""
    lat, lon, ht = atl["lat"], atl["lon"], atl["ht_ortho"]
    good = np.isfinite(ht) & (atl["quality"] == 0)
    # plausible orthometric range for the Red River reach: 230-300 m NAVD88
    good &= (ht > 230.0) & (ht < 300.0)

    from rasterio.warp import transform as warp_transform
    xs, ys = warp_transform("EPSG:4326", grid.crs, lon, lat)
    inside = ((xs >= grid.bounds[0]) & (xs <= grid.bounds[2])
              & (ys >= grid.bounds[1]) & (ys <= grid.bounds[3]))
    good &= inside

    n = int(good.sum())
    if n == 0:
        return {"n": 0, "note": "no ATL13 shots inside the reach after filtering"}
    return {
        "n": n,
        "ht_min_m": round(float(np.min(ht[good])), 2),
        "ht_max_m": round(float(np.max(ht[good])), 2),
        "ht_median_m": round(float(np.median(ht[good])), 2),
        "lat_min": round(float(np.min(lat[good])), 4),
        "lat_max": round(float(np.max(lat[good])), 4),
        "shots": {"lat": lat[good].tolist()[:500],
                  "ht": ht[good].tolist()[:500]},
    }


def compare_to_gauge_surface(atl: dict, grid, river, gauge_points, cfg) -> dict:
    """Score the gauge-anchored surface against independent altimetry heights."""
    from rasterio.warp import transform as warp_transform

    lat, lon, ht = atl["lat"], atl["lon"], atl["ht_ortho"]
    good = np.isfinite(ht) & (atl["quality"] == 0) & (ht > 230.0) & (ht < 300.0)
    if good.sum() < 5:
        return {"n": 0, "note": "too few altimetry shots to compare"}

    prior = build_channel_prior(river, grid, gauge_points, cfg=cfg)
    xs, ys = warp_transform("EPSG:4326", grid.crs, lon[good], lat[good])
    cols = ((xs - grid.left) / grid.res).astype(int)
    rows = ((grid.top - ys) / grid.res).astype(int)
    ok = ((rows >= 0) & (rows < grid.height) & (cols >= 0) & (cols < grid.width))
    rows, cols, obs = rows[ok], cols[ok], ht[good][ok]

    pred = prior.wse[rows, cols]
    use = np.isfinite(pred)
    if use.sum() < 5:
        return {"n": 0, "note": "no overlap between altimetry shots and the river prior"}
    res = pred[use] - obs[use]
    return {
        "n": int(use.sum()),
        "me_m": round(float(res.mean()), 3),
        "mae_m": round(float(np.abs(res).mean()), 3),
        "rmse_m": round(float(np.sqrt((res ** 2).mean())), 3),
        "p95_abs_m": round(float(np.percentile(np.abs(res), 95)), 3),
        "note": "independent sensor: altimetry minus gauge-anchored surface",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate the water surface against altimetry")
    ap.add_argument("--atl13", type=Path, nargs="+", required=True,
                    help="ATL13 .h5 granule(s)")
    ap.add_argument("--scene-utc", default="2023-04-26T00:15:51Z")
    args = ap.parse_args()

    grid = build_grid(sorted((DATA / "sentinel1/rtc20m").glob("*.tif")))
    river = load_river_mask(DATA / "context/nhd_redriver_mainstem.geojson", grid)
    gauges = GaugeAdapter(DATA, DATA / "_logs/gauge_lonlat.json").load_all()

    in_reach = ["05054000", "05062130", "05064500", "05070000", "05082500", "05083500"]
    pts = []
    for s in in_reach:
        if s in gauges:
            w = GaugeAdapter.at_time(gauges[s], args.scene_utc)
            if w is not None:
                pts.append({"site": s, "lat": gauges[s].lat, "lon": gauges[s].lon,
                            "wse_m": w})

    for path in args.atl13:
        print(f"\n=== {path.name} ===")
        atl = read_atl13(path)
        summary = summarise(atl, grid, river)
        print(f"shots in reach (good fit): {summary.get('n', 0)}")
        if summary.get("n"):
            print(f"  height range: {summary['ht_min_m']} .. {summary['ht_max_m']} m")
            print(f"  latitude    : {summary['lat_min']} .. {summary['lat_max']}")
        cmp = compare_to_gauge_surface(atl, grid, river, pts, {"interp": "spline"})
        print(f"  vs gauge-anchored surface: {cmp}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
