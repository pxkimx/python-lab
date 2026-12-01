"""Spaced review built from the learner's own mistakes.

Every error a run raises (NameError, TypeError, a timeout, …) and every failed check is recorded in the progress
file with its lesson and chapter. The question bank (content/quiz.json) tags each question with error types and
chapter ids, so questions that match recent mistakes come first. Answers move a question through five Leitner
boxes: right → a longer wait before it comes back, wrong → back to box 1, due again tomorrow.
"""
from __future__ import annotations

import datetime as dt
import json
from functools import lru_cache

from . import lessons

INTERVALS = {1: 1, 2: 2, 3: 5, 4: 12, 5: 30}   # days until a question in that box is due again
RECENT_DAYS = 60
TRACKED = {"NameError", "SyntaxError", "IndentationError", "TypeError", "ValueError", "IndexError", "KeyError",
           "ZeroDivisionError", "FileNotFoundError", "AttributeError", "ModuleNotFoundError", "RecursionError",
           "EOFError", "UnboundLocalError", "Timeout", "CheckFailed"}


def today() -> dt.date:
    return dt.date.today()


@lru_cache(maxsize=1)
def bank() -> list[dict]:
    p = lessons.CONTENT / "quiz.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def chapter_of(lesson_id: str | None) -> str | None:
    if not lesson_id:
        return None
    try:
        return lessons.lesson(lesson_id)["chapter"]
    except ValueError:
        return None


def record(p: dict, kind: str, lesson_id: str | None) -> None:
    """Add one mistake to progress dict p (caller saves). Retries of the same slip within 2 minutes count once."""
    if kind not in TRACKED:
        return
    now = dt.datetime.now()
    ms = p.setdefault("mistakes", [])
    for m in reversed(ms[-5:]):
        if m.get("t") == kind and m.get("l") == lesson_id:
            try:
                if (now - dt.datetime.fromisoformat(m["at"])).total_seconds() < 120:
                    return
            except (KeyError, ValueError):
                pass
    ms.append({"t": kind, "l": lesson_id, "ch": chapter_of(lesson_id), "at": now.isoformat(timespec="seconds")})
    del ms[:-600]


def weights(p: dict) -> dict[str, int]:
    """How often each tag (error type or chapter id) showed up in recent mistakes."""
    cutoff = dt.datetime.now() - dt.timedelta(days=RECENT_DAYS)
    w: dict[str, int] = {}
    for m in p.get("mistakes", []):
        try:
            if dt.datetime.fromisoformat(m["at"]) < cutoff:
                continue
        except (KeyError, ValueError):
            continue
        for tag in (m.get("t"), m.get("ch")):
            if tag:
                w[tag] = w.get(tag, 0) + 1
    return w


def _studied_chapters(p: dict) -> set[str]:
    return {c for c in (chapter_of(l) for l in p.get("done", {})) if c}


def due(p: dict, limit: int = 12) -> dict:
    """The questions to ask now, most relevant first, plus counts for the page."""
    w = weights(p)
    studied = _studied_chapters(p)
    state = p.get("review", {})
    t = today()
    scored = []
    for q in bank():
        s = state.get(q["id"])
        match = sum(w.get(tag, 0) for tag in q["tags"])
        if s:
            if dt.date.fromisoformat(s["due"]) > t:
                continue
            reason = "review"
            score = 1000 + match + (6 - s["box"]) * 10   # overdue reviews first, weaker boxes before stronger
        elif match:
            reason = "mistake"
            score = 500 + match
        elif any(tag in studied for tag in q["tags"]):
            reason = "practice"
            score = 0
        else:
            continue
        scored.append((score, q["id"], reason, q))
    scored.sort(key=lambda x: (-x[0], x[1]))
    picked = [dict(q, reason=reason, box=state.get(q["id"], {}).get("box", 0)) for _, _, reason, q in scored[:limit]]
    top = sorted(((k, v) for k, v in w.items() if k in TRACKED), key=lambda kv: -kv[1])[:6]
    chapters = {c["id"]: c["title"] for c in lessons.course()}
    top_ch = sorted(((chapters.get(k, k), v) for k, v in w.items() if k in chapters), key=lambda kv: -kv[1])[:4]
    boxes = {b: 0 for b in range(1, 6)}
    for s in state.values():
        boxes[s["box"]] = boxes.get(s["box"], 0) + 1
    next_due = min((s["due"] for s in state.values() if dt.date.fromisoformat(s["due"]) > t), default=None)
    return {"questions": picked, "due": len(scored), "mistakes": len(p.get("mistakes", [])),
            "top_errors": top, "top_chapters": top_ch, "boxes": boxes, "next_due": next_due,
            "bank": len(bank()), "studied": len(studied)}


def answer(p: dict, qid: str, correct: bool) -> dict:
    if qid not in {q["id"] for q in bank()}:
        raise ValueError("Unknown question.")
    st = p.setdefault("review", {})
    s = st.get(qid, {"box": 0})
    box = min(5, s["box"] + 1) if correct else 1
    st[qid] = {"box": box, "due": (today() + dt.timedelta(days=INTERVALS[box])).isoformat(),
               "seen": s.get("seen", 0) + 1, "right": s.get("right", 0) + (1 if correct else 0)}
    return st[qid]
