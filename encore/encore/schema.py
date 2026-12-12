"""Shared data models. See docs/contracts.md."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

YES, NO = "yes", "no"


class Option(BaseModel):
    """One candidate answer. `id` is shown to the judge, so keep it meaningful."""

    id: str
    label: str = ""
    description: str = ""
    prior: float | None = None  # how often past runs took this option (a count)
    payload: dict[str, Any] = Field(default_factory=dict)


class Question(BaseModel):
    id: str
    kind: Literal["choice", "noul"]
    instructions: str
    options: list[Option] = Field(default_factory=list)  # empty for noul
    payload: dict[str, Any] = Field(default_factory=dict)  # what the question is about (for example one excerpt)

    def option_ids(self) -> list[str]:
        return [YES, NO] if self.kind == "noul" else [o.id for o in self.options]


class Decision(BaseModel):
    """A judged question: the final distribution and how it was reached."""

    question_id: str
    probabilities: dict[str, float]
    top: str
    p_top: float
    margin: float  # p_top minus the runner-up
    jev: dict[str, float] = Field(default_factory=dict)  # judge output before pooling
    prior: dict[str, float] = Field(default_factory=dict)
    latency_ms: float = 0.0


class DecisionPoint(BaseModel):
    """One labelled row of eval/decisions.jsonl."""

    id: str
    workflow: str
    checkpoint: str
    split: Literal["tune", "heldout"] = "tune"
    source: str = "synthetic"
    state: dict[str, Any]
    question: Question
    correct: list[str]
    should_act: bool
    optional: bool = False  # either answer is acceptable, so the row is not scored


class Review(BaseModel):
    id: str
    product_id: str
    author: str = ""
    status: str = "Approved"
    text: str


class Product(BaseModel):
    id: str
    sku: str = ""
    name: str
    short_description: str = ""


class Expected(BaseModel):
    include: list[str] = Field(default_factory=list)  # excerpts that should be quoted
    optional: list[str] = Field(default_factory=list)  # excerpts that may be quoted or left out
    field: str = "short_description"
    final_text_rule: str = "append"


class Case(BaseModel):
    """A 544 case pack (docs/contracts.md section 2)."""

    case_id: str
    workflow: str = "544"
    split: Literal["tune", "heldout"] = "tune"
    provenance: str = "synthetic"
    request: str | None = None
    product: Product
    reviews: list[Review] = Field(default_factory=list)
    other_products: list[Product] = Field(default_factory=list)
    expected: Expected = Field(default_factory=Expected)


class UiMessage(BaseModel):
    """Python -> page, window.encore.ui(msg)."""

    mode: Literal["offer", "ask", "confirm", "progress", "done", "dot", "hide"]
    title: str = ""
    meta: str = ""
    steps: list[dict[str, str]] = Field(default_factory=list)
    evidence: list[dict[str, str]] = Field(default_factory=list)
    preview: dict[str, str] | None = None
    options: list[dict[str, str]] = Field(default_factory=list)
    note: str = ""


class PageEvent(BaseModel):
    """Page -> Python, an action by the person (or the agent, flagged)."""

    kind: Literal["event"] = "event"
    type: str  # click | input | change | keydown | focus | load
    t_ms: float = 0.0
    actor: Literal["user", "agent"] = "user"
    target: str = ""  # accessible name
    role: str = ""
    selector: str = ""
    value: str | None = None
    x: float | None = None
    y: float | None = None
    url: str = ""
    title: str = ""
    typing: bool = False  # focus is in a text field with recent keystrokes
    facts: dict[str, Any] = Field(default_factory=dict)  # data-encore regions read from the page
