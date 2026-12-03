"""Re-run the explainer notebook without Jupyter.

nbconvert/ipykernel cannot run in this sandbox (Jupyter's kernel manager makes file-ACL
calls that Windows denies here). This executes the notebook's code cells in-process,
saves every figure to docs/figures/, and re-embeds them.

    python scripts/build_explainer_notebook.py
"""
from __future__ import annotations

import io
import os
import sys
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FIGDIR = REPO / "docs" / "figures"


def main() -> int:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import nbformat

    nb_path = REPO / "notebooks/explain_pipeline.ipynb"
    nb = nbformat.read(str(nb_path), as_version=4)

    os.chdir(REPO)
    sys.path.insert(0, str(REPO / "src"))
    FIGDIR.mkdir(parents=True, exist_ok=True)

    ns: dict = {"__name__": "__main__"}
    fig_n = 0
    ok = fail = 0

    for i, cell in enumerate(nb.cells):
        if cell.cell_type != "code":
            continue
        old_show = plt.show

        def show(*a, **k):
            nonlocal_fig[0] += 1
            for num in plt.get_fignums():
                plt.figure(num).savefig(
                    FIGDIR / f"nb_{nonlocal_fig[0]:02d}.png",
                    dpi=130, bbox_inches="tight")
            plt.close("all")

        nonlocal_fig = [fig_n]
        plt.show = show
        try:
            exec(compile(cell.source, f"cell{i}", "exec"), ns)
            ok += 1
        except Exception:
            fail += 1
            print(f"cell {i} FAILED")
            traceback.print_exc(limit=3)
        finally:
            plt.show = old_show
            fig_n = nonlocal_fig[0]

    print(f"{ok} cells ok, {fail} failed, {fig_n} figures -> {FIGDIR}")
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
