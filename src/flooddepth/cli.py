"""CLI entry point. Stages land here as they are implemented."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def _load_config(path: Path) -> dict:
    try:
        import tomllib
    except ModuleNotFoundError:  # pragma: no cover
        raise SystemExit("Python >= 3.11 required (tomllib)")
    with path.open("rb") as fh:
        return tomllib.load(fh)


def cmd_check(args: argparse.Namespace) -> int:
    from flooddepth.registry import DEFAULT_DATA_ROOT
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    import check_inputs

    rows = [check_inputs.check_family(s, DEFAULT_DATA_ROOT, False, check_inputs._load_gauges(DEFAULT_DATA_ROOT))
            for s in check_inputs.red_river_2023_inputs()]
    rows.append(check_inputs.check_grid(DEFAULT_DATA_ROOT))
    fails = sum(r["verdict"] == "FAIL" for r in rows)
    for r in rows:
        print(f"{r['verdict']:4s}  {r['name']}")
    print(f"\n{fails} failure(s)")
    return 1 if fails else 0


def cmd_plan(args: argparse.Namespace) -> int:
    """Show what would run, and on which files. No computation."""
    cfg = _load_config(Path(args.config))
    print(f"run_id      : {cfg['run']['run_id']}")
    print(f"grid        : {cfg['grid']['crs']} @ {cfg['grid']['res_m']} m")
    print(f"AOI bbox    : {cfg['aoi']['bbox']}")
    print(f"scenes      : {len(cfg['scenes'])}")
    for s in cfg["scenes"]:
        print(f"  - {s['name']:24s} {s['utc']}  role={s['role']:12s} "
              f"north<={s['valid_aoi_north']}")
    print(f"mask        : {cfg['mask']['method']}")
    print(f"permanent   : {'on' if cfg['permanent_water']['enabled'] else 'OFF (blocked)'}")
    print(f"channel     : {'on' if cfg['channel']['enabled'] else 'off'}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    """Run every configured scene end to end: mask -> FwDET -> uncertainty -> validate."""
    import numpy as np

    from flooddepth.grid import (
        build_grid, crop_grid, extend_grid, grid_memory_mb, warp_to_grid,
    )
    from flooddepth.run import (
        build_manifest, sha256_file, write_bool_raster, write_json, write_raster,
    )
    from flooddepth.sources.dem import DemAdapter, DemConfig
    from flooddepth.sources.flood_mask import GfmAdapter
    from flooddepth.sources.gauges import GaugeAdapter
    from flooddepth.sources.sar_rtc import SarRtcAdapter, SarScene
    from flooddepth.stages.s01_mask import build_mask
    from flooddepth.stages.s03_fwdet import (
        build_cost_barrier, coastal_filter, compute_wse, compute_wse_edt,
        filter_disconnected,
    )
    from flooddepth import qa as _qa_mod  # noqa: F401
    from flooddepth.qa import gate_run_grid_consistency, run_scene_gates, summarise
    from flooddepth.stages.s05_uncertainty import sigma_depth
    from flooddepth.stages.s02_watermask import (
        remove_permanent_water, remove_unfloodable_landcover,
    )
    from flooddepth.stages.s04_channel import build_channel_prior, load_river_mask
    from flooddepth.stages.s06_validate import GaugeObs, sample_raster_at, validate

    cfg_path = Path(args.config)
    cfg = _load_config(cfg_path)
    repo_root = Path(__file__).resolve().parents[2]
    data_root = (repo_root / cfg["run"]["data_root"]).resolve()
    run_dir = repo_root / cfg["run"]["out_root"] / cfg["run"]["run_id"]
    run_dir.mkdir(parents=True, exist_ok=True)

    # ---- canonical grid from the SAR corridor ----
    all_tiles = sorted((data_root / "sentinel1/rtc20m").glob("*.tif"))
    grid = build_grid(all_tiles)

    # The corridor tiles stop at 46.755 N, which excludes Hickson (46.6595 N). The
    # Hickson->Fargo segment is in rtc_utm15/seg1; extend the grid so it is usable.
    seg1_all = sorted((data_root / "sentinel1/rtc_utm15").glob("*.tif"))
    if seg1_all:
        before = (grid.width, grid.height)
        grid = extend_grid(grid, seg1_all)
        if (grid.width, grid.height) != before:
            print(f"grid extended for seg1: {before[0]}x{before[1]} -> "
                  f"{grid.width}x{grid.height}")

    print(f"grid: {grid.crs} {grid.width}x{grid.height} @ {grid.res} m "
          f"({grid.width * grid.height / 1e6:.1f} Mpx)")

    # optional AOI subset, for development on memory-limited machines
    crop = args.bbox or cfg.get("run", {}).get("bbox_subset")
    if crop:
        grid = crop_grid(grid, tuple(float(v) for v in crop))
        print(f"crop: {grid.width}x{grid.height} @ {grid.res} m "
              f"({grid.width * grid.height / 1e6:.2f} Mpx, "
              f"~{grid_memory_mb(grid):.0f} MB working set)")

    # ---- DEM (shared across scenes) ----
    dem_cfg = cfg["dem"]
    tiles = sorted(data_root.glob(dem_cfg["tiles_glob"])) if dem_cfg.get("tiles_glob") else []
    dem_adapter = DemAdapter(DemConfig(
        primary=data_root / dem_cfg["primary"], tiles=tiles,
        resampling=dem_cfg.get("resampling", "bilinear"),
        nodata=float(dem_cfg.get("nodata", -9999.0)),
    ))
    dem = dem_adapter.load(grid)
    dem_valid = np.isfinite(dem)
    print(f"DEM: {dem_adapter.describe()['source']} valid={dem_valid.mean():.1%} "
          f"range={np.nanmin(dem):.1f}-{np.nanmax(dem):.1f} m")

    # ---- provenance accumulator (filled after gauges are loaded) ----
    inputs: list[dict] = []
    stage_stats: dict = {}
    summary: list[dict] = []
    all_gates: dict = {}

    # ---- river centreline (for the channel prior) ----
    river_path = data_root / cfg["context"]["river_centrelines"] \
        if cfg.get("context", {}).get("river_centrelines") else None

    # ---- static layers for s02 (loaded once) ----
    occ = sea = nlcd = None
    if cfg.get("permanent_water", {}).get("enabled", False):
        occ_path = data_root / cfg["permanent_water"]["occurrence"]
        sea_path = data_root / cfg["permanent_water"]["seasonality"]
        if occ_path.exists():
            occ, _ = warp_to_grid(occ_path, grid, resampling="nearest")
        if sea_path.exists():
            sea, _ = warp_to_grid(sea_path, grid, resampling="nearest")
    if cfg.get("landcover", {}).get("path"):
        lc_path = data_root / cfg["landcover"]["path"]
        if lc_path.exists():
            nlcd, _ = warp_to_grid(lc_path, grid, resampling="nearest")

    # ---- flood-extent source ----
    mask_method = cfg["mask"].get("method", "gfm")
    gfm = None
    if mask_method == "gfm":
        gfm = GfmAdapter(data_root,
                         max_hours_apart=float(cfg["mask"].get("gfm_max_hours_apart", 24)))
        inputs.append(gfm.describe())

    # ---- gauges ----
    gauge_adapter = GaugeAdapter(data_root, data_root / cfg["validation"]["gauge_lonlat"])
    series = gauge_adapter.load_all()
    in_reach = set(cfg["validation"]["in_reach"])
    inputs += [dem_adapter.describe(), gauge_adapter.describe()]


    scene_filter = set(args.scenes.split(",")) if args.scenes else None
    scenes = [s for s in cfg["scenes"]
              if scene_filter is None or s["name"] in scene_filter]

    if not scenes:
        available = ", ".join(s["name"] for s in cfg["scenes"])
        raise SystemExit(
            f"--scenes {args.scenes!r} matched no configured scene.\\n"
            f"  available: {available}")
    if scene_filter and len(scenes) != len(scene_filter):
        matched = {s["name"] for s in scenes}
        missing = sorted(scene_filter - matched)
        raise SystemExit(f"--scenes matched {len(scenes)} of {len(scene_filter)}; "
                         f"unknown: {missing}")

    for scene_cfg in scenes:
        name = scene_cfg["name"]
        print(f"\n[{name}] {scene_cfg['utc']}")
        scene = SarScene(
            name=name, utc=scene_cfg["utc"], segments=scene_cfg["segments"],
            valid_aoi_north=float(scene_cfg["valid_aoi_north"]),
            vh_threshold_db=float(scene_cfg["vh_threshold_db"]),
            vv_threshold_db=float(scene_cfg["vv_threshold_db"]),
        )
        vv_ad = SarRtcAdapter(scene, data_root, "vv")
        vh_ad = SarRtcAdapter(scene, data_root, "vh")
        vv = vv_ad.load(grid)
        vh = vh_ad.load(grid)
        inputs += [vv_ad.describe(), vh_ad.describe()]

        # s01 - mask
        if mask_method == "gfm":
            gm = gfm.load(scene.utc, grid) if gfm is not None else None
            if gm is None:
                print(f"  s01: no GFM coverage near {scene.utc} - SKIPPING scene")
                # Remove any products left by an earlier configuration, so a skipped
                # scene cannot masquerade as current output (audit finding #10/#12).
                for sub, suffix in (("mask", "mask.tif"), ("wse", "wse.tif"),
                                    ("depth", "depth.tif"),
                                    ("depth", "depth_sigma.tif"),
                                    ("qa", "checks.json"),
                                    ("validation", "gauges.json")):
                    stale = run_dir / sub / f"{name}_{suffix}"
                    if stale.exists():
                        stale.unlink()
                        print(f"       removed stale {sub}/{stale.name}")
                summary.append({"scene": name, "utc": scene.utc,
                                "role": scene_cfg["role"], "status": "skipped_no_gfm"})
                continue
            raw_mask = gm.mask
            mask_stats = gm.stats
            print(f"  s01 mask [gfm {gm.scene_date}]: "
                  f"water={gm.stats['water_km2']:,.0f} km2 "
                  f"({gm.stats['water_px']:,} px), "
                  f"GFM valid over {gm.stats['valid_frac_of_grid']:.0%} of grid")
        else:
            mask_res = build_mask(
                vv, vh, vh_threshold_db=scene.vh_threshold_db,
                vv_threshold_db=scene.vv_threshold_db,
                speckle_disk_px=int(cfg["mask"]["speckle_disk_px"]),
            )
            raw_mask = mask_res.mask
            mask_stats = mask_res.stats
            print(f"  s01 mask [vh_threshold]: water={mask_res.stats['water_frac']:.1%} "
                  f"VV-agree={mask_res.stats['vv_agreement']:.2f}")

        # s02 - remove permanent water and unfloodable land cover
        wm = remove_permanent_water(
            raw_mask, occ,
            occurrence_pct=float(cfg["permanent_water"].get("occurrence_pct", 50)),
            seasonality=sea,
            max_months=cfg["permanent_water"].get("max_months"),
        )
        lc = remove_unfloodable_landcover(
            wm.mask, nlcd,
            also_open_water=bool(cfg["landcover"].get("also_open_water", False)),
        )
        raw_mask = lc.mask
        watermask_stats = {"jw": wm.stats, "nlcd": lc.stats}
        print(f"  s02 watermask: -{wm.stats.get('removed_frac', 0):.1%} permanent water, "
              f"-{lc.stats.get('removed_frac', 0):.1%} unfloodable lc "
              f"-> {int(raw_mask.sum()):,} px")

        mask, filt = filter_disconnected(
            raw_mask, dem_valid,
            min_component_px=int(cfg["mask"].get("min_component_px", 0)))

        cf = {"enabled": False}
        if cfg["fwdet"].get("coastal_filter", False):
            mask, cf = coastal_filter(
                mask, dem_valid,
                min_component_px=int(cfg["mask"].get("min_component_px", 100)))
            cf["enabled"] = True
            print(f"  s03 coastal filter: {cf['dropped']} dropped, "
                  f"{cf['kept']} kept")
        print(f"  s03 filter: {filt['components']} components -> {filt.get('kept', 0)} kept "
              f"(fill={filt['dropped_fill']}, small={filt['dropped_small']}, "
              f"largest={filt.get('largest_kept_px', 0)} px)")

        # s03 - FwDET
        barrier = None
        if cfg["fwdet"].get("cost_raster", False):
            gy, gx = np.gradient(np.where(np.isfinite(dem), dem, np.nanmedian(dem)),
                                 grid.res, grid.res)
            slope = np.degrees(np.arctan(np.hypot(gx, gy)))
            perm = None
            if occ is not None:
                perm = np.isfinite(occ) & (occ >= float(
                    cfg["permanent_water"].get("occurrence_pct", 50)))
            barrier = build_cost_barrier(mask, perm, slope,
                                         slope_max_deg=float(
                                             cfg["fwdet"].get("slope_max_deg", 10.0)))

        method = cfg["fwdet"].get("interp_method", "edt")
        if method == "edt":
            fw = compute_wse_edt(mask, dem, barrier=barrier,
                                 smooth_sigma=float(cfg["fwdet"].get("smooth_sigma", 2.0)))
        else:
            fw = compute_wse(mask, dem, interp_method=method, barrier=barrier)
        if "reason" in fw.stats:
            print(f"  s03: SKIPPED ({fw.stats['reason']})")
        else:
            print(f"  s03 [{fw.stats.get('method','linear')}] WSE: "
                  f"{fw.stats['wse_min']:.1f}-{fw.stats['wse_max']:.1f} m, "
                  f"depth max={fw.stats['depth_max']:.2f} m, "
                  f"flood px={fw.stats['flood_px']:,}")

        # s05 - uncertainty
        sigma = sigma_depth(
            fw.depth,
            shallow_m=float(cfg["uncertainty"]["shallow_m"]),
            deep_m=float(cfg["uncertainty"]["deep_m"]),
            deep_threshold_m=float(cfg["uncertainty"]["deep_threshold_m"]),
        )

        # s06 - validation
        obs = []
        for site, ser in series.items():
            if site not in in_reach:
                continue
            wse_obs = GaugeAdapter.at_time(ser, scene.utc)
            if wse_obs is not None:
                obs.append(GaugeObs(site, ser.name, ser.lat, ser.lon, wse_obs))
        val = validate(fw.wse, grid, obs, mask=mask)

        # ---- channel-anchored water surface, spatially held out ----
        chan = {"enabled": cfg.get("channel", {}).get("enabled", False)}
        if chan["enabled"] and river_path is not None and river_path.exists() and len(obs) >= 3:
            river = load_river_mask(river_path, grid)
            pts = [{"site": o.site, "lat": o.lat, "lon": o.lon, "wse_m": o.wse_obs}
                   for o in obs]
            fold_errors = []
            for holdout in [o.site for o in obs]:
                prior = build_channel_prior(river, grid, pts, holdout_site=holdout,
                                            cfg=cfg.get("channel", {}))
                if "reason" in prior.stats:
                    continue
                held = next(o for o in obs if o.site == holdout)
                pred = sample_raster_at(prior.wse, grid, held.lat, held.lon, window=3)
                if np.isfinite(pred):
                    fold_errors.append({"site": holdout, "obs": round(held.wse_obs, 3),
                                        "pred": round(pred, 3),
                                        "residual": round(pred - held.wse_obs, 3)})
            if fold_errors:
                res = np.array([f["residual"] for f in fold_errors])
                chan.update({
                    "n_folds": len(fold_errors),
                    "me": round(float(res.mean()), 3),
                    "mae": round(float(np.abs(res).mean()), 3),
                    "rmse": round(float(np.sqrt((res ** 2).mean())), 3),
                    "folds": fold_errors,
                    "river_px": int(river.sum()),
                })
                print(f"  s04 channel prior: n_folds={len(fold_errors)} "
                      f"ME={chan['me']:+.2f} MAE={chan['mae']:.2f} RMSE={chan['rmse']:.2f} m")
        if val["n"]:
            print(f"  s06: n={val['n']} ME={val['me']:+.2f} MAE={val['mae']:.2f} "
                  f"RMSE={val['rmse']:.2f} m")
            skipped = [r for r in val["rows"] if r["status"] != "ok"]
            for r in skipped:
                print(f"       skipped {r['site']}: {r['status']}")
        else:
            print(f"  s06: no gauge predictions")

        # ---- outputs ----
        out_mask = run_dir / "mask" / f"{name}_mask.tif"
        out_wse = run_dir / "wse" / f"{name}_wse.tif"
        out_depth = run_dir / "depth" / f"{name}_depth.tif"
        out_sigma = run_dir / "depth" / f"{name}_depth_sigma.tif"
        write_bool_raster(out_mask, mask, grid)
        write_raster(out_wse, fw.wse, grid)
        write_raster(out_depth, fw.depth, grid)
        write_raster(out_sigma, sigma, grid)
        write_json(run_dir / "validation" / f"{name}_gauges.json", val)

        valid_depth = fw.depth[np.isfinite(fw.depth)]
        # --- Tier 2 QA gates, computed rather than asserted ---------------------
        gate_results = run_scene_gates(
            raster_paths={"mask": out_mask, "wse": out_wse,
                          "depth": out_depth, "sigma": out_sigma},
            grid=grid, depth=fw.depth, mask=mask, validation=val,
            filter_stats=filt,
        )
        gate_summary = summarise(gate_results)
        all_gates[name] = gate_results
        qa = {
            "scene": name,
            "mask": mask_stats,
            "watermask": watermask_stats,
            "filter": filt,
            "coastal_filter": cf,
            "fwdet": fw.stats,
            "channel": chan,
            "gates": gate_results,
            "gate_summary": gate_summary,
        }
        write_json(run_dir / "qa" / f"{name}_checks.json", qa)
        stage_stats[name] = {"mask": mask_stats,
            "watermask": watermask_stats, "fwdet": fw.stats, "channel": chan,
                             "validation": {k: v for k, v in val.items() if k != "rows"}}
        summary.append({
            "scene": name, "utc": scene_cfg["utc"], "role": scene_cfg["role"],
            "water_frac": mask_stats.get("water_frac", mask_stats.get("valid_frac_of_grid")),
            "flood_px": fw.stats.get("flood_px", 0),
            "depth_max_m": fw.stats.get("depth_max"),
            "depth_mean_m": fw.stats.get("depth_mean"),
            "gauge_n": val.get("n", 0), "gauge_me": val.get("me"),
            "gauge_mae": val.get("mae"), "gauge_rmse": val.get("rmse"),
        })

    # Write the JSON artefacts FIRST, then hash the directory, so manifest.json and
    # summary.json get correct hashes. Hashing before writing them hashed the previous
    # run's files (audit finding #9).
    write_json(run_dir / "validation" / "summary.json", summary)

    outputs = [{"path": str(p.relative_to(run_dir)), "sha256": sha256_file(p)}
               for p in sorted(run_dir.rglob("*"))
               if p.is_file() and p.name != "manifest.json"]
    manifest = build_manifest(
        run_id=cfg["run"]["run_id"], config_path=cfg_path,
        code_version=cfg["run"]["code_version"],
        inputs=inputs, outputs=outputs, stage_stats=stage_stats,
    )
    write_json(run_dir / "manifest.json", manifest)

    # --- run-level gates -------------------------------------------------------
    run_gates = {"2.12_run_grid_consistency": gate_run_grid_consistency(run_dir)}
    run_gate_summary = summarise(
        {k: {"passed": v[0], "detail": v[1]} for k, v in run_gates.items()})
    write_json(run_dir / "qa" / "run_checks.json",
               {"gates": {k: {"passed": v[0], "detail": v[1]}
                          for k, v in run_gates.items()},
                "summary": run_gate_summary})

    failed_scenes = [s for s, gs in all_gates.items()
                     if any(v.get("passed") is False for v in gs.values())]
    if run_gate_summary["failed"]:
        failed_scenes.append("<run>")
    print(f"\nwrote {run_dir}")
    print(f"manifest: {run_dir / 'manifest.json'}")
    if failed_scenes:
        print(f"\nQA GATE FAILURES in {len(failed_scenes)} scene(s): "
              + ", ".join(sorted(failed_scenes)))
        for s in sorted(failed_scenes):
            if s == "<run>":
                for k, v in run_gates.items():
                    if v[0] is False:
                        print(f"  run: {k}: {v[1]}")
            else:
                bad = [k for k, v in all_gates[s].items() if v.get("passed") is False]
                print(f"  {s}: {bad}")
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="flooddepth", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_check = sub.add_parser("check", help="verify input contracts")
    p_check.set_defaults(func=cmd_check)

    p_plan = sub.add_parser("plan", help="print the run plan without computing")
    p_plan.add_argument("--config", default="configs/red_river_2023.toml")
    p_plan.set_defaults(func=cmd_plan)

    p_run = sub.add_parser("run", help="run the pipeline end to end")
    p_run.add_argument("--config", default="configs/red_river_2023.toml")
    p_run.add_argument("--bbox", nargs=4, type=float, metavar=("W", "S", "E", "N"),
                       default=None,
                       help="restrict to a lon/lat box, e.g. --bbox -96.85 46.80 -96.72 46.90")
    p_run.add_argument("--scenes", default=None,
                       help="comma-separated scene names, e.g. --scenes near_crest")
    p_run.set_defaults(func=cmd_run)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
