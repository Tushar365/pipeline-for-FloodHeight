"""Repair the environment so `import flooddepth` works in the venv.

Why this exists: the package was only importable by inserting src/ onto sys.path, which
means any kernel that did not run the notebook's setup cell got
`ModuleNotFoundError: No module named 'flooddepth'`.

`uv pip install -e .` fails in this sandbox because setuptools cannot create its
egg-info directory under the uv build cache (WinError 5). A .pth file does the same job
with no build step and no permissions issue.

    python scripts/repair_env.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
VENV = REPO / ".venv"
KERNEL_DIR = REPO / ".jupyter" / "data" / "kernels" / "flooddepth"


def main() -> int:
    py = VENV / "Scripts" / "python.exe"
    if not py.exists():
        print(f"no venv at {VENV}. Create it first:")
        print("  uv venv --python 3.12 .venv")
        print("  uv pip install numpy scipy rasterio matplotlib h5py pytest ipykernel")
        return 1

    # 1. make the package importable
    pth = VENV / "Lib" / "site-packages" / "flooddepth.pth"
    pth.write_text(str(REPO / "src") + "\n", encoding="utf-8")
    print(f"wrote {pth}")

    # 2. re-register the kernel
    KERNEL_DIR.mkdir(parents=True, exist_ok=True)
    spec = {
        "argv": [str(py), "-m", "ipykernel_launcher", "-f", "{connection_file}"],
        "display_name": "Flooddepth (.venv)",
        "language": "python",
        "metadata": {"debugger": True},
    }
    (KERNEL_DIR / "kernel.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")
    print(f"wrote {KERNEL_DIR / 'kernel.json'}")

    # 3. verify
    out = subprocess.run([str(py), "-c", "import flooddepth; print(flooddepth.__file__)"],
                         capture_output=True, text=True)
    if out.returncode != 0:
        print("verification FAILED:")
        print(out.stderr)
        return 1
    print(f"verified: flooddepth -> {out.stdout.strip()}")
    print("\nIn Jupyter, set:")
    print(f'  $env:JUPYTER_DATA_DIR = "{REPO / ".jupyter" / "data"}"')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
