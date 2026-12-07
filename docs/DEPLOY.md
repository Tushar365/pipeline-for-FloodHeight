# Deploy the Streamlit demo

The demo runs on Streamlit Community Cloud's free tier and **requires a public
repository** (private repos are not available on the free plan). The first build
takes a few minutes while Python and GDAL/rasterio dependencies install.

## One-time prerequisites

1. Push this repository to GitHub:
   `https://github.com/Tushar365/pipeline-for-FloodHeight` (branch `master`).
2. Confirm `app.py`, `requirements.txt`, `packages.txt`, `.streamlit/config.toml`,
   and `app_data/` are committed.
3. Make sure the repository is **public**.

## Deploy

1. Go to <https://share.streamlit.io> and sign in with GitHub.
2. Click **New app**.
3. Repository: **Tushar365/pipeline-for-FloodHeight**
4. Branch: **master**
5. Main file path: **app.py**
6. Click **Deploy**.

Wait a few minutes for the first build. Subsequent code pushes redeploy
automatically.

## Notes

- `packages.txt` installs `libgdal-dev` and `gdal-bin` so rasterio has the GDAL
  system libraries it needs.
- No secrets or environment variables are required.
- All demo rasters are bundled in `app_data/`, so no external downloads occur at
  runtime.
- The demo has no uploads. Everything is bundled in `app_data/` on one
  EPSG:32614 grid (685 x 630, 20 m pixels; approximately 47.865–47.991 N,
  97.128–96.955 W):

  | File | What it is |
  |---|---|
  | `fargo_dem_ground_elevation.tif` | USGS 3DEP ground elevation (float32, metres) |
  | `fargo_flood_mask_2023-04-26_near_crest.tif` | flood extent at the 2023-04-26 peak |
  | `fargo_flood_mask_2023-05-08_falling_limb.tif` | flood extent on the 2023-05-08 recession |
  | `fargo_flood_mask_2023-04-26_gfm_raw.tif` | unfiltered GFM extent for the same peak |
  | `fargo_fwdet_boundary_barrier.tif` | shoreline cells FwDET must not sample |
  | `fargo_usgs_gauge_reference.json` | observed gauge readings at each image date |

- The app computes only when you press **Detect flood height and depth**. It runs
  the real pipeline stage (`filter_disconnected` → `coastal_filter` →
  `compute_wse_edt`); it does not reimplement FwDET.
- The gauge comparison reads `fargo_usgs_gauge_reference.json`. Refresh those
  numbers from `outputs/runs/rr2023_v1/validation/*.json` if the run changes.
