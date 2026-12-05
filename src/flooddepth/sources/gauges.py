"""Gauge adapter: NWIS RDB 63160 -> water-surface elevation in metres NAVD88.

Parameter 63160 is "stream water level elevation above NAVD 1988, in feet".
Conversion is x0.3048. The header is asserted, not trusted: a silent unit change
would shift every WSE by a factor of 3.28.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from flooddepth.sources.base import AdapterError, sha256

UNIT_FACTOR_FT_TO_M = 0.3048


# NWIS RDB timestamps are LOCAL time, with a tz_cd column (CDT/CST/EDT/EST/...).
# Treating them as UTC shifted every lookup by 5-6 hours. Measured impact at Fargo on
# the 2023-04-26 crest: +0.06 m. Systematic, and larger on a rising limb.
_TZ_OFFSET_HOURS = {
    "CDT": -5, "CST": -6, "EDT": -4, "EST": -5,
    "MDT": -6, "MST": -7, "PDT": -7, "PST": -8,
    "UTC": 0, "GMT": 0,
}


def _local_to_utc(stamp: str, tzname: str) -> datetime:
    """Convert an NWIS local timestamp to a naive UTC datetime."""
    dt = datetime.strptime(stamp, "%Y-%m-%d %H:%M")
    offset = _TZ_OFFSET_HOURS.get((tzname or "").strip().upper())
    return dt - timedelta(hours=offset) if offset is not None else dt



def _split_row(line: str) -> list[str]:
    """NWIS RDB rows are tab-separated, but 'datetime' contains a space.

    Splitting on whitespace shifts every column after 'datetime', so tabs must win when
    present. Falls back to whitespace for space-aligned RDB exports.
    """
    if "\t" in line:
        return [c.strip() for c in line.rstrip("\r\n").split("\t")]
    return re.split(r"\s+", line.strip())


@dataclass
class GaugeSeries:
    site: str
    name: str
    times: np.ndarray       # datetime64[ns], UTC-naive (NWIS local tz discarded)
    wse_m: np.ndarray       # metres above NAVD88
    lat: float
    lon: float


class GaugeAdapter:
    """Reads all *_iv_63160_flood_window.rdb files and interpolates to scene times."""

    def __init__(self, data_root: Path, gauge_lonlat: Path):
        self.data_root = data_root
        self.files = sorted(data_root.glob("usgs_gauges/*_iv_63160_flood_window.rdb"))
        self.positions = json.loads(gauge_lonlat.read_text(encoding="utf-8"))
        if not self.files:
            raise AdapterError("no 63160 RDB files found")

    def load_all(self) -> dict[str, GaugeSeries]:
        out: dict[str, GaugeSeries] = {}
        for f in self.files:
            site = f.name.split("_")[0]
            series = self._parse(f, site)
            if series is not None:
                out[site] = series
        return out

    def _parse(self, path: Path, site: str) -> GaugeSeries | None:
        text = path.read_text(encoding="utf-8", errors="replace")
        if "NAVD 1988" not in text:
            raise AdapterError(f"{path.name}: header does not say NAVD 1988")
        if "feet" not in text.lower():
            raise AdapterError(f"{path.name}: header does not say feet")

        lines = text.splitlines()
        header_idx = next((i for i, ln in enumerate(lines)
                           if ln.startswith("agency_cd")), None)
        if header_idx is None:
            raise AdapterError(f"{path.name}: no agency_cd header row")
        cols = _split_row(lines[header_idx])
        value_col = next((i for i, c in enumerate(cols) if "63160" in c), None)
        if value_col is None:
            raise AdapterError(f"{path.name}: no 63160 column")
        dt_col = cols.index("datetime") if "datetime" in cols else 2
        tz_col = cols.index("tz_cd") if "tz_cd" in cols else None

        times, vals = [], []
        for ln in lines[header_idx + 2:]:
            if not ln.startswith("USGS"):
                continue
            parts = _split_row(ln)
            try:
                stamp = parts[dt_col]
                raw = parts[value_col]
                if raw in ("", "NaN"):
                    continue
                v = float(raw)
            except (IndexError, ValueError):
                continue
            if not np.isfinite(v):
                continue
            tzname = (parts[tz_col]
                      if tz_col is not None and tz_col < len(parts) else "")
            times.append(np.datetime64(_local_to_utc(stamp, tzname), "ns"))
            vals.append(v)

        if len(vals) < 10:
            return None
        pos = self.positions.get(site)
        if pos is None:
            return None
        name, lat, lon = pos
        return GaugeSeries(
            site=site, name=name,
            times=np.array(times, dtype="datetime64[ns]"),
            wse_m=np.array(vals, dtype="float64") * UNIT_FACTOR_FT_TO_M,
            lat=float(lat), lon=float(lon),
        )

    @staticmethod
    def at_time(series: GaugeSeries, utc_iso: str) -> float | None:
        """Linear interpolation to the scene time; None if outside the record."""
        t = np.datetime64(
            datetime.fromisoformat(utc_iso.replace("Z", "+00:00"))
            .astimezone(timezone.utc).replace(tzinfo=None), "ns")
        if t < series.times[0] or t > series.times[-1]:
            return None
        return float(np.interp(t.astype("int64"), series.times.astype("int64"),
                               series.wse_m))

    def describe(self) -> dict:
        return {
            "adapter": "gauges",
            "n_files": len(self.files),
            "unit_factor_ft_to_m": UNIT_FACTOR_FT_TO_M,
            "sha256": {f.name: sha256(f) for f in self.files},
        }
