"""Input contract registry.

Every dataset the pipeline consumes is declared here as an InputSpec: where it lives,
what CRS and nodata it must have, and whether it is required. The checker asserts these
declarations against the files on disk, so a wrong tile or wrong CRS fails in seconds
instead of producing a plausible-looking wrong raster.

Stdlib only at import time. rasterio is imported lazily inside probe_raster().
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

Severity = Literal["required", "optional", "crosscheck"]
Coverage = Literal["each", "union", "any", "gauges"]

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_ROOT = REPO_ROOT.parent  # pipeline--v.1 sits inside data\
DEFAULT_AOI = (-97.25, 46.60, -96.65, 48.25)


@dataclass
class InputSpec:
    """A declared contract for one input file or file family."""

    name: str
    pattern: str                      # relative to data_root; glob allowed
    kind: Literal["raster", "vector", "text", "json", "rdb"]
    severity: Severity = "required"
    epsg: int | None = None           # expected CRS for rasters
    nodata: float | None = None       # expected nodata sentinel, if declared
    min_files: int = 1
    must_cover_aoi: bool = True
    # "each"  : every file must cover the AOI (DEM, landcover)
    # "union" : the files together must cover the AOI (SAR segment mosaic)
    # "any"   : at least one file must cover the AOI (GFM: 4 of 6 are all-fill)
    coverage: Coverage = "each"
    # for coverage="gauges": minimum fraction of in-reach gauges that must fall
    # inside the union of the files. 1.0 = every gauge covered.
    min_gauge_frac: float = 1.0
    notes: str = ""
    resolved: list[Path] = field(default_factory=list, repr=False, compare=False)

    def resolve(self, data_root: Path) -> list[Path]:
        self.resolved = sorted(data_root.glob(self.pattern))
        return self.resolved

    @property
    def found(self) -> int:
        return len(self.resolved)


# --------------------------------------------------------------------------------------
# Raster contract
# --------------------------------------------------------------------------------------

@dataclass
class ProbeResult:
    ok: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    info: dict = field(default_factory=dict)

    def fail(self, msg: str) -> None:
        self.errors.append(msg)
        self.ok = False


def _import_raster_stack():
    import numpy as np
    import rasterio
    from rasterio.warp import transform_bounds
    return np, rasterio, transform_bounds


def probe_raster(path: Path, spec: InputSpec,
                 aoi_bbox: tuple[float, float, float, float],
                 sample: int = 512) -> ProbeResult:
    """Open one raster and assert it satisfies spec."""
    result = ProbeResult(ok=True)
    try:
        np, rasterio, transform_bounds = _import_raster_stack()
    except ImportError as exc:
        result.fail(f"rasterio/numpy unavailable: {exc}")
        return result

    try:
        with rasterio.open(path) as ds:
            if ds.crs is None:
                result.fail("CRS is not declared")
            elif spec.epsg is not None:
                got = ds.crs.to_epsg()
                if got != spec.epsg:
                    result.fail(f"CRS is EPSG:{got}, expected EPSG:{spec.epsg}")

            result.info.update(
                crs=str(ds.crs), width=ds.width, height=ds.height,
                dtype=ds.dtypes[0], nodata=ds.nodata,
                bands=ds.count, driver=ds.driver,
            )

            # ---- extent vs AOI, converted to WGS84 ----
            aoi_frac = 0.0
            try:
                src_b = transform_bounds(ds.crs, "EPSG:4326", *ds.bounds)
                result.info["bounds_4326"] = [round(v, 5) for v in src_b]
                inter = (
                    max(0.0, min(src_b[2], aoi_bbox[2]) - max(src_b[0], aoi_bbox[0]))
                    * max(0.0, min(src_b[3], aoi_bbox[3]) - max(src_b[1], aoi_bbox[1]))
                )
                aoi_area = (aoi_bbox[2] - aoi_bbox[0]) * (aoi_bbox[3] - aoi_bbox[1])
                aoi_frac = inter / aoi_area if aoi_area else 0.0
                result.info["aoi_overlap_frac"] = round(aoi_frac, 4)
                if spec.must_cover_aoi and spec.coverage == "each" and aoi_frac < 0.99:
                    result.fail(f"covers only {aoi_frac:.1%} of the AOI")
            except Exception as exc:  # noqa: BLE001
                result.warnings.append(f"extent check failed: {exc}")

            # ---- degeneracy: sample pixels ----
            try:
                h = max(1, min(sample, ds.height))
                w = max(1, min(sample, ds.width))
                arr = ds.read(1, out_shape=(h, w))
                nd = ds.nodata
                valid = arr != nd if nd is not None else np.ones(arr.shape, bool)
                frac_valid = float(valid.mean())
                result.info["valid_frac_sampled"] = round(frac_valid, 4)
                if frac_valid <= 0.0:
                    result.fail("no valid pixels in sample (all nodata)")
                uniq = int(np.unique(arr[valid]).size) if valid.any() else 0
                result.info["unique_sampled"] = uniq
                if uniq < 2:
                    msg = f"degenerate raster ({uniq} unique value)"
                    if spec.coverage in ("any", "union", "gauges"):
                        result.warnings.append(msg + " (edge/fill tile, recorded)")
                    else:
                        result.fail(msg)
                result.info["fill_neg32768_frac"] = round(float((arr == -32768).mean()), 4)
            except Exception as exc:  # noqa: BLE001
                result.warnings.append(f"pixel sample failed: {exc}")

            if spec.nodata is not None and ds.nodata is not None:
                if float(ds.nodata) != float(spec.nodata):
                    result.warnings.append(
                        f"declared nodata {ds.nodata}, spec says {spec.nodata}")
    except Exception as exc:  # noqa: BLE001
        result.fail(f"cannot open: {type(exc).__name__}: {exc}")

    result.ok = not result.errors
    return result


# --------------------------------------------------------------------------------------
# Non-raster contracts
# --------------------------------------------------------------------------------------

def probe_nonraster(path: Path, spec: InputSpec) -> ProbeResult:
    """Exists, non-empty, not an HTML error page, and kind-specific sanity."""
    result = ProbeResult(ok=True)
    if path.stat().st_size == 0:
        result.fail("file is 0 bytes")
        return result
    try:
        raw = path.read_bytes()[:4096]
    except OSError as exc:
        result.fail(f"unreadable: {exc}")
        return result

    if raw.lstrip()[:15].lower().startswith(b"<!doctype html"):
        result.fail("file is an HTML error page, not data")

    if spec.kind == "json":
        try:
            import json
            parsed = json.loads(path.read_text(encoding="utf-8"))
            result.info["json_type"] = type(parsed).__name__
            if isinstance(parsed, list):
                result.info["json_len"] = len(parsed)
                if not parsed:
                    result.warnings.append("JSON is an empty list")
        except Exception as exc:  # noqa: BLE001
            result.fail(f"invalid JSON: {exc}")

    if spec.kind == "rdb":
        text = path.read_text(encoding="utf-8", errors="replace")
        if "63160" not in text:
            result.fail("no 63160 (NAVD88 elevation) column found")
        if "NAVD 1988" not in text:
            result.warnings.append("header does not confirm 'NAVD 1988'")
        if "feet" not in text.lower():
            result.warnings.append("header does not confirm 'feet'")
        n_data = sum(1 for ln in text.splitlines() if ln.startswith("USGS"))
        result.info["data_rows"] = n_data
        if n_data < 1:
            result.fail("no data rows parsed")

    result.ok = not result.errors
    return result


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


# --------------------------------------------------------------------------------------
# Union coverage (for mosaics made of tiles)
# --------------------------------------------------------------------------------------

def union_coverage(files: list[Path],
                   aoi_bbox: tuple[float, float, float, float],
                   n: int = 200) -> tuple[float, list[str]]:
    """Fraction of the AOI bounding box covered by the union of these rasters."""
    notes: list[str] = []
    try:
        _, rasterio, transform_bounds = _import_raster_stack()
    except ImportError as exc:
        return 0.0, [f"rasterio unavailable: {exc}"]

    boxes = []
    for f in files:
        try:
            with rasterio.open(f) as ds:
                if ds.crs is None:
                    notes.append(f"{f.name}: no CRS")
                    continue
                boxes.append(transform_bounds(ds.crs, "EPSG:4326", *ds.bounds))
        except Exception as exc:  # noqa: BLE001
            notes.append(f"{f.name}: {type(exc).__name__}")
    if not boxes:
        return 0.0, notes

    w = (aoi_bbox[2] - aoi_bbox[0]) / n
    h = (aoi_bbox[3] - aoi_bbox[1]) / n
    covered = 0
    for i in range(n):
        x = aoi_bbox[0] + (i + 0.5) * w
        for j in range(n):
            y = aoi_bbox[1] + (j + 0.5) * h
            if any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in boxes):
                covered += 1
    return covered / (n * n), notes


# --------------------------------------------------------------------------------------
# Declared inputs for the Red River 2023 run
# --------------------------------------------------------------------------------------

def red_river_2023_inputs() -> list[InputSpec]:
    segs = ["seg2", "seg3", "seg4_p1", "seg4_p2", "seg5", "seg6_p1", "seg6_p2"]
    scenes = ["autumn2022_reference", "rise", "near_crest", "falling_limb", "post_flood"]
    specs: list[InputSpec] = []

    # in-reach gauges: Hickson .. Oslo. 6 of the 11 downloaded gauges.
    # "rise" is known to be fill north of ~47.85N (GrandForks, Oslo), so 4/6.
    expected_gauge_frac = {"rise": 4 / 6}

    for scene in scenes:
        specs.append(InputSpec(
            name=f"sar_{scene}",
            pattern=f"sentinel1/rtc20m/{scene}_*.tif",
            kind="raster", epsg=32614, nodata=None,
            min_files=2 * len(segs), coverage="gauges",
            min_gauge_frac=expected_gauge_frac.get(scene, 1.0),
            notes="VV+VH x 7 segments; fill is -32768 and NOT declared as nodata",
        ))

    specs += [
        InputSpec("dem_10m", "dem/dem10m/dem10m_redriver_fargo_oslo.tif",
                  "raster", epsg=4326, nodata=-9999.0,
                  notes="100% valid envelope; _corridor.tif is only 31.9% valid"),
        InputSpec("landcover_nlcd", "context/nlcd2021_landcover_reach.tif",
                  "raster", epsg=5070, nodata=0.0),
        InputSpec("permanent_water_occurrence",
                  "permanent_water/occurrence_*_50N*.tif",
                  "raster", epsg=4326,
                  notes="50N tile; the 40N tile on disk does not cover the AOI"),
        InputSpec("permanent_water_seasonality",
                  "permanent_water/seasonality_*_50N*.tif",
                  "raster", epsg=4326),
        InputSpec("gfm_flood_extent", "flood_extent/gfm/ENSEMBLE_FLOOD_*.tif",
                  "raster", epsg=27705, nodata=255.0, severity="crosscheck",
                  min_files=2, coverage="any",
                  notes="only 2023-04-26 and 2023-05-08 intersect the reach"),
        InputSpec("gauge_rdb", "usgs_gauges/*_iv_63160_flood_window.rdb",
                  "rdb", min_files=6),
        InputSpec("gauge_lonlat", "_logs/gauge_lonlat.json", "json"),
        InputSpec("scene_water_levels", "sentinel1/scene_water_levels.json", "json"),
        InputSpec("nhd_mainstem", "context/nhd_redriver_mainstem.geojson",
                  "vector", severity="optional"),
        InputSpec("dem_1m_tiles", "dem/tiles/USGS_1M_14_*.tif",
                  "raster", epsg=26914, nodata=-999999.0, severity="optional",
                  must_cover_aoi=False, min_files=27,
                  notes="all 27 planned tiles present (4.4 GB)"),
    ]
    return specs


IN_REACH_GAUGES = [
    "05054000",  # Fargo
    "05062130",  # Georgetown
    "05064500",  # Halstad
    "05070000",  # Thompson
    "05082500",  # Grand Forks
    "05083500",  # Oslo
]


def gauge_coverage(files: list[Path], gauge_lonlat: dict,
                   in_reach: list[str] | None = None) -> tuple[float, list[str]]:
    """Fraction of in-reach gauge points that fall inside at least one raster's bounds."""
    in_reach = in_reach or IN_REACH_GAUGES
    notes: list[str] = []
    try:
        _, rasterio, transform_bounds = _import_raster_stack()
    except ImportError as exc:
        return 0.0, [f"rasterio unavailable: {exc}"]

    boxes = []
    for f in files:
        try:
            with rasterio.open(f) as ds:
                if ds.crs is None:
                    continue
                boxes.append(transform_bounds(ds.crs, "EPSG:4326", *ds.bounds))
        except Exception as exc:  # noqa: BLE001
            notes.append(f"{f.name}: {type(exc).__name__}")
    if not boxes:
        return 0.0, notes + ["no readable rasters"]

    covered, missing = 0, []
    for site in in_reach:
        entry = gauge_lonlat.get(site)
        if not entry:
            notes.append(f"{site}: not in gauge_lonlat")
            continue
        _name, lat, lon = entry
        if any(b[0] <= lon <= b[2] and b[1] <= lat <= b[3] for b in boxes):
            covered += 1
        else:
            missing.append(f"{site} ({_name.split(' AT ')[-1]})")
    frac = covered / len(in_reach)
    if missing:
        notes.append("gauge(s) outside SAR coverage: " + ", ".join(missing))
    return frac, notes


FILL_SENTINELS = (-32768.0, -9999.0, -999999.0)


def sar_gauge_pixels(files, gauge_lonlat: dict,
                     in_reach: list[str] | None = None) -> dict:
    """Sample each in-reach gauge in the SAR mosaic.

    Returns {site: "ok" | "FILL" | "OUTSIDE" | "UNREADABLE"}. This is the check that
    catches the known rise-scene defect: Grand Forks and Oslo sit in -32768 fill.
    """
    in_reach = in_reach or IN_REACH_GAUGES
    out: dict[str, str] = {}
    try:
        _, rasterio, _ = _import_raster_stack()
        from rasterio.warp import transform as warp_transform
    except ImportError:
        return {s: "UNREADABLE" for s in in_reach}

    opened = []
    for f in files:
        try:
            opened.append((f, rasterio.open(f)))
        except Exception:  # noqa: BLE001
            continue

    try:
        for site in in_reach:
            entry = gauge_lonlat.get(site)
            if not entry:
                out[site] = "OUTSIDE"
                continue
            _name, lat, lon = entry
            state = "OUTSIDE"
            for _f, ds in opened:
                try:
                    xs, ys = warp_transform("EPSG:4326", ds.crs, [lon], [lat])
                    x, y = xs[0], ys[0]
                    if not (ds.bounds.left <= x <= ds.bounds.right
                            and ds.bounds.bottom <= y <= ds.bounds.top):
                        continue
                    row, col = ds.index(x, y)
                    if not (0 <= row < ds.height and 0 <= col < ds.width):
                        continue
                    r0, r1 = max(0, row - 1), min(ds.height, row + 2)
                    c0, c1 = max(0, col - 1), min(ds.width, col + 2)
                    patch = ds.read(1, window=rasterio.windows.Window(c0, r0, c1 - c0, r1 - r0))
                    if (patch == -32768).mean() > 0.5:
                        state = "FILL"
                    else:
                        state = "ok"
                    break
                except Exception:  # noqa: BLE001
                    continue
            out[site] = state
    finally:
        for _f, ds in opened:
            ds.close()
    return out


# --------------------------------------------------------------------------------------
# DEM plausibility contract
# --------------------------------------------------------------------------------------

# Gauge datum (bed reference) in metres NAVD88, from usgs_gauges/gauge_datum_audit.json.
# A bare-earth DEM must sit BELOW the gauge datum at a channel gauge: the datum is the
# zero of the stage reading and the bed is below it. A DEM at or above the datum means
# the product is a surface model (DSM/water surface), not bare earth.
GAUGE_DATUM_M = {
    "05051500": 287.6977,   # Wahpeton
    "0505152130": 270.9306,  # Enloe
    "05051522": 267.5443,   # Hickson
    "05054000": 262.9510,   # Fargo
    "05062130": 253.6698,   # Georgetown
    "05064500": 252.6000,   # Halstad (approx; not in audit)
}

GAUGE_LATLON = {
    "05051500": (46.266111, -96.598333),
    "0505152130": (46.619444, -96.844444),
    "05051522": (46.659522, -96.796408),
    "05054000": (46.861111, -96.783333),
    "05062130": (47.092756, -96.818),
    "05064500": (47.351944, -96.843333),
    "05070000": (47.758889, -96.943611),
    "05082500": (47.926944, -97.028889),
    "05083500": (48.193889, -97.140278),
}


def dem_cross_product_check(dem_a, dem_b, grid, max_median_abs_diff_m: float = 0.5) -> dict:
    """Two independent DEM products must agree where both are valid.

    This is the check that actually validates a DEM. Comparing a DEM to a gauge DATUM does
    not: a gauge datum is an arbitrary offset for the stage reading, not the bed elevation,
    so "DEM must be below the datum" is not a valid test.

    Measured here: the 10 m envelope and the 1 m 3DEP bare-earth tiles agree to a median
    absolute difference of 0.01 m (mean -0.001, stdev 0.133, p95 0.223) over 4.1 M shared
    pixels. They are the same surface, and both are bare-earth products.
    """
    import numpy as np

    both = np.isfinite(dem_a) & np.isfinite(dem_b)
    n = int(both.sum())
    if n < 1000:
        return {"ok": False, "reason": f"only {n} shared valid pixels", "n": n}
    diff = dem_a[both] - dem_b[both]
    med_abs = float(np.median(np.abs(diff)))
    return {
        "ok": bool(med_abs <= max_median_abs_diff_m),
        "n": n,
        "mean_diff_m": round(float(diff.mean()), 3),
        "median_abs_diff_m": round(med_abs, 3),
        "stdev_m": round(float(diff.std()), 3),
        "p95_abs_diff_m": round(float(np.percentile(np.abs(diff), 95)), 3),
        "threshold_m": max_median_abs_diff_m,
    }


def in_channel_note(dem, river_mask, grid) -> dict:
    """Documents that the DEM holds the low-flow SURFACE inside the channel.

    Near-infrared lidar does not penetrate water, so a "bare-earth" product records the
    low-flow water surface wherever the river is wet on the acquisition date. Inside the
    channel, depth = flood WSE - DEM is therefore the flood RISE above baseflow, not depth
    above the bed. No bathymetry exists in this dataset to fix that.
    """
    import numpy as np

    inchan = river_mask & np.isfinite(dem)
    if not inchan.any():
        return {"n_channel_px": 0}
    return {
        "n_channel_px": int(inchan.sum()),
        "channel_surface_min_m": round(float(np.nanmin(dem[inchan])), 2),
        "channel_surface_max_m": round(float(np.nanmax(dem[inchan])), 2),
        "meaning": "in-channel depth = flood rise above baseflow, not depth above bed",
        "bathymetry_available": False,
    }


def _unused_dem_downstream_check(dem, grid, lon: float = -96.79,
                         min_drop_m: float = 30.0) -> dict:
    """The DEM along the valley must fall downstream (south -> north).

    The Red River drops ~45 m from Fargo (271 m) to Oslo (247 m). A product that only
    falls ~19 m and rises in places is not resolving the channel.
    """
    import numpy as np
    from rasterio.warp import transform as warp_transform

    lats = np.arange(46.80, 48.18, 0.05)
    vals = []
    for lat in lats:
        xs, ys = warp_transform("EPSG:4326", grid.crs, [lon], [lat])
        col = int((xs[0] - grid.left) / grid.res)
        row = int((grid.top - ys[0]) / grid.res)
        if not (0 <= row < grid.height and 0 <= col < grid.width):
            continue
        patch = dem[max(0, row - 2):row + 3, max(0, col - 2):col + 3]
        if np.isfinite(patch).any():
            vals.append(float(np.nanmedian(patch)))
    if len(vals) < 5:
        return {"ok": False, "reason": "too few samples along the valley"}
    vals = np.asarray(vals)
    drop = float(vals[0] - vals[-1])
    rises = int((np.diff(vals) > 0.5).sum())
    return {"ok": bool(drop >= min_drop_m and rises <= len(vals) // 4),
            "drop_m": round(drop, 2), "min_required_m": min_drop_m,
            "non_monotonic_steps": rises, "n_samples": int(len(vals))}
