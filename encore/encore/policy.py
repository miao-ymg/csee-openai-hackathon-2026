"""When to offer, when to ask, when to say nothing.

The inputs are the judge's probabilities for one moment. The thresholds are fitted on the
labelled decision points (`encore eval --fit`), not chosen by hand.
"""

from __future__ import annotations

from pydantic import BaseModel

from encore.schema import YES, Decision

FLOOR = 0.3  # a yes/no gate under this is a clear no


class Thresholds(BaseModel):
    gate: float = 0.7  # every yes/no gate (task, same product, any fit) must reach this
    p_top: float = 0.5  # the chosen option must reach this
    margin: float = 0.15  # and lead the runner-up by this much


class Verdict(BaseModel):
    outcome: str  # offer | ask | ask_product | quiet
    reason: str  # ok | close_call | unsure_gate | unsure_product | not_task | wrong_product | no_fit | no_options

    @property
    def simple(self) -> str:
        """offer / ask / quiet, as counted in the evaluation."""
        return "ask" if self.outcome.startswith("ask") else self.outcome


def gate(decisions: dict[str, Decision], name: str) -> float | None:
    d = decisions.get(name)
    return None if d is None else d.probabilities.get(YES, 0.0)


def verdict(decisions: dict[str, Decision], th: Thresholds, choice_id: str = "quote") -> Verdict:
    choice = decisions.get(choice_id)
    if choice is None:
        return Verdict(outcome="quiet", reason="no_options")
    task, same, fit = gate(decisions, "task"), gate(decisions, "same_product"), gate(decisions, "any_fit")
    if task is not None and task < FLOOR:
        return Verdict(outcome="quiet", reason="not_task")
    if same is not None and same < FLOOR:
        return Verdict(outcome="quiet", reason="wrong_product")
    if fit is not None and fit < FLOOR:
        return Verdict(outcome="quiet", reason="no_fit")
    if same is not None and same < th.gate:
        return Verdict(outcome="ask_product", reason="unsure_product")
    if any(g is not None and g < th.gate for g in (task, fit)):
        return Verdict(outcome="ask", reason="unsure_gate")
    if choice.p_top >= th.p_top and choice.margin >= th.margin:
        return Verdict(outcome="offer", reason="ok")
    return Verdict(outcome="ask", reason="close_call")
