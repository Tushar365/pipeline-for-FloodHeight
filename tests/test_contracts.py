import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from flooddepth.registry import (  # noqa: E402
    DEFAULT_AOI, DEFAULT_DATA_ROOT, InputSpec, probe_nonraster, red_river_2023_inputs,
)


@pytest.fixture(scope="session")
def data_root() -> Path:
    if not DEFAULT_DATA_ROOT.exists():
        pytest.skip("data root not mounted")
    return DEFAULT_DATA_ROOT


def test_specs_are_unique():
    names = [s.name for s in red_river_2023_inputs()]
    assert len(names) == len(set(names)), "duplicate InputSpec names"


def test_every_required_family_resolves(data_root):
    missing = [s.name for s in red_river_2023_inputs()
               if s.resolve(data_root) == [] and s.severity == "required"]
    assert not missing, f"required inputs missing: {missing}"


def test_sar_has_seven_segments_per_pol(data_root):
    segs = {"seg2", "seg3", "seg4_p1", "seg4_p2", "seg5", "seg6_p1", "seg6_p2"}
    for scene in ["near_crest", "falling_limb"]:
        for pol in ("vv", "vh"):
            files = list((data_root / "sentinel1/rtc20m").glob(f"{scene}_{pol}_*.tif"))
            found = {f.stem.replace(f"{scene}_{pol}_", "") for f in files}
            assert found == segs, f"{scene}/{pol}: {segs ^ found}"


def test_gauge_json_is_not_empty(data_root):
    spec = InputSpec("gauge_lonlat", "_logs/gauge_lonlat.json", "json")
    files = spec.resolve(data_root)
    assert files
    res = probe_nonraster(files[0], spec)
    assert res.ok, res.errors
    assert res.info.get("json_len", 0) >= 6


def test_aoi_is_inside_reach_latitudes():
    west, south, east, north = DEFAULT_AOI
    assert 46.0 < south < north < 49.0
    assert -98.0 < west < east < -96.0
