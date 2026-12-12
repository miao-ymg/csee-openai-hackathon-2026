"""When to offer, when to ask, when to say nothing.

The inputs are the judge's probabilities for one moment: two yes/no gates (is this the task, is
this the product) and one probability per review excerpt (is it worth quoting). The thresholds
are fitted on the labelled decision points (`encore eval --fit`), not chosen by hand.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from encore.schema import YES, Decision

FLOOR = 0.3  # a yes/no gate under this is a clear no
MAX_QUESTIONS = 2  # more close calls than this is not enough evidence to step in
UNIT = "unit:"


class Thresholds(BaseModel):
    gate: float = 0.7  # task and same-product must reach this
    include: float = 0.7  # an excerpt at or above this is quoted
    exclude: float = 0.3  # at or below this it is left out; anything in between is a close call


class Verdict(BaseModel):
    outcome: str  # offer | ask | ask_product | quiet
    reason: str  # ok | close_call | unsure_product | unsure_task | too_unsure | not_task | wrong_product | no_fit | no_options
    include: list[str] = Field(default_factory=list)  # excerpts to quote
    unsure: list[str] = Field(default_factory=list)  # excerpts too close to call, most uncertain first

    @property
    def simple(self) -> str:
        """offer / ask / quiet, as counted in the evaluation."""
        return "ask" if self.outcome.startswith("ask") else self.outcome


def gate(decisions: dict[str, Decision], name: str) -> float | None:
    d = decisions.get(name)
    return None if d is None else d.probabilities.get(YES, 0.0)


def verdict(decisions: dict[str, Decision], th: Thresholds, resolved: dict[str, bool] | None = None) -> Verdict:
    """`resolved` holds the person's own answers to earlier close calls; they override the judge."""
    units = {k: d.probabilities.get(YES, 0.0) for k, d in decisions.items() if k.startswith(UNIT)}
    if not units:
        return Verdict(outcome="quiet", reason="no_options")
    for k, answer in (resolved or {}).items():
        if k in units:
            units[k] = 1.0 if answer else 0.0
    task, same = gate(decisions, "task"), gate(decisions, "same_product")
    if task is not None and task < FLOOR:
        return Verdict(outcome="quiet", reason="not_task")
    if same is not None and same < FLOOR:
        return Verdict(outcome="quiet", reason="wrong_product")
    include = [k for k, p in units.items() if p >= th.include]
    unsure = sorted((k for k, p in units.items() if th.exclude < p < th.include), key=lambda k: abs(units[k] - 0.5))
    found = {"include": include, "unsure": unsure}
    if not include and not unsure:
        return Verdict(outcome="quiet", reason="no_fit")
    if task is not None and task < th.gate:
        return Verdict(outcome="quiet", reason="unsure_task", **found)  # wait for more evidence
    if same is not None and same < th.gate:
        return Verdict(outcome="ask_product", reason="unsure_product", **found)
    if len(unsure) > MAX_QUESTIONS:
        return Verdict(outcome="quiet", reason="too_unsure", **found)  # a string of questions is not an autocomplete
    if unsure:
        return Verdict(outcome="ask", reason="close_call", **found)
    return Verdict(outcome="offer", reason="ok", **found)
