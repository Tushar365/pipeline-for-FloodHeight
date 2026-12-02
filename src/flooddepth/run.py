"""Run orchestration: config -> adapters -> stages -> outputs + manifest."""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_raster(path: Path, array: np.ndarray, grid, nodata: float = -9999.0) -> None:
    """Write a float32 GeoTIFF. NaN is converted to an explicit nodata sentinel."""
    import rasterio

    out = np.where(np.isfinite(array), array, nodata).astype("float32")
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(
        path, "w", driver="GTiff", height=grid.height, width=grid.width,
        count=1, dtype="float32", crs=grid.crs, transform=grid.transform(),
        nodata=nodata, compress="LZW",
    ) as dst:
        dst.write(out, 1)


def write_bool_raster(path: Path, array: np.ndarray, grid) -> None:
    import rasterio

    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(
        path, "w", driver="GTiff", height=grid.height, width=grid.width,
        count=1, dtype="uint8", crs=grid.crs, transform=grid.transform(),
        nodata=255, compress="LZW",
    ) as dst:
        dst.write(array.astype("uint8"), 1)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def gib(byte_count: int) -> float:
    return round(byte_count / 1024 ** 3, 3)


def environment() -> dict:
    info = {"python": sys.version.split()[0], "platform": platform.platform()}
    for mod in ("numpy", "scipy", "rasterio"):
        try:
            info[mod] = __import__(mod).__version__
        except Exception:  # noqa: BLE001
            info[mod] = None
    return info


def build_manifest(*, run_id: str, config_path: Path, code_version: str,
                   inputs: list[dict], outputs: list[dict],
                   stage_stats: dict) -> dict:
    return {
        "run_id": run_id,
        "code_version": code_version,
        "started_utc": utc_now(),
        "config_path": str(config_path),
        "config_sha256": sha256_file(config_path),
        "environment": environment(),
        "inputs": inputs,
        "outputs": outputs,
        "stage_stats": stage_stats,
    }


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
