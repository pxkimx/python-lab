"""Check the review-quiz question bank (pythonlab/content/quiz.json).

    venv/bin/python tests/validate_quiz.py

Each question is a dict:
    id        unique, e.g. "q_index_last"
    tags      list: error types the question trains (NameError, TypeError, IndexError, KeyError, ...,
              "CheckFailed" for logic slips) and/or chapter ids (file stems: "02_sequences", "11_biopython", ...)
    kind      "predict" (what does this code do?), "fix" (which change makes it work?) or "concept"
    prompt    short Markdown question
    code      Python snippet shown with the question ("" for none)
    choices   2-5 short strings (Markdown allowed)
    answer    index of the correct choice
    explain   Markdown: why, in two or three sentences
    verify    optional; proves a "predict" answer by running `code` in the workspace:
              {"output": "exact printed text, stripped"} or {"error": "ExceptionTypeName"}
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["PL_HOME"] = tempfile.mkdtemp(prefix="pylab-quiz-")

from pythonlab import execute, lessons  # noqa: E402

KINDS = {"predict", "fix", "concept"}
ERRORS = {"NameError", "SyntaxError", "IndentationError", "TypeError", "ValueError", "IndexError", "KeyError",
          "ZeroDivisionError", "FileNotFoundError", "AttributeError", "ModuleNotFoundError", "RecursionError",
          "EOFError", "UnboundLocalError", "Timeout", "CheckFailed"}


def main() -> int:
    bank = json.loads((lessons.CONTENT / "quiz.json").read_text(encoding="utf-8"))
    chapters = {p.stem for p in lessons.CONTENT.glob("[0-9][0-9]_*.txt")}
    problems, seen = [], set()
    for q in bank:
        qid = q.get("id", "?")
        def bad(msg):
            problems.append(f"{qid}: {msg}")
        for k in ("id", "tags", "kind", "prompt", "code", "choices", "answer", "explain"):
            if k not in q:
                bad(f"missing {k}")
        if qid in seen:
            bad("duplicate id")
        seen.add(qid)
        if q.get("kind") not in KINDS:
            bad(f"kind must be one of {sorted(KINDS)}")
        tags = q.get("tags") or []
        if not tags or any(t not in ERRORS and t not in chapters for t in tags):
            bad(f"unknown tag in {tags}")
        ch = q.get("choices") or []
        if not 2 <= len(ch) <= 5 or len(set(ch)) != len(ch):
            bad("needs 2-5 distinct choices")
        if not isinstance(q.get("answer"), int) or not 0 <= q.get("answer", -1) < len(ch):
            bad("answer must index a choice")
        v = q.get("verify")
        if v:
            shutil.rmtree(execute.WORKSPACE, ignore_errors=True)
            r = execute.run_code(q.get("code", ""))
            if "error" in v:
                got = r["error"]["type"] if r.get("error") else None
                if got != v["error"]:
                    bad(f"verify expected {v['error']}, code gave {got or 'no error'} (output {r.get('output', '')!r})")
            elif "output" in v:
                if not r["ok"]:
                    bad(f"verify expected output, code raised {r['error']['type']}: {r['error']['message']}")
                elif r["output"].strip() != v["output"].strip():
                    bad(f"verify expected {v['output']!r}, code printed {r['output'].strip()!r}")
            else:
                bad("verify needs 'output' or 'error'")
    for p in problems:
        print("BAD", p)
    tags = {}
    for q in bank:
        for t in q.get("tags", []):
            tags[t] = tags.get(t, 0) + 1
    print(f"{len(bank)} questions, {sum(1 for q in bank if q.get('verify'))} verified by running; tags: "
          + ", ".join(f"{k} {v}" for k, v in sorted(tags.items())))
    print(f"{len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
