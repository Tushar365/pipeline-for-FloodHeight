"""Flood Height from Satellite Imagery - minimal Streamlit demo.

Pipeline stages are NOT re-implemented here. This app calls the real code:
  s03 filter_disconnected / coastal_filter / build_cost_barrier / compute_wse_edt
The flood masks and DEM are pre-computed and bundled in app_data/.
"""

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
from flooddepth.stages.s03_fwdet import (  # noqa: E402
    build_cost_barrier,
    coastal_filter,
    compute_wse_edt,
    filter_disconnected,
)
from flooddepth.stages.s06_validate import sample_raster_at  # noqa: E402

DATA = ROOT / "app_data"
DEM_FILE = "fargo_dem_ground_elevation.tif"
BARRIER_FILE = "fargo_fwdet_boundary_barrier.tif"
GAUGE_FILE = "fargo_usgs_gauge_reference.json"

# Display name -> bundled flood-mask GeoTIFF.
DEMOS = {
    "2023-04-26 - near crest (filtered)": "fargo_flood_mask_2023-04-26_near_crest.tif",
    "2023-05-08 - falling limb (filtered)": "fargo_flood_mask_2023-05-08_falling_limb.tif",
    "2023-04-26 - GFM raw extent": "fargo_flood_mask_2023-04-26_gfm_raw.tif",
}

DISCLAIMER = (
    "Demo output. Water surface validated against six USGS gauges to 0.73 m where "
    "gauges exist; ungauged error is 5.07 m. See docs/RESULTS.md."
)

st.set_page_config(page_title="Flood Height from Satellite Imagery", layout="wide")


@st.cache_data(show_spinner=False)
def load_raster(path: str, as_bool: bool = False):
    """Load one bundled GeoTIFF plus the grid metadata it was written on."""
    with rasterio.open(path) as ds:
        data = ds.read(1)
        if as_bool:
            data = np.ma.filled(np.ma.masked_equal(data, ds.nodata), 0) != 0
        else:
            data = np.ma.filled(np.ma.masked_equal(data, ds.nodata), np.nan).astype("float32")
        return data, tuple(ds.transform)[:6], ds.crs.to_string(), ds.width, ds.height


@st.cache_data(show_spinner=False)
def load_gauge_reference(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False)
def run_fwdet(mask: np.ndarray, dem: np.ndarray, barrier: np.ndarray):
    """The real pipeline stage: filter components, then FwDET."""
    mask, _ = filter_disconnected(mask, np.isfinite(dem), min_component_px=50)
    mask, _ = coastal_filter(mask, np.isfinite(dem), min_component_px=50)
    fw = compute_wse_edt(mask, dem, barrier=barrier, smooth_sigma=2.0)
    return mask, fw.wse, fw.depth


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


def plot_map(data: np.ndarray, title: str, cmap: str, cbar_label: str,
             vmin: float | None = None, vmax: float | None = None):
    fig, ax = plt.subplots(figsize=(4.6, 5.4), constrained_layout=True)
    if vmin is not None or vmax is not None:
        image = ax.imshow(np.ma.masked_invalid(data), cmap=cmap, vmin=vmin, vmax=vmax)
    else:
        image = ax.imshow(np.ma.masked_invalid(data), cmap=cmap)
        lo, hi = float(np.nanmin(data)), float(np.nanmax(data))
        image.set_clim(vmin=lo, vmax=hi if hi > lo else lo + 1e-6)
    ax.set_title(title, fontsize=11)
    ax.set_axis_off()
    cbar = fig.colorbar(image, ax=ax, shrink=0.8, pad=0.02)
    cbar.set_label(cbar_label)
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
            predicted_text, difference_text, status = (
                f"{predicted:.2f}", f"{difference:+.2f}", "compared")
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
st.sidebar.header("1. Choose a flood mask")
choice = st.sidebar.selectbox("Bundled demo masks", list(DEMOS))
st.sidebar.caption("Demo window: 12.6 x 13.7 km on the Red River, Fargo reach, "
                   "EPSG:32614, 20 m pixels.")
st.sidebar.caption("Masks: Copernicus GFM. Elevation: USGS 3DEP 10 m.")
detect = st.sidebar.button("Detect flood height and depth", type="primary",
                           use_container_width=True)
st.sidebar.caption("Runs the pipeline's FwDET stage on the selected mask.")

dem, dem_transform, dem_crs, dem_width, dem_height = load_raster(str(DATA / DEM_FILE))
grid = CanonicalGrid(dem_crs, abs(dem_transform[0]), dem_transform[2],
                     dem_transform[5], dem_width, dem_height)  # matches the TIFs
barrier, _, _, _, _ = load_raster(str(DATA / BARRIER_FILE), as_bool=True)
reference = load_gauge_reference(str(DATA / GAUGE_FILE))
filename = DEMOS[choice]

if not detect:
    st.info("Pick one of the three bundled flood masks in the sidebar, then press "
            "**Detect flood height and depth**. Nothing is computed until you do.")
    with st.expander("Preview the bundled inputs", expanded=True):
        left, right = st.columns(2)
        with left:
            st.markdown(f"**Flood mask:** `app_data/{filename}`")
            fig = plot_map(load_raster(str(DATA / filename), as_bool=True)[0],
                           "Flood mask (input GeoTIFF)", "Blues", "0 = land, 1 = flood",
                           vmin=0.0, vmax=1.0)
            st.pyplot(fig)
            plt.close(fig)
            st.caption("Satellite-classified water for this date (1 = flood, 0 = land).")
        with right:
            st.markdown(f"**Ground elevation:** `app_data/{DEM_FILE}`")
            fig = plot_map(dem, "DEM - ground elevation", "terrain",
                           "Metres above sea level")
            st.pyplot(fig)
            plt.close(fig)
            st.caption("Bundled elevation the flood depth is measured against.")
else:
    mask = load_raster(str(DATA / filename), as_bool=True)[0]
    with st.spinner("Detecting water surface height and flood depth..."):
        mask, wse, depth = run_fwdet(mask, dem, barrier)

    finite = np.isfinite(depth)
    px_area_km2 = abs(dem_transform[0] * dem_transform[4]) / 1e6
    flooded_km2 = float(finite.sum() * px_area_km2)
    max_depth = float(np.nanmax(depth)) if finite.any() else float("nan")
    mean_depth = float(np.nanmean(depth)) if finite.any() else float("nan")

    st.subheader("Detection result")
    st.caption(f"Input file: app_data/{filename}  |  {dem_height} x {dem_width} px  |  "
               f"20 m pixels  |  {dem_crs}")
    c1, c2, c3 = st.columns(3)
    c1.metric("Flooded area", f"{flooded_km2:,.2f} km2")
    c2.metric("Max depth", f"{max_depth:.2f} m" if finite.any() else "-")
    c3.metric("Mean depth", f"{mean_depth:.2f} m" if finite.any() else "-")

    top_left, top_right = st.columns(2)
    with top_left:
        fig = plot_map(mask, "Flood mask (input GeoTIFF)", "Blues",
                       "0 = land, 1 = flood", vmin=0.0, vmax=1.0)
        st.pyplot(fig)
        plt.close(fig)
        st.caption("Input GeoTIFF: what the satellite classified as water (1 = flood).")
    with top_right:
        fig = plot_map(dem, "DEM - ground elevation", "terrain", "Metres above sea level")
        st.pyplot(fig)
        plt.close(fig)
        st.caption("Bundled elevation the depth is measured against (USGS 3DEP, 10 m).")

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
        "Download flood depth GeoTIFF",
        data=depth_geotiff(depth, dem_transform, dem_crs),
        file_name=f"flood_depth_{Path(filename).stem}.tif",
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
            "\"Difference\" is map minus gauge; the other gauges are outside the window "
            "and have no map prediction, so they are context only. Gauges read the river "
            "channel, where a satellite mask plus a bare-earth DEM is weakest."
        )
    else:
        st.caption("No USGS gauge inside this window had a valid map prediction.")

st.caption(DISCLAIMER)
