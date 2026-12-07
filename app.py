"""Minimal Streamlit demo: flood mask -> water-surface height and depth."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import rasterio
import streamlit as st
from rasterio.io import MemoryFile
from rasterio.transform import Affine
from rasterio.warp import transform as warp_points

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from flooddepth.grid import CanonicalGrid  # noqa: E402
from flooddepth.stages.s03_fwdet import compute_wse_edt, filter_disconnected  # noqa: E402
from flooddepth.stages.s06_validate import sample_raster_at  # noqa: E402

DEM_PATH = ROOT / "app_data" / "dem_fargo.tif"
GAUGE_PATH = ROOT / "app_data" / "gauge_check.json"

DEMOS = {
    "2023-04-26 - near-crest extent (filtered)": "demo_apr26.tif",
    "2023-05-08 - falling-limb extent (filtered)": "demo_may08.tif",
    "2023-04-26 - GFM raw extent": "demo_gfm.tif",
}

DISCLAIMER = (
    "Demo output. Water surface validated against six USGS gauges to 0.73 m where "
    "gauges exist; ungauged error is 5.07 m. See docs/RESULTS.md."
)

st.set_page_config(page_title="Flood Height from Satellite Imagery", layout="wide")


@st.cache_data(show_spinner=False)
def load_dem(path: str) -> tuple[np.ndarray, tuple[float, ...], str, int, int]:
    """Load the bundled DEM crop once per Streamlit process."""
    with rasterio.open(path) as ds:
        return (
            ds.read(1).astype("float32"),
            tuple(ds.transform)[:6],
            ds.crs.to_string(),
            ds.width,
            ds.height,
        )


@st.cache_data(show_spinner=False)
def load_gauge_reference(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False)
def cached_compute_wse_edt(mask: np.ndarray, dem: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Cache the existing FwDET implementation (compute_wse_edt) by input arrays."""
    fw = compute_wse_edt(mask, dem, smooth_sigma=2.0)
    return fw.wse, fw.depth


def read_mask(path: Path) -> np.ndarray:
    with rasterio.open(path) as ds:
        return np.ma.filled(ds.read(1, masked=True), 0) > 0


def depth_geotiff(depth: np.ndarray, transform: tuple[float, ...], crs: str) -> bytes:
    profile = {
        "driver": "GTiff", "height": depth.shape[0], "width": depth.shape[1],
        "count": 1, "dtype": "float32", "crs": crs, "transform": Affine(*transform),
        "nodata": np.nan, "compress": "LZW", "predictor": 3,
    }
    with MemoryFile() as mem:
        with mem.open(**profile) as dst:
            dst.write(depth, 1)
        return mem.read()


def plot_map(data: np.ndarray, title: str, cmap: str, cbar_label: str):
    fig, ax = plt.subplots(figsize=(4.6, 5.4), constrained_layout=True)
    image = ax.imshow(np.ma.masked_invalid(data), cmap=cmap)
    lo, hi = float(np.nanmin(data)), float(np.nanmax(data))
    image.set_clim(vmin=lo, vmax=hi if hi > lo else lo + 1e-6)
    ax.set_title(title, fontsize=11)
    ax.set_axis_off()
    cbar = fig.colorbar(image, ax=ax, shrink=0.8, pad=0.02)
    cbar.set_label(cbar_label)
    return fig


def plot_mask(mask: np.ndarray):
    fig, ax = plt.subplots(figsize=(4.6, 5.4), constrained_layout=True)
    image = ax.imshow(mask.astype("float32"), cmap="Blues", vmin=0.0, vmax=1.0)
    ax.set_title("Input flood mask (GeoTIFF)", fontsize=11)
    ax.set_axis_off()
    cbar = fig.colorbar(image, ax=ax, shrink=0.8, pad=0.02, ticks=[0.0, 1.0])
    cbar.ax.set_yticklabels(["land", "water"])
    return fig


def gauge_table(wse: np.ndarray, grid: CanonicalGrid, reference: dict,
                filename: str) -> tuple[list[dict], list[float]]:
    """Compare the map's WSE with USGS gauge readings at the same image date."""
    observed = reference["observed_wse_m"][filename]
    rows, differences = [], []
    for gauge in reference["gauges"]:
        xs, ys = warp_points("EPSG:4326", grid.crs, [gauge["lon"]], [gauge["lat"]])
        col = int((xs[0] - grid.left) / grid.res)
        row = int((grid.top - ys[0]) / grid.res)
        in_window = 0 <= row < grid.height and 0 <= col < grid.width
        predicted = (sample_raster_at(wse, grid, gauge["lat"], gauge["lon"])
                     if in_window else float("nan"))
        if np.isfinite(predicted):
            difference = float(predicted - observed[gauge["site"]])
            differences.append(difference)
            predicted_text, difference_text, status = f"{predicted:.2f}", f"{difference:+.2f}", "compared"
        else:
            predicted_text, difference_text = "-", "-"
            status = "outside demo window" if not in_window else "no water at gauge pixel"
        rows.append({
            "Gauge": gauge["name"], "USGS site": gauge["site"],
            "Observed at image date (m)": f"{observed[gauge['site']]:.2f}",
            "Map prediction (m)": predicted_text,
            "Difference (m)": difference_text,
            "Status": status,
        })
    return rows, differences


st.title("Flood Height from Satellite Imagery")
st.sidebar.header("Flood mask")
choice = st.sidebar.selectbox("Bundled demo masks", list(DEMOS))
st.sidebar.caption("Demo window: 12.6 x 13.7 km on the Red River, EPSG:32614.")
st.sidebar.caption("Masks: Copernicus GFM. DEM: USGS 3DEP 10 m.")

dem, dem_transform, dem_crs, dem_width, dem_height = load_dem(str(DEM_PATH))
grid = CanonicalGrid(dem_crs, abs(dem_transform[0]), dem_transform[2],
                     dem_transform[5], dem_width, dem_height)
reference = load_gauge_reference(str(GAUGE_PATH))
filename = DEMOS[choice]

mask = read_mask(ROOT / "app_data" / filename)
with st.spinner("Computing water surface height and flood depth..."):
    mask, _ = filter_disconnected(mask, np.isfinite(dem), min_component_px=50)
    wse, depth = cached_compute_wse_edt(mask, dem)

finite = np.isfinite(depth)
px_area_km2 = abs(dem_transform[0] * dem_transform[4]) / 1e6
flooded_km2 = float(finite.sum() * px_area_km2)
max_depth = float(np.nanmax(depth)) if finite.any() else float("nan")
mean_depth = float(np.nanmean(depth)) if finite.any() else float("nan")

st.caption(f"Input file: app_data/{filename}  |  {dem_height} x {dem_width} px  |  "
           f"20 m pixels  |  {dem_crs}")
c1, c2, c3 = st.columns(3)
c1.metric("Flooded area", f"{flooded_km2:,.2f} km2")
c2.metric("Max depth", f"{max_depth:.2f} m" if finite.any() else "-")
c3.metric("Mean depth", f"{mean_depth:.2f} m" if finite.any() else "-")

st.subheader("What went in and what came out")
top_left, top_right = st.columns(2)
with top_left:
    fig = plot_mask(mask)
    st.pyplot(fig)
    plt.close(fig)
    st.caption("Input GeoTIFF: what the satellite classified as water (1 = flood).")
with top_right:
    fig = plot_map(dem, "DEM - ground elevation", "terrain", "Metres above sea level")
    st.pyplot(fig)
    plt.close(fig)
    st.caption("Bundled DEM the depth is measured against (USGS 3DEP, 10 m source).")

bottom_left, bottom_right = st.columns(2)
with bottom_left:
    fig = plot_map(wse, "Water surface height", "viridis", "Metres above sea level")
    st.pyplot(fig)
    plt.close(fig)
    st.caption("Estimated height of the water surface above sea level.")
with bottom_right:
    fig = plot_map(depth, "Flood depth", "hot_r", "Metres")
    st.pyplot(fig)
    plt.close(fig)
    st.caption("Estimated water depth above the ground surface.")

st.download_button(
    "Download depth GeoTIFF",
    data=depth_geotiff(depth, dem_transform, dem_crs),
    file_name="flood_depth_fargo.tif",
    mime="image/tiff",
)

st.subheader("How close is this to reality?")
rows, differences = gauge_table(wse, grid, reference, filename)
if differences:
    absolute = np.abs(differences)
    r1, r2, r3 = st.columns(3)
    r1.metric("Gauges compared", f"{len(differences)} of {len(rows)}")
    r2.metric("Mean abs. difference", f"{absolute.mean():.2f} m")
    r3.metric("Worst difference", f"{absolute.max():.2f} m")
st.dataframe(rows, hide_index=True)
if differences:
    inside = len(differences)
    verb = "gauge falls" if inside == 1 else "gauges fall"
    st.caption(
        f"{inside} of {len(rows)} {verb} inside this 12.6 x 13.7 km window. "
        "\"Difference\" is map minus gauge; the other gauges are outside the window and "
        "have no map prediction, so they are context only. Gauges read the river "
        "channel, where a satellite mask plus a bare-earth DEM is weakest."
    )
else:
    st.caption("No USGS gauge inside this window had a valid map prediction.")

st.caption(DISCLAIMER)
