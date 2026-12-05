"""Re-run the explainer notebook without Jupyter.

nbconvert/ipykernel cannot run in this sandbox (Jupyter's kernel manager makes file-ACL
calls Windows denies here). This executes the notebook's code cells in-process from a
given working directory and regenerates docs/figures/nb_*.png.

    python scripts/build_explainer_notebook.py
    python scripts/build_explainer_notebook.py --cwd notebooks
"""
from __future__ import annotations

import argparse
import os
import sys
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FIGDIR = REPO / "docs" / "figures"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cwd", default=None,
                    help="directory to run from (default: repo root). Use 'notebooks' "
                         "to test the notebook's path-independence.")
    args = ap.parse_args()

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import nbformat

    run_dir = REPO / args.cwd if args.cwd else REPO
    os.chdir(run_dir)
# Do NOT strip src from sys.path. The venv provides flooddepth via
    # .venv/Lib/site-packages/flooddepth.pth, and an earlier version of this script
    # stripped exactly that, producing a misleading "No module named 'flooddepth'".

    nb = nbformat.read(str(REPO / "notebooks/flood_depth_explained.ipynb"), as_version=4)
    FIGDIR.mkdir(parents=True, exist_ok=True)
    ns: dict = {"__name__": "__main__"}
    fig_n = ok = fail = 0

    for i, cell in enumerate(nb.cells):
        if cell.cell_type != "code":
            continue
        old_show = plt.show
        state = [fig_n]

        def show(*a, **k):
            state[0] += 1
            for num in plt.get_fignums():
                plt.figure(num).savefig(FIGDIR / f"nb_{state[0]:02d}.png",
                                        dpi=130, bbox_inches="tight")
            plt.close("all")

        plt.show = show
        try:
            exec(compile(cell.source, f"cell{i}", "exec"), ns)
            ok += 1
        except SystemExit as e:
            fail += 1
            print(f"cell {i} SystemExit: {e}")
        except Exception:
            fail += 1
            print(f"cell {i} FAILED")
            traceback.print_exc(limit=3)
        finally:
            plt.show = old_show
            fig_n = state[0]

    print(f"cwd={run_dir}")
    print(f"{ok} cells ok, {fail} failed, {fig_n} figures -> {FIGDIR}")
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main())


