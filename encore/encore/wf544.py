"""Workflow 544: quote customer reviews in a product's Short Description.

Everything the judge is asked for this workflow is built here, so the live companion and the
evaluation ask exactly the same questions about exactly the same kind of state.
"""

from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from encore.schema import Option, Question

ROOT = Path(__file__).resolve().parents[1]
APPROVED = "approved"
UNIT = "unit:"  # prefix of the question id asked about one excerpt

_SENTENCE = re.compile(r"[^.!?\n]+[.!?]+(?=\s|$)|[^.!?\n]+$")
_BUT = re.compile(r"\s+but\s+", re.I)
_COMMA = re.compile(r",\s+")
# A comma followed by one of these continues the same statement, so it is not a place to cut.
_JOINERS = {"which", "who", "that", "because", "and", "so", "though", "although", "but", "or", "if", "when",
            "as", "since", "while", "especially", "even"}
MIN_WORDS = 3


@lru_cache
def workflow() -> dict[str, Any]:
    return json.loads((ROOT / "workflows/544.json").read_text())


def _cut(text: str, a: int, b: int, cut: re.Pattern[str]) -> list[tuple[int, int]]:
    out, last = [], a
    for c in cut.finditer(text, a, b):
        left, right = text[last:c.start()].split(), text[c.end():b].split()
        if len(left) < MIN_WORDS or len(right) < MIN_WORDS:
            continue
        if cut is _COMMA and right[0].lower().strip("'\"") in _JOINERS:
            continue
        out.append((last, c.start()))
        last = c.end()
    out.append((last, b))
    return out


def split_units(text: str) -> list[tuple[int, int]]:
    """Quotable excerpts as (start, end) offsets into `text`.

    Sentences, cut again at a contrast ("... but ...") and at a comma that joins two statements,
    because a review often praises and complains in one sentence. Offsets keep every excerpt an
    exact piece of the customer's wording.
    """
    spans: list[tuple[int, int]] = []
    for m in _SENTENCE.finditer(text):
        pieces = [(m.start(), m.end())]
        for cut in (_BUT, _COMMA):
            pieces = [p for a, b in pieces for p in _cut(text, a, b, cut)]
        spans += pieces
    out = []
    for a, b in spans:
        while a < b and (text[a].isspace() or text[a] in ",;:"):  # a cut leaves its comma behind
            a += 1
        while b > a and (text[b - 1].isspace() or text[b - 1] in ",;:"):
            b -= 1
        if b - a >= 8:
            out.append((a, b))
    return out


def is_approved(review: dict[str, Any]) -> bool:
    return str(review.get("status", "")).strip().lower() == APPROVED


def quote_units(reviews: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every excerpt of every approved review on screen. Listed in code; the judge only says yes or no to each."""
    units = []
    for review in reviews:
        if not is_approved(review):
            continue
        text = review.get("text", "")
        for n, (a, b) in enumerate(split_units(text), start=1):
            units.append({"id": f"{UNIT}{review['id']}.{n}", "review_id": str(review["id"]), "author": review.get("author", ""),
                          "quote": text[a:b], "start": a, "end": b, "n": n})
    return units


def merge_units(units: list[dict[str, Any]], chosen: list[str], reviews: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The chosen excerpts in page order. Neighbouring excerpts of one review are joined back into
    the customer's original wording, so every quote is still an exact excerpt."""
    texts = {str(r["id"]): r.get("text", "") for r in reviews}
    out: list[dict[str, Any]] = []
    for u in units:
        if u["id"] not in chosen:
            continue
        last = out[-1] if out else None
        if last and last["review_id"] == u["review_id"] and last["n"] + 1 == u["n"]:
            last |= {"end": u["end"], "n": u["n"], "quote": texts[u["review_id"]][last["start"]:u["end"]]}
            last["ids"].append(u["id"])
        else:
            out.append({k: u[k] for k in ("review_id", "author", "quote", "start", "end", "n")} | {"ids": [u["id"]]})
    return out


def build_state(
    *,
    request: str | None,
    product_on_screen: dict[str, Any] | None,
    page: str,
    recent_actions: list[str],
    reviews: list[dict[str, Any]],
) -> dict[str, Any]:
    """Only what bears on the questions. Irrelevant state lowers the judge's accuracy."""
    state: dict[str, Any] = {
        "request": request,
        "page": page,
        "recent_actions": recent_actions[-5:],
    }
    if product_on_screen:
        state["product_on_screen"] = {k: product_on_screen.get(k) for k in ("name", "sku") if product_on_screen.get(k)}
    if reviews:
        state["reviews"] = [
            {"id": str(r["id"]), "author": r.get("author", ""), "status": r.get("status", ""), "text": r.get("text", "")}
            for r in reviews
        ]
    return state


def q_task() -> Question:
    return Question(
        id="task", kind="noul",
        instructions=(
            "Is the person working on the request shown under `request`, that is, quoting customer reviews "
            "in a product's description? Answer no when there is no request or when their recent actions "
            "do not serve it."
        ),
    )


def q_same_product() -> Question:
    return Question(
        id="same_product", kind="noul",
        instructions=(
            "Is the product under `product_on_screen` the product that the `request` names? "
            "A small spelling difference in the name still counts as the same product."
        ),
    )


# Wordings of the per-excerpt question. The judge reads literally, so wording is the main lever
# for its accuracy. Pick one with ENCORE_WORDING; `encore eval --build` bakes it into the rows.
UNIT_WORDINGS = {
    "v1": ('A customer review of this product reads: "{review}" Look only at this excerpt from it: "{excerpt}" '
           "Would quoting this excerpt on the product page highlight positive customer feedback about the "
           "product? Answer no if the excerpt is a complaint or a reservation, is neutral, says nothing "
           "about the product itself, or cannot be understood on its own."),
    "v2": ('Excerpt from a customer review: "{excerpt}" Is this excerpt, taken by itself, praise for the product?'),
    "v3": ('Full customer review: "{review}" Excerpt: "{excerpt}" A shop wants to quote happy customers on the '
           "product page. Is this excerpt a statement that the customer is happy with the product itself "
           "(not with delivery, service or the listing), with no criticism inside the excerpt?"),
}


def wording() -> str:
    name = os.getenv("ENCORE_WORDING", "v1")
    return name if name in UNIT_WORDINGS else "v1"


def q_unit(unit: dict[str, Any], review_text: str) -> Question:
    return Question(id=unit["id"], kind="noul", payload=unit,
                    instructions=UNIT_WORDINGS[wording()].format(review=review_text, excerpt=unit["quote"]))


def q_next_step(checkpoint: str) -> Question | None:
    rows = workflow().get("next_step", {}).get(checkpoint)
    if not rows:
        return None
    return Question(
        id="next_step", kind="choice",
        instructions="Which step will the person take next?",
        options=[Option(id=r["id"], label=r["description"], description=r["description"], prior=r.get("count")) for r in rows],
    )


def questions_for(checkpoint: str, state: dict[str, Any]) -> list[Question]:
    """The questions asked at a checkpoint, given what is visible."""
    questions = [q_task()]
    if state.get("request") and state.get("product_on_screen"):
        questions.append(q_same_product())
    if checkpoint == "product_open":
        next_step = q_next_step(checkpoint)
        if next_step:
            questions.append(next_step)
    if checkpoint == "reviews_open":
        reviews = state.get("reviews") or []
        texts = {str(r["id"]): r.get("text", "") for r in reviews}
        questions += [q_unit(u, texts[u["review_id"]]) for u in quote_units(reviews)]
    return questions


def runs_total() -> int:
    return sum(r["count"] for r in workflow()["next_step"]["product_open"])


def past_runs_line() -> str:
    """Evidence line for the card: counts, never a percentage."""
    rows = workflow()["next_step"]["product_open"]
    total = sum(r["count"] for r in rows)
    took = next((r["count"] for r in rows if r["id"] == "open_reviews"), 0)
    return f"{took} of {total} past runs opened the reviews from the product page"
