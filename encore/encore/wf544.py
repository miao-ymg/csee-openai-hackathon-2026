"""Workflow 544: quote a customer review in a product's Short Description.

Everything the judge is asked for this workflow is built here, so the live companion and the
evaluation ask exactly the same questions about exactly the same kind of state.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from encore.schema import Option, Question

ROOT = Path(__file__).resolve().parents[1]
APPROVED = "approved"

_SENTENCE = re.compile(r"[^.!?\n]+[.!?]+(?=\s|$)|[^.!?\n]+$")


@lru_cache
def workflow() -> dict[str, Any]:
    return json.loads((ROOT / "workflows/544.json").read_text())


def split_sentences(text: str) -> list[str]:
    """Sentences as exact substrings of `text` (outer whitespace trimmed, nothing rewritten)."""
    return [m.group(0).strip() for m in _SENTENCE.finditer(text) if len(m.group(0).strip()) >= 8]


def is_approved(review: dict[str, Any]) -> bool:
    return str(review.get("status", "")).strip().lower() == APPROVED


def quote_candidates(reviews: list[dict[str, Any]]) -> list[Option]:
    """Every sentence of every approved review on screen. Enumerated in code; the judge only ranks."""
    options: list[Option] = []
    for review in reviews:
        if not is_approved(review):
            continue
        for n, sentence in enumerate(split_sentences(review.get("text", "")), start=1):
            options.append(
                Option(
                    id=f"review_{review['id']}_s{n}",
                    label=sentence,
                    description=f'"{sentence}" (sentence from review {review["id"]}, which reads in full: "{review.get("text", "")}")',
                    payload={"review_id": str(review["id"]), "author": review.get("author", ""), "quote": sentence},
                )
            )
    return options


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
            "Is the person working on the request shown under `request`, that is, featuring a customer review "
            "quote in a product's short description? Answer no when there is no request or when their recent "
            "actions do not serve it."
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


def q_any_fit() -> Question:
    return Question(
        id="any_fit", kind="noul",
        instructions=(
            "Does at least one approved review under `reviews` contain a sentence that praises the product "
            "with no complaint, reservation or qualification in that sentence?"
        ),
    )


def q_quote(reviews: list[dict[str, Any]]) -> Question | None:
    options = quote_candidates(reviews)
    if not options:
        return None
    return Question(
        id="quote", kind="choice",
        instructions=(
            "Which sentence is the best customer quote to feature on the product page? It must be clearly "
            "positive about the product, make sense on its own, and come from a review that carries no "
            "complaint or reservation anywhere, so that quoting it does not misrepresent the customer."
        ),
        options=options,
    )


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
        quote = q_quote(state.get("reviews") or [])
        if quote:
            questions += [q_any_fit(), quote]
    return questions


def runs_total() -> int:
    return sum(r["count"] for r in workflow()["next_step"]["product_open"])


def past_runs_line(option_id: str | None = None) -> str:
    """Evidence line for the card: counts, never a percentage."""
    rows = workflow()["next_step"]["product_open"]
    total = sum(r["count"] for r in rows)
    took = next((r["count"] for r in rows if r["id"] == "open_reviews"), 0)
    return f"{took} of {total} past runs opened the reviews from the product page"
