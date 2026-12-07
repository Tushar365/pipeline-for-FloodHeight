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
- The demo has no uploads: all three masks and the DEM are bundled in
  `app_data/` on one EPSG:32614 grid (685 x 630, 20 m pixels; approximately
  47.865–47.991 N, 97.128–96.955 W).
- The gauge comparison reads `app_data/gauge_check.json`, which holds the
  observed USGS readings at each image date. Refresh those numbers from
  `outputs/runs/rr2023_v1/validation/*.json` if the run changes.
