# Reproduce

Three levels. Level 0 needs nothing but a Python with `tomllib` (stdlib on 3.11+).
Level 1 needs `rasterio`. Level 2 needs the full dependency set and is not yet implemented.

---

## Level 0 — verify the data store (2 seconds, no dependencies)

```powershell
cd D:\projects\flood-depth-FH_D\0001\flood-depth-pipeline\data\pipeline--v.1
python scripts\check_inputs.py
```

Prints one line per declared input: `PASS` / `FAIL` / `WARN`, then a summary count.
Exit code 0 if no FAIL, 1 otherwise. This is the gate to run before anything else.

---

## Level 1 — verify the canonical grid (needs rasterio)

```powershell
python scripts\check_inputs.py --grid
```

Builds the canonical grid from the SAR segment bounds, then reports for each raster the
warped shape and whether it matches. Fails if the SAR segments are not on a consistent grid
(the property that makes change detection valid).

### Environment

The research venv at `flood-depth-research\.venv` **works** and is the fastest way to
run today:

```powershell
$v = 'D:\projects\flood-depth-FH_D\0001\flood-depth-research\.venv\Scripts\python.exe'
$env:PYTHONPATH = "$PWD\src"      # note: only this repo's src, nothing else
& $v -m flooddepth.cli plan --config configs\red_river_2023.toml
```

It has `numpy 2.4.6`, `scipy 1.17.1`, `rasterio 1.4.4`, `pandas 3.1.1`.

> **Do not put `data\_tools\pylibs` on `PYTHONPATH` when using that venv.** Those
> packages are built for CPython 3.14 and importing them under 3.11 makes numpy fail
> with a misleading "compiled module incompatible" error. That was a setup mistake,
> not a broken venv.

For a clean, reproducible environment, use `uv` (cache dir must be writable, since the
default cache is blocked in this sandbox):

```powershell
$env:UV_CACHE_DIR = "$env:TEMP\uv-cache"
uv venv --python 3.12 .venv
uv pip install -e ".[dev]"
```

---

## Level 2 — full run (once stages exist)

Full-corridor runs are not yet viable on 16 GB (see `docs/TEST_RUN.md`). Use a small AOI:

```powershell
python -m flooddepth.cli run --config configs\red_river_2023.toml `
  --scenes near_crest --bbox -96.83 46.83 -96.74 46.89
```

Writes `outputs\runs\{run_id}\`. Verify with:

```powershell
# Tier 2 gates are written by the run itself:
Get-Content outputs\runs\rr2023_v1\qa\near_crest_checks.json
Get-Content outputs\runs\rr2023_v1\validation\near_crest_gauges.json
```

---

## Reproducing a previous run exactly

```powershell
python scripts\verify_run.py outputs\runs\rr2023_v1
```

1. Re-hashes every input in `manifest.json`; any mismatch = fail.
2. Re-hashes every output; any mismatch = fail.
3. Re-runs `check_inputs.py` and compares the verdicts.
4. Recomputes `config_hash` from `configs\red_river_2023.toml`.

Because Tier 2.10 requires bit-identical output for identical inputs, a genuine mismatch means
either the environment changed (version drift) or a stage is not deterministic (e.g. an
unseeded RNG, or dict-ordering in a loop). Both are bugs to fix, not to explain away.

---

## Adding a new reach

1. Copy `configs\red_river_2023.toml` → `configs\{new_reach}.toml`.
2. Edit `[aoi]`, `[scenes]`, `[inputs]` paths.
3. `python scripts\check_inputs.py --config configs\{new_reach}.toml`
4. No code changes. If an adapter is needed for a new source type, add it under
   `src\flooddepth\sources\` implementing the `Adapter` protocol.

This is the reuse test: **if adding a reach requires editing a stage, the abstraction is wrong.**

---

## Provenance of every number in the docs

| Claim | Source |
|---|---|
| SAR grid identical across dates | `seg3` transform compared across 5 dates — identical to 1e-9 |
| `rise` fill north of 47.85 °N | `final_gauge_coverage.json`; pixel count of `-32768` |
| permanent-water tile wrong | rasterio bounds `-100,-90,30,40` vs AOI `46.6,48.25` |
| 6 in-reach gauges | `hydrograph_summary.json` + reach bbox |
| zero HWMs | `hwm\stn_hwm_reach_subset.json` == `[]` |
| GFM 2 of 6 dates | `FINAL_REPORT.md` §3.4 |
| 27 of 27 1 m tiles | `dem\tiles\` file count vs `coverage_plan_corrected_2km.json` |
| ft->m gauge conversion correct | reproduced `hydrograph_summary.json` peaks exactly (10/10 gauges, diff +0.000 m) |
| pipeline is deterministic | two runs, identical SHA-256 of `near_crest_depth.tif` |

