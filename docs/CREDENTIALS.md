# Earthdata Login credentials

Needed only for downloading **ICESat-2 ATL13** and **SWOT** granules.

> **Important:** as of the current audit, **no ICESat-2 beam crosses this reach** (nearest
> approach to Fargo is 214 km — see `HOW_TO_GET_WATER_HEIGHT.md` Part 3). Credentials are
> set up and working, but there is currently nothing useful to download for this river.
> The tooling is retained for other reaches and for a SWOT reach-ID query.

You do **not** need credentials to run the pipeline itself, or to browse what exists
(`--list` uses the public CMR catalogue).

## 1. Get a free account

Register at <https://urs.earthdata.nasa.gov/users/new>. Free, no affiliation required.
Then authorise these applications in your EDL profile (*Applications → Approve*):

- **NSIDC_DATAPOOL_OPS** (or "NASA National Snow and Ice Data Center DAAC") — for ATL13
- **PODAAC** — for SWOT

Without these authorisations the login succeeds but downloads return HTTP 403.

## 2. Put the credentials in `.env`

`.env` lives at the repo root and is **gitignored**:

```
D:\projects\flood-depth-FH_D\0001\flood-depth-pipeline\data\pipeline--v.1\.env
```

A blank one already exists. Fill in either form:

**Preferred — bearer token** (no password stored):

```dotenv
EARTHDATA_TOKEN=eyJ0eXAiOiJKV1Qi...
```

Generate one at <https://urs.earthdata.nasa.gov/profile> → *Generate Token*.

**Alternative — username/password:**

```dotenv
EARTHDATA_USERNAME=your_username
EARTHDATA_PASSWORD=your_password
```

Do not quote the values. Do not add spaces around `=`.

## 3. Verify

```powershell
cd D:\projects\flood-depth-FH_D\0001\flood-depth-pipeline\data\pipeline--v.1
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\python.exe scripts\fetch_altimetry.py --check
```

Expected on success:

```
Earthdata Login OK (token obtained, 1234 chars)
```

Exit code 0 on success, 1 on failure — safe for scripting.

## 4. Download

```powershell
# see what exists over the reach, no credentials needed
.\.venv\Scripts\python.exe scripts\fetch_altimetry.py --list

# fetch the granules (defaults to 4 per collection)
.\.venv\Scripts\python.exe scripts\fetch_altimetry.py --atl13 --swot
```

Files land in `data\altimetry\atl13\` and `data\altimetry\swot\` by default; override with
`ATL13_DIR` / `SWOT_DIR` in `.env`.

## 5. Validate the water surface

```powershell
.\.venv\Scripts\python.exe -m pip install h5py      # or: uv pip install h5py
.\.venv\Scripts\python.exe scripts\validate_against_altimetry.py `
    --atl13 ..\altimetry\atl13\ATL13_20230414*.h5 ..\altimetry\atl13\ATL13_20230506*.h5
```

The two dates bracket the 2023-04-26 crest. The script reports ME / MAE / RMSE between the
altimetry heights and the gauge-anchored water surface — the first **non-circular** accuracy
check in this project.

## Security rules

| Rule | Why |
|---|---|
| `.env` is gitignored (`.env`, `.env.*` except `.env.example`) | never commit secrets |
| Use a token, not a password, where possible | revocable without changing the password |
| Real env vars override `.env` | CI/containers need no file on disk |
| `.env.example` is committed and blank | documents the keys without leaking values |

Verified: `git check-ignore .env` returns `.gitignore:11:.env`, and `.env` does not appear in
`git status`.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `No Earthdata credentials found` | `.env` missing or empty | fill in `.env` |
| `HTTP 401` from the token endpoint | wrong username/password, or stale | re-check the password at EDL |
| `HTTP 403` on a granule | account not authorised for the DAAC | approve NSIDC / PO.DAAC in EDL profile |
| Login OK but download 403 | same as above | same |
| `h5py is required` | reading needs h5py, downloading does not | `uv pip install h5py` |

## Note on the stale `.netrc`

This machine has `C:\Users\tusha\.netrc` with an `urs.earthdata.nasa.gov` entry
(`<your-username>`). **EDL rejects it — HTTP 401.** It is stale. `flooddepth.credentials` reads
`.env` only, deliberately: a `.netrc` is global and silent, which makes expiry hard to
diagnose.

