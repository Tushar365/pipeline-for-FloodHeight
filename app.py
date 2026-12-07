"""Minimal Streamlit demo: flood mask -> water-surface height and depth."""

from __future__ import annotations

import io
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import rasterio
import streamlit as st
from rasterio.transform import Affine
from rasterio.io import MemoryFile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from flooddepth.stages.s03_fwdet import compute_wse_edt, filter_disconnected  # noqa: E402

DEM_PATH = ROOT / "app_data" / "dem_fargo.tif"
DEMOS = {
    "2023-04-26 - near-crest extent (filtered)": ROOT / "app_data" / "demo_apr26.tif",
    "2023-05-08 - falling-limb extent (filtered)": ROOT / "app_data" / "demo_may08.tif",
    "2023-04-26 - GFM raw extent": ROOT / "app_data" / "demo_gfm.tif",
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
def cached_compute_wse_edt(mask: np.ndarray, dem: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Cache the existing FwDET implementation (compute_wse_edt) by input arrays."""
    fw = compute_wse_edt(mask, dem, smooth_sigma=2.0)
    return fw.wse, fw.depth


def read_mask(path: str) -> np.ndarray:
    with rasterio.open(path) as ds:
        return np.ma.filled(ds.read(1, masked=True), 0) > 0


def validate_upload(data: bytes, dem_transform: tuple[float, ...], dem_crs: str,
                    dem_shape: tuple[int, int]) -> tuple[np.ndarray | None, str | None]:
    """Read an upload only if it is exactly on the bundled Fargo grid."""
    dem_epsg = int(dem_crs.split(":")[1])
    try:
        with rasterio.open(io.BytesIO(data)) as ds:
            if ds.crs is None or ds.crs.to_epsg() != dem_epsg:
                return None, f"CRS is {ds.crs or 'missing'}; the demo grid is {dem_crs}."
            if (ds.height, ds.width) != dem_shape:
                return None, (f"shape is {ds.height} x {ds.width}; the demo grid is "
                              f"{dem_shape[0]} x {dem_shape[1]}.")
            if not np.allclose(tuple(ds.transform)[:6], dem_transform, rtol=0.0, atol=1e-6):
                return None, "the raster transform does not match the bundled DEM."
            return np.ma.filled(ds.read(1, masked=True), 0) > 0, None
    except Exception as exc:
        return None, f"could not read this file as a GeoTIFF ({exc})."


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


def plot_map(data: np.ndarray, title: str, cmap: str, barrier_label: str):
    fig, ax = plt.subplots(figsize=(5.6, 6.0), constrained_layout=True)
    image = ax.imshow(np.ma.masked_invalid(data), cmap=cmap, origin="upper")
    lo, hi = float(np.nanmin(data)), float(np.nanmax(data))
    image.set_clim(vmin=lo, vmax=hi if hi > lo else lo + 1e-6)
    ax.set_title(title)
    ax.set_axis_off()
    cbar = fig.colorbar(image, ax=ax, shrink=0.8, pad=0.02)
    cbar.set_label(barrier_label)
    return fig


st.title("Flood Height from Satellite Imagery")
st.sidebar.header("Flood mask")
choice = st.sidebar.selectbox("Bundled demo masks", list(DEMOS))
st.sidebar.caption("Demo window: 12.6 x 13.7 km on the Red River, EPSG:32614.")
st.sidebar.caption("Masks: Copernicus GFM. DEM: USGS 3DEP 10 m.")
upload = st.sidebar.file_uploader("Or upload a GeoTIFF mask", type=["tif", "tiff"])

dem, dem_transform, dem_crs, dem_width, dem_height = load_dem(str(DEM_PATH))
dem_shape = (dem_height, dem_width)

upload_error = None
source_label = choice
if upload is not None:
    mask, upload_error = validate_upload(
        upload.getvalue(), dem_transform, dem_crs, dem_shape
    )
    source_label = f"Uploaded mask: {upload.name}"
else:
    mask = read_mask(str(DEMOS[choice]))

if upload_error:
    st.error(
        "This demo supports the Fargo reach window only. " + upload_error
    )
elif mask is None:
    st.error("This demo supports the Fargo reach window only.")
else:
    with st.spinner("Computing water surface height and flood depth..."):
        mask, _ = filter_disconnected(mask, np.isfinite(dem), min_component_px=50)
        wse, depth = cached_compute_wse_edt(mask, dem)

    finite = np.isfinite(depth)
    px_area_km2 = abs(dem_transform[0] * dem_transform[4]) / 1e6
    flooded_km2 = float(finite.sum() * px_area_km2)
    max_depth = float(np.nanmax(depth)) if finite.any() else float("nan")
    mean_depth = float(np.nanmean(depth)) if finite.any() else float("nan")

    st.caption(f"Mask source: {source_label}")
    c1, c2, c3 = st.columns(3)
    c1.metric("Flooded area", f"{flooded_km2:,.2f} km2")
    c2.metric("Max depth", f"{max_depth:.2f} m" if finite.any() else "-")
    c3.metric("Mean depth", f"{mean_depth:.2f} m" if finite.any() else "-")

    if finite.any():
        left, right = st.columns(2)
        with left:
            fig = plot_map(wse, "Water surface height", "viridis",
                           "Metres above sea level")
            st.pyplot(fig)
            plt.close(fig)
            st.caption("Estimated height of the water surface above sea level.")
        with right:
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
    else:
        st.warning("No depth could be computed for this mask in the demo window.")

st.caption(DISCLAIMER)

