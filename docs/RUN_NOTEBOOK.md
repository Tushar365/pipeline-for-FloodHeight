# Running the explainer notebook

**If the notebook shows errors, you are almost certainly on the wrong Python kernel.** This
page fixes that.

## The problem

VS Code and Jupyter default to whatever Python they find first — on this machine a system
Python 3.11 with none of the dependencies. The notebook then fails at the first import with
`ModuleNotFoundError`.

The project's dependencies live in `.venv`, and that environment is registered as a kernel
named **`Flooddepth (.venv)`**.

## Fix — select the right kernel

### VS Code

1. Open `notebooks/explain_pipeline.ipynb`
2. Top-right corner: click the kernel name (or **Select Kernel**)
3. Choose **Flooddepth (.venv)**

If it is not listed: **Ctrl+Shift+P** → *Python: Select Interpreter* →
`.\.venv\Scripts\python.exe`, then reopen the notebook.

### JupyterLab / Notebook

*Kernel → Change Kernel → Flooddepth (.venv)*

### The notebook tells you

The setup cell checks for the imports and, if they are missing, prints:

> Missing module: ... You are almost certainly on the wrong kernel.
> Running python: <path>
> Select the kernel 'Flooddepth (.venv)' and re-run this cell.

Read that message — it names the interpreter it is actually using.

## If the kernel is not registered at all

The kernelspec lives in `.jupyter/data/kernels/flooddepth/`. Jupyter only finds it if it is
told where to look. Add these before launching:

```powershell
cd D:\projects\flood-depth-FH_D\0001\flood-depth-pipeline\data\pipeline--v.1
$env:JUPYTER_DATA_DIR = "$PWD\.jupyter\data"

code .            # or: jupyter lab
```

Then select **Flooddepth (.venv)**.

### Or register it permanently

```powershell
cd D:\projects\flood-depth-FH_D\0001\flood-depth-pipeline\data\pipeline--v.1
.\.venv\Scripts\python.exe -m ipykernel install --user `
    --name flooddepth --display-name "Flooddepth (.venv)"
```

This writes to your user profile and makes the kernel available in every Jupyter session.
(`--sys-prefix` may fail in this sandbox with `WinError 5`; `--user` is the fallback.)

## Verifying without Jupyter

The notebook can be executed headless, which is how it was tested:

```powershell
cd D:\projects\flood-depth-FH_D\0001\flood-depth-pipeline\data\pipeline--v.1
.\.venv\Scripts\python.exe scripts\build_explainer_notebook.py
```

Expected: `9 cells ok, 0 failed, 7 figures`. It also accepts `--cwd notebooks` to prove the
notebook works no matter which folder you launch it from.

## One-command repair

If anything about the environment is wrong, run this from the repo root:

```powershell
.\.venv\Scripts\python.exe scripts\repair_env.py
```

It makes `import flooddepth` work in the venv (via a `.pth` file), re-registers the
`flooddepth` kernel, and verifies the import. Expected output ends with:

```
verified: flooddepth -> ...\src\flooddepth\__init__.py
```

### Why a `.pth` and not `pip install -e .`

`uv pip install -e .` fails in this sandbox: setuptools cannot create its `egg-info`
directory inside the uv build cache (`WinError 5: Access is denied`). A `.pth` file
containing the path to `src/` achieves the same result with no build step and no
permission problem. It is also why the notebook used `sys.path.insert` originally — that
worked only if the setup cell ran, which is exactly what broke.

## If your editor keeps reverting the kernel

Jupyter and VS Code rewrite the notebook's `kernelspec` when they save. If the kernel
keeps reverting to `python3` after you select the right one:

1. Run `scripts\repair_env.py` to re-pin it in the kernelspec registry.
2. Select **Flooddepth (.venv)** once more.
3. Check with:

```powershell
Select-String -Path notebooks\explain_pipeline.ipynb -Pattern '"name": "flooddepth"'
```

The notebook needs **one** successful selection; after that the editor remembers it.

## What was fixed

| Bug | Symptom | Fix |
|---|---|---|
| `REPO = Path.cwd()` | worked from the repo root, broke from `notebooks/` | walks upward looking for `pyproject.toml` + `src/flooddepth` |
| kernelspec pointed at `python3` | `ModuleNotFoundError` on the first import | named `flooddepth` kernel pointing at `.venv` |
| no diagnostics | bare traceback, no clue why | setup cell names the interpreter and says which kernel to pick |

## Common errors and what they mean

| Error | Cause |
|---|---|
| `No module named 'flooddepth'` | wrong kernel **or** the package is not on the venv path. Run `scripts\repair_env.py`. |
| `No module named 'rasterio'` | wrong kernel, or `.venv` was deleted — recreate with `uv venv` |
| `Could not find the project root` | the notebook was copied outside the repo |
| `no SAR data under ...` | `data\` was moved; the notebook expects it beside the repo |
| `Kernel died` / `SetFileSecurity` | sandbox blocks Jupyter's kernel manager — use `build_explainer_notebook.py` |

## The figures are already in the notebook

You do not need to run anything to *read* it. All 7 figures are committed as
`docs/figures/nb_01.png` … `nb_07.png` and embedded as markdown links, so the notebook
renders on GitHub and in any viewer.
