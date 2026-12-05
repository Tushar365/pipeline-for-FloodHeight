# Reproduce

Everything below runs from the repo root with the in-repo virtual environment. The venv
already contains `flooddepth.pth` in `site-packages`, so the package is importable without
touching `PYTHONPATH`. Always clear it first:

```powershell
cd D:\projects\flood-depth-FH_D\0001\flood-depth-pipeline\data\pipeline--v.1
$env:PYTHONPATH=''
```

Do **not** use system Python and do **not** add `src` to `sys.path` manually.

---

## 1. Verify the input store (about 2 s)

```powershell
.\.venv\Scripts\python.exe scripts\check_inputs.py
```

One line per declared input: `PASS` / `WARN` / `FAIL`, then a summary count. Exit code 0 if
there is no `FAIL`.

## 2. Verify the canonical grid (about 10 s)

```powershell
.\.venv\Scripts\python.exe scripts\check_inputs.py --grid
```

Builds the canonical grid from the SAR segment bounds and checks every raster warps to it.
Current expected result: **16 pass, 2 warn, 0 fail, 0 skip** (the two warnings are the
`rise` SAR fill north of 47.85 N and the degenerate 2023-04-21 GFM tile — both documented in
`DATA_DEFECTS.md`).

## 3. Tests

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```

Expected: **39 passed** (39 tests collected with pytest 9.2.0; an older note in this repo
said 30, which was stale).

## 4. Full run (about 135 s)

```powershell
.\.venv\Scripts\python.exe -m flooddepth.cli run --config configs\red_river_2023.toml
```

Expected, on the full 20.9 Mpx corridor:

- 5 configured scenes; only `near_crest` (2023-04-26) and `falling_limb` (2023-05-08) have
  GFM coverage, so the other three print `no GFM coverage … SKIPPING scene`;
- `near_crest`: `s04 channel prior: n_folds=5 ME=-0.29 MAE=0.77 RMSE=1.20 m`,
  `s06: n=1 … MAE=5.12 m`;
- `falling_limb`: `s04 … MAE=0.74 m`, `s06: n=1 … MAE=1.61 m`.

Outputs land in `outputs\runs\rr2023_v1\` with a `manifest.json` recording every input's
SHA-256, the config hash and package versions. The run is deterministic: two runs give
identical depth rasters.

To iterate quickly on a small AOI:

```powershell
.\.venv\Scripts\python.exe -m flooddepth.cli run --config configs\red_river_2023.toml `
  --scenes near_crest --bbox -96.83 46.83 -96.74 46.89
```

~0.12 Mpx and about 20 s.

## 5. The two headline validations

```powershell
# water surface at gauges: leave-one-gauge-out
.\.venv\Scripts\python.exe -m flooddepth.cli run --config configs\red_river_2023.toml --scenes near_crest

# water surface with a whole shoreline band removed: 5.07 m MAE
.\.venv\Scripts\python.exe scripts\validate_spatial_holdout.py
```

The second prints per-band bias/MAE/worst and `OVERALL … MAE 5.07 m`. This is the measurement
that limits the claim; see `VALIDATION_RESULTS.md` and `RESULTS.md`.

## 6. What is not reproducible from this repo alone

| Item | Why |
|---|---|
| SWOT/Icesat-2 downloads | search-only in this task; protected granules need Earthdata login (`CREDENTIALS.md`) |
| Surveyed high-water marks | none exist on this reach; see `GROUND_TRUTH.md` |
| Extent from our own SAR | retrieval proven below chance here; extent comes from Copernicus GFM (`DATA_DEFECTS.md` D3) |

There is **no** `scripts/verify_run.py`; verify a run by comparing the `manifest.json`
input/output SHA-256 values against a second run, which is what the determinism claim rests on.

## Adding a new reach

1. Copy `configs\red_river_2023.toml` → `configs\{new_reach}.toml`.
2. Edit `[aoi]`, `[scenes]` and the input paths.
3. Run `check_inputs.py --grid` (it validates the declared input families against the
   data root; the config file is chosen by the run command, not by the checker).
4. No stage changes. If a new source type is needed, add an adapter under
   `src\flooddepth\sources\` implementing the `Adapter` protocol.

The reuse test: **if adding a reach requires editing a stage, the abstraction is wrong.**
