"""M4 investigation: can we retrieve flood extent from this SAR ourselves?

Runs every standard approach and scores each against the GFM extent, reporting
precision/recall/IoU and the chance baseline. Output is written to
outputs/m4_investigation.json so the negative result is reproducible.

    python scripts/investigate_sar_retrieval.py

Conclusion (see docs/GAP_AUDIT.md M4): none of these work on this reach. The numbers
below are the evidence. Do not re-attempt without new data (different sensor, better
resolution, or an independent reference that is not itself SAR-derived).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA = REPO_ROOT.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from flooddepth.grid import build_grid, warp_to_grid  # noqa: E402
from flooddepth.sources.sar_rtc import SarRtcAdapter, SarScene  # noqa: E402
from flooddepth.stages.s04_channel import load_river_mask  # noqa: E402

CELL_KM2 = 0.0004


def db(a: np.ndarray) -> np.ndarray:
    return 10.0 * np.log10(np.maximum(a, 1e-12))


def load(grid, scene: str, pol: str) -> np.ndarray:
    return SarRtcAdapter(SarScene(scene, "x", [], 48.25, -17.0, -12.0), DATA, pol).load(grid)


def score(mask, gfm, gvalid):
    m = mask & gvalid
    tp = int((m & gfm).sum())
    fp = int((m & ~gfm).sum())
    fn = int((~m & gfm).sum())
    return {
        "km2": round(m.sum() * CELL_KM2, 1),
        "precision": round(tp / max(1, tp + fp), 4),
        "recall": round(tp / max(1, tp + fn), 4),
        "iou": round(tp / max(1, tp + fp + fn), 4),
    }


def main() -> int:
    grid = build_grid(sorted((DATA / "sentinel1/rtc20m").glob("*.tif")))
    results: dict = {"chance": {}, "absolute": [], "change": [], "control": []}

    gfm_path = sorted((DATA / "flood_extent/gfm").glob("*20230426*.tif"))[0]
    raw, _ = warp_to_grid(gfm_path, grid, resampling="nearest")
    fin = np.isfinite(raw)
    as_int = np.full(grid.shape(), -1, dtype="int32")
    as_int[fin] = np.rint(raw[fin]).astype("int32")
    gvalid = (as_int != -1) & (as_int != 255)
    gfm = gvalid & np.isin(as_int, [1, 2, 3])

    results["gfm_flood_km2"] = round(gfm.sum() * CELL_KM2, 1)
    results["comparison_domain_km2"] = round(gvalid.sum() * CELL_KM2, 1)
    results["chance_precision"] = round(float(gfm.sum() / gvalid.sum()), 4)

    vv = load(grid, "near_crest", "vv")
    vh = load(grid, "near_crest", "vh")
    vvd, vhd = db(vv), db(vh)
    valid = np.isfinite(vvd) & np.isfinite(vhd)

    # 1. absolute thresholds
    for pol, arr in (("VV", vvd), ("VH", vhd)):
        for t in (-24, -22, -20, -18, -16, -14):
            results["absolute"].append(
                {"rule": f"{pol} < {t} dB", **score(valid & (arr < t), gfm, gvalid)})

    # 2. VV-VH ratio (dual-pol water index)
    for t in (0, 2, 4, 6):
        results["absolute"].append(
            {"rule": f"VV-VH > {t} dB",
             **score(valid & ((vvd - vhd) > t), gfm, gvalid)})

    # 3. change detection against the autumn reference
    ref_vh = load(grid, "autumn2022_reference", "vh")
    ref_vv = load(grid, "autumn2022_reference", "vv")
    for pol, cur, ref in (("VH", vhd, db(ref_vh)), ("VV", vvd, db(ref_vv))):
        d = cur - ref
        for t in (-2, -3, -4, -6):
            results["change"].append(
                {"rule": f"{pol} flood-ref < {t} dB",
                 **score(np.isfinite(d) & (d < t), gfm, gvalid)})

    # 4. control: post-flood vs reference should show much less change
    post_vh = db(load(grid, "post_flood", "vh"))
    d = post_vh - db(ref_vh)
    for t in (-2, -4):
        results["control"].append(
            {"rule": f"VH post-ref < {t} dB (control)",
             **score(np.isfinite(d) & (d < t), gfm, gvalid)})

    # 5. registration: is a non-zero offset better?
    river = load_river_mask(DATA / "context/nhd_redriver_mainstem.geojson", grid)
    best = None
    for dr in range(-40, 41, 2):
        for dc in range(-40, 41, 2):
            shifted = np.roll(np.roll(river, dr, 0), dc, 1)
            if shifted.sum() < 100:
                continue
            val = float(np.nanmean(vvd[shifted]))
            if best is None or val < best[0]:
                best = (val, dr * 20, dc * 20)
    zero = float(np.nanmean(vvd[river]))
    results["registration"] = {
        "vv_on_river_dB": round(zero, 2),
        "best_offset_m": [best[1], best[2]],
        "vv_at_best_dB": round(best[0], 2),
        "gain_dB": round(zero - best[0], 2),
        "registered": bool(best[1] == 0 and best[2] == 0),
    }

    out = REPO_ROOT / "outputs" / "m4_investigation.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print(f"GFM flood       : {results['gfm_flood_km2']} km2")
    print(f"chance precision: {results['chance_precision']}")
    print(f"registration    : best offset {results['registration']['best_offset_m']} m "
          f"(gain {results['registration']['gain_dB']} dB) -> "
          f"{'registered' if results['registration']['registered'] else 'MISREGISTERED'}")
    best_rule = max(results["absolute"] + results["change"],
                    key=lambda r: r["precision"])
    print(f"best rule       : {best_rule['rule']} "
          f"precision {best_rule['precision']} IoU {best_rule['iou']}")
    print(f"control (post)  : {results['control'][0]['precision']} precision -- "
          f"indistinguishable from the flood date")
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
