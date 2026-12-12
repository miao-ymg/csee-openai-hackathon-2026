"""Shared types for the calibrated judge, trimmed from encore/encore/schema.py.

Kept generic on purpose: nothing here names a specific SOP, desk, or UI, so it can
judge any small set of labelled options given a free-form state dict.
"""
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


class Question(BaseModel):
    id: str
    kind: Literal["choice", "noul"] = "choice"
    instructions: str
    options: list[Option] = Field(default_factory=list)  # empty for noul

    def option_ids(self) -> list[str]:
        return [YES, NO] if self.kind == "noul" else [o.id for o in self.options]


class Decision(BaseModel):
    """A judged question: the final distribution and how it was reached."""

    question_id: str
    probabilities: dict[str, float]
    top: str
    p_top: float
    margin: float  # p_top minus the runner-up
    raw: dict[str, float] = Field(default_factory=dict)  # judge output before pooling
    prior: dict[str, float] = Field(default_factory=dict)
    latency_ms: float = 0.0
