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


def test_gauge_json_has_at_least_six_sites(data_root):
    """gauge_lonlat.json is a dict {site: [name, lat, lon]}, not a list."""
    import json

    path = data_root / "_logs/gauge_lonlat.json"
    if not path.exists():
        pytest.skip("gauge_lonlat.json not present")
    spec = InputSpec("gauge_lonlat", "_logs/gauge_lonlat.json", "json")
    res = probe_nonraster(path, spec)
    assert res.ok, res.errors
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(payload, dict)
    assert len(payload) >= 6, f"only {len(payload)} gauge sites"
    for site, entry in payload.items():
        assert len(entry) == 3, f"{site}: expected [name, lat, lon]"
        _name, lat, lon = entry
        assert 45.0 < lat < 50.0 and -98.0 < lon < -95.0, f"{site} out of reach"


def test_scene_water_levels_covers_all_scenes(data_root):
    import json

    path = data_root / "sentinel1/scene_water_levels.json"
    if not path.exists():
        pytest.skip("scene_water_levels.json not present")
    payload = json.loads(path.read_text(encoding="utf-8"))
    scenes = payload.get("scenes", [])
    assert len(scenes) >= 5
    for s in scenes:
        assert "utc" in s and "levels_m_navd88" in s
        assert len(s["levels_m_navd88"]) >= 4


def test_aoi_is_inside_reach_latitudes():
    west, south, east, north = DEFAULT_AOI
    assert 46.0 < south < north < 49.0
    assert -98.0 < west < east < -96.0
