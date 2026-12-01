"""Export lessons as Jupyter notebooks (nbformat 4), so solved exercises can be opened in JupyterLab or VS Code."""
from __future__ import annotations

import io
import json
import re
import zipfile

from . import __version__, execute, lessons

README = """Python Lab notebooks
====================

Your solved Python Lab lessons, one notebook per chapter, exported from Python Lab {version}.
The example data files the lessons use are in this folder too, so the code runs as it did in the app.

Open them in JupyterLab, Jupyter Notebook or VS Code:
    python3 -m pip install jupyterlab numpy pandas matplotlib biopython
    jupyter lab
then open a .ipynb file from this folder.
"""


def _lines(text: str) -> list[str]:
    parts = text.split("\n")
    return [p + "\n" for p in parts[:-1]] + ([parts[-1]] if parts[-1] else [])


def _md(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": _lines(text)}


def _code(text: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": _lines(text.rstrip("\n"))}


def _doc(cells: list[dict]) -> dict:
    return {"cells": cells, "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "pygments_lexer": "ipython3"},
        "python_lab": {"version": __version__}}, "nbformat": 4, "nbformat_minor": 5}


def lesson_cells(l: dict, code: str, heading: str = "#") -> list[dict]:
    cells = [_md(f"{heading} {l['number']} {l['title']}\n\n{l['text']}")]
    if l.get("example"):
        cells += [_md("**Example**"), _code(l["example"])]
    cells += [_md(f"**Your task**\n\n{l['task']}"), _code(code or l.get("starter", ""))]
    return cells


def lesson_notebook(lesson_id: str, code: str | None) -> tuple[str, bytes]:
    l = lessons.lesson(lesson_id)
    nb = _doc([_md(f"*Exported from Python Lab {__version__}. The data files the code opens (e.g. `sequences.fasta`) "
                   f"are in the app's workspace folder; put this notebook next to them.*")] +
              lesson_cells(l, code if code is not None else l.get("starter", "")))
    name = re.sub(r"[^\w.-]+", "_", f"{l['number']}_{l['title']}").strip("_") + ".ipynb"
    return name, json.dumps(nb, indent=1, ensure_ascii=False).encode("utf-8")


def all_notebooks(progress: dict) -> tuple[str, bytes]:
    """A zip: one notebook per chapter with the learner's solved lessons, plus the data files they use."""
    done, code = progress.get("done", {}), progress.get("code", {})
    buf = io.BytesIO()
    root = "Python Lab notebooks/"
    n = 0
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for ch in lessons.course():
            solved = [l for l in ch["lessons"] if l["id"] in done]
            if not solved:
                continue
            cells = [_md(f"# Chapter {ch['number']}: {ch['title']}\n\n{ch.get('blurb', '')}\n\n"
                         f"*{len(solved)} solved lesson{'s' if len(solved) != 1 else ''}, exported from Python Lab {__version__}.*")]
            for l in solved:
                cells += lesson_cells(l, code.get(l["id"], l.get("solution", "")), heading="##")
            fname = re.sub(r"[^\w .-]+", "", f"{ch['number']:02d} {ch['title']}").strip() + ".ipynb"
            z.writestr(root + fname, json.dumps(_doc(cells), indent=1, ensure_ascii=False))
            n += 1
        if not n:
            raise ValueError("No solved lessons yet — check a lesson first, then export.")
        for src in sorted(execute.DATA.rglob("*")):
            if src.is_file() and not src.name.startswith("."):
                z.write(src, root + str(src.relative_to(execute.DATA)))
        z.writestr(root + "README.txt", README.format(version=__version__))
    return "Python Lab notebooks.zip", buf.getvalue()
