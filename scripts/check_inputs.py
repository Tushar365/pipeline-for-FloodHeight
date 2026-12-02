"""Verify every declared input against its contract.

    python scripts/check_inputs.py                    # Tier 1 gates
    python scripts/check_inputs.py --grid             # + canonical grid check
    python scripts/check_inputs.py --json report.json # machine-readable report

Exit code 0 if no hard failures, 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from flooddepth.registry import (  # noqa: E402
    DEFAULT_AOI, DEFAULT_DATA_ROOT, ProbeResult, dem_below_datum_check,
    dem_downstream_check, gauge_coverage, probe_nonraster,
    probe_raster, red_river_2023_inputs, sar_gauge_pixels, sha256_file,
    union_coverage,
)

PASS, WARN, FAIL, SKIP = "PASS", "WARN", "FAIL", "SKIP"
_RANK = {FAIL: 0, WARN: 1, PASS: 2}
_WORSE = lambda a, b: a if _RANK[a] <= _RANK[b] else b  # noqa: E731


def _load_gauges(data_root: Path) -> dict:
    try:
        return json.loads((data_root / "_logs/gauge_lonlat.json").read_text("utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def check_family(spec, data_root: Path, want_sha: bool, gauges: dict) -> dict:
    files = spec.resolve(data_root)
    if not files:
        return {"name": spec.name, "severity": spec.severity, "verdict": FAIL,
                "detail": f"no file matches {spec.pattern}"}
    if len(files) < spec.min_files:
        return {"name": spec.name, "severity": spec.severity, "verdict": FAIL,
                "detail": f"{len(files)} file(s), need >= {spec.min_files}"}

    verdict = PASS
    details: list[str] = []
    first_info: dict = {}

    for idx, f in enumerate(files):
        try:
            res = (probe_raster(f, spec, DEFAULT_AOI) if spec.kind == "raster"
                   else probe_nonraster(f, spec))
        except Exception as exc:  # noqa: BLE001
            res = ProbeResult(ok=False, errors=[f"{type(exc).__name__}: {exc}"])

        if idx == 0:
            first_info = dict(res.info)
        verdict = _WORSE(verdict, FAIL if res.errors else (WARN if res.warnings else PASS))
        details += [f"{f.name}: {e}" for e in res.errors]
        details += [f"{f.name}: {w}" for w in res.warnings]

    # ---- family-level extent verdict ----
    if spec.coverage == "gauges":
        frac, gnotes = gauge_coverage(files, gauges)
        first_info["gauge_frac"] = round(frac, 4)
        details += gnotes
        px = sar_gauge_pixels(files, gauges)
        first_info["gauge_pixels"] = px
        usable = sum(1 for v in px.values() if v == "ok")
        total = len(px) or 1
        need = spec.min_gauge_frac * total
        details.insert(0, f"in-reach gauges with valid SAR pixels: {usable}/{total} "
                          f"(need >= {need:.1f})")
        bad = [f"{s}={v}" for s, v in px.items() if v != "ok"]
        if bad:
            details.append("gauge pixel state: " + ", ".join(bad))
        if usable + 1e-9 < need:
            verdict = FAIL

    elif spec.must_cover_aoi and spec.coverage in ("union", "any"):
        frac, cnotes = union_coverage(files, DEFAULT_AOI)
        first_info["aoi_union_frac"] = round(frac, 4)
        details.append(f"union covers {frac:.1%} of the AOI bbox")
        details += cnotes[:2]
        if spec.coverage == "union" and frac < 0.99:
            verdict = FAIL
        elif spec.coverage == "any":
            details.append("individual tile coverage is not required (mosaic source)")

    if verdict == FAIL and spec.severity == "optional":
        verdict = WARN
        details.insert(0, "(optional, not blocking)")

    row = {
        "name": spec.name,
        "severity": spec.severity,
        "verdict": verdict,
        "n_files": len(files),
        "detail": "; ".join(details[:5]),
        "info": first_info,
    }
    if spec.notes:
        row["notes"] = spec.notes
    if want_sha:
        row["sha256_first"] = sha256_file(files[0])
    return row


def check_grid(data_root: Path) -> dict:
    """Build the canonical grid from the SAR segments; assert one transform per date."""
    try:
        import rasterio
        from flooddepth.grid import build_grid
    except ImportError as exc:
        return {"name": "canonical_grid", "verdict": SKIP,
                "detail": f"rasterio not importable: {exc}"}

    seg3 = sorted((data_root / "sentinel1/rtc20m").glob("*_vv_seg3.tif"))
    if not seg3:
        return {"name": "canonical_grid", "verdict": FAIL,
                "detail": "no *_vv_seg3.tif found"}

    problems = []
    transforms = set()
    for p in seg3:
        with rasterio.open(p) as ds:
            transforms.add(tuple(round(v, 6) for v in tuple(ds.transform)[:6]))
    if len(transforms) != 1:
        problems.append(f"seg3 transform differs across dates ({len(transforms)} variants)")

    try:
        grid = build_grid(seg3)
    except Exception as exc:  # noqa: BLE001
        return {"name": "canonical_grid", "verdict": FAIL,
                "detail": f"build_grid failed: {exc}"}

    return {
        "name": "canonical_grid",
        "verdict": FAIL if problems else PASS,
        "detail": "; ".join(problems) or "all dates share one seg3 transform",
        "info": {"crs": grid.crs, "res_m": grid.res,
                 "width": grid.width, "height": grid.height,
                 "bounds": [round(v, 2) for v in grid.bounds],
                 "n_dates": len(seg3)},
    }


def check_dem_plausibility(data_root: Path) -> list[dict]:
    """Tier 1.12/1.13: the DEM must be bare earth and must fall downstream."""
    try:
        import numpy as np

        from flooddepth.grid import build_grid
        from flooddepth.sources.dem import DemAdapter, DemConfig
    except ImportError as exc:
        return [{"name": "dem_plausibility", "verdict": SKIP,
                 "detail": f"rasterio/numpy unavailable: {exc}"}]

    all_tiles = sorted((data_root / "sentinel1/rtc20m").glob("*.tif"))
    if not all_tiles:
        return [{"name": "dem_plausibility", "verdict": SKIP,
                 "detail": "no SAR tiles to build the grid from"}]

    grid = build_grid(all_tiles)
    dem_path = data_root / "dem/dem10m/dem10m_redriver_fargo_oslo.tif"
    if not dem_path.exists():
        return [{"name": "dem_plausibility", "verdict": FAIL,
                 "detail": f"{dem_path} not found"}]

    dem = DemAdapter(DemConfig(primary=dem_path, tiles=[], nodata=-9999.0)).load(grid)

    below = dem_below_datum_check(dem, grid)
    downstream = dem_downstream_check(dem, grid)

    out = []
    out.append({
        "name": "dem_is_bare_earth",
        "verdict": PASS if below["ok"] else FAIL,
        "detail": "; ".join(
            f"{r['site']}: DEM {r['dem_m']:.1f} vs datum {r['datum_m']:.1f} "
            f"({r['dem_minus_datum_m']:+.1f} m)"
            for r in below["stations"]) or "no gauge inside grid",
        "info": below,
    })
    out.append({
        "name": "dem_falls_downstream",
        "verdict": PASS if downstream["ok"] else WARN,
        "detail": (f"drop {downstream.get('drop_m')} m "
                   f"(need >= {downstream.get('min_required_m')} m), "
                   f"{downstream.get('non_monotonic_steps')} rising steps"),
        "info": downstream,
    })
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Check pipeline input contracts")
    ap.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    ap.add_argument("--grid", action="store_true", help="also check the canonical grid")
    ap.add_argument("--sha", action="store_true", help="hash first file of each family")
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args()

    if not args.data_root.exists():
        print(f"data root not found: {args.data_root}")
        return 1

    gauges = _load_gauges(args.data_root)
    rows = [check_family(s, args.data_root, args.sha, gauges)
            for s in red_river_2023_inputs()]
    if args.grid:
        rows.append(check_grid(args.data_root))
        rows.extend(check_dem_plausibility(args.data_root))

    width = max(len(r["name"]) for r in rows)
    for r in rows:
        n = f"[{r['n_files']}]" if "n_files" in r else ""
        print(f"{r['verdict']:4s}  {r['name']:{width}s} {n:7s} {r['detail'][:104]}")
        if r.get("notes"):
            print(f"      {'':{width}s} note: {r['notes']}")

    fails = sum(r["verdict"] == FAIL for r in rows)
    warns = sum(r["verdict"] == WARN for r in rows)
    passes = sum(r["verdict"] == PASS for r in rows)
    skips = sum(r["verdict"] == SKIP for r in rows)
    print(f"\n{len(rows)} checks: {passes} pass, {warns} warn, "
          f"{fails} fail, {skips} skip")

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(rows, indent=2), encoding="utf-8")
        print(f"report -> {args.json}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
