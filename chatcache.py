"""One answer per question: the same chart and the same question are read once.

The temperature is pinned at 0.0 (``realtime.chat_reply`` / ``chat_reply_stream``),
which already takes most of the wobble out of a repeated question. This is the
second lock, and the one a seeker can feel: the first answer to a question is
kept, and asking it again — in the same session or in a new one, typed or
spoken — is handed back as that same text instead of being asked of the model
again.

What makes two questions "the same":

* the chart the reading is written from (the birth input and the four pillars),
  and the partner's chart when a two-person reading carries one;
* the room it was asked in (the free preview's prompt is not the paid one) and
  the reader chosen (each master has a voice of their own);
* the question itself, flattened: whitespace collapsed, quotes and the closing
  ``? . ! 。？！…`` taken off, case folded. "Will he pass?" and "will he pass"
  are one question.

A short question that only points at what was just said ("what about that?")
leans on the turn before it, so that turn is part of its key as well: the same
words asked after a different question are a different question.

The table is an LRU of ``CHAT_CACHE_MAX`` answers (800 by default, a little over
a day of readings); the oldest pair leaves when it is full. Nothing is written to
the database: a restart starts the table empty and costs one model call per
question, never a wrong answer.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from collections import OrderedDict
from typing import Any, Optional

# How many answers are kept. 0 turns the cache off entirely.
CHAT_CACHE_MAX = max(0, int(os.getenv("CHAT_CACHE_MAX", "800") or 0))

# What ends a question rather than belonging to it, and what wraps it.
_END_MARKS = "?.!。？！…"
_QUOTES = "\"'“”‘’「」『』"

# A question this short, with one of these in it, is pointing at the turn
# before it rather than naming its own subject.
_POINTING_WORDS = {
    "that", "this", "it", "them", "those", "these", "him", "her", "his", "hers",
    "they", "same", "again", "there", "then",
    "그거", "그건", "그게", "그것", "이거", "이건", "이게", "저거", "거기", "그때",
}
_POINTING_MAX_WORDS = 5

# ``OrderedDict`` is the LRU: a read or a write moves the pair to the end, and the
# pair at the front is the one that leaves. The app answers from one event loop,
# so the moves are never interleaved.
_cache: "OrderedDict[str, dict[str, Any]]" = OrderedDict()
_hits = 0
_misses = 0


def normalize_question(text: Any) -> str:
    """A question as the key sees it: flat, unquoted, without its end mark."""
    flat = " ".join(str(text or "").split())
    flat = flat.strip(_QUOTES + " ")
    flat = flat.rstrip(_END_MARKS + _QUOTES + " ")
    return flat.casefold()


def _leans_on_the_turn_before(question: str) -> bool:
    words = question.split()
    if len(words) > _POINTING_MAX_WORDS:
        return False
    return any(word.strip(",.!?") in _POINTING_WORDS for word in words)


def _chart_identity(chart: Any) -> Any:
    """What a chart is, for the key: the birth input and the pillars it made.

    The whole ``input`` is kept — the hour, the calendar, the place, the concern
    and the name all reach the prompt — and the four pillars stand beside it so a
    change in the engine's own reading makes a new key rather than an old answer.
    """
    if not isinstance(chart, dict):
        return None
    return {
        "input": chart.get("input"),
        "pillars": chart.get("four_pillars"),
        "unknown_time": chart.get("unknown_time"),
        "jasi_mode": chart.get("jasi_mode"),
    }


def key(*, chart: Any, kind: str = "", reader_id: str = "", question: Any,
        partner_chart: Any = None, context: Any = "", extra: str = "") -> Optional[str]:
    """The cache key for this turn, or ``None`` when it must not be cached.

    ``context`` is the seeker's question just before this one; it is only used by
    a short question that points at it. ``extra`` is anything else the room's own
    instruction carried for this turn (a timed cue), so two turns that were asked
    differently are never one answer.
    """
    asked = normalize_question(question)
    if not asked:
        return None
    payload: dict[str, Any] = {
        "chart": _chart_identity(chart),
        "partner": _chart_identity(partner_chart),
        "kind": str(kind or ""),
        "reader": str(reader_id or ""),
        "question": asked,
    }
    if _leans_on_the_turn_before(asked):
        payload["context"] = normalize_question(context)
    if extra:
        payload["extra"] = " ".join(str(extra).split())
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def get(cache_key: Optional[str]) -> Optional[dict[str, Any]]:
    """The answer kept for this key, or ``None`` — counted either way."""
    global _hits, _misses
    if not cache_key or CHAT_CACHE_MAX <= 0:
        return None
    entry = _cache.get(cache_key)
    if entry is None:
        _misses += 1
        return None
    _cache.move_to_end(cache_key)
    _hits += 1
    return dict(entry)


def put(cache_key: Optional[str], text: Any, model: str = "") -> None:
    """Keep this answer for the same question next time."""
    if not cache_key or CHAT_CACHE_MAX <= 0:
        return
    kept = str(text or "")
    if not kept.strip():
        return
    _cache[cache_key] = {"text": kept, "model": str(model or ""), "at": time.time()}
    _cache.move_to_end(cache_key)
    while len(_cache) > CHAT_CACHE_MAX:
        _cache.popitem(last=False)


def clear() -> None:
    """Forget every kept answer (tests, and an operator's own reset)."""
    global _hits, _misses
    _cache.clear()
    _hits = 0
    _misses = 0


def stats() -> dict[str, Any]:
    """How the table is doing, for ``/health``."""
    return {"entries": len(_cache), "max": CHAT_CACHE_MAX,
            "hits": _hits, "misses": _misses}
