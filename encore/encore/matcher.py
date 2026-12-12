"""Which documented process is the person in the middle of, and is the evidence enough to hand over?

Two judged moments, both as probabilities:
  1. match    one choice over the corpus (with the run counts as prior) plus a yes/no
              "are they working on a process at all", because a forced choice cannot say "none".
  2. columns  for the matched process, one choice per value it needs: which column of the
              attachment holds it. Past runs give the prior (headers seen before).
The remaining plan and every number in it are computed in code, never by the model.
"""

from __future__ import annotations

import os
import re
from typing import Any

from pydantic import BaseModel, Field

from encore import sop as sops
from encore.deskrun import work_values
from encore.policy import MAX_QUESTIONS, Thresholds
from encore.schema import Decision, Option, Question

PROCESS, WORKING, COL = "process", "working", "col:"
WINDOW_MS = 60_000  # only the last minute of the person's actions is shown to the judge
MARGIN = 0.15  # the matched process must lead the runner-up by this much
MIN_ACTIONS = 5  # a handover must save at least this many clicks and fields to be worth a card


def build_state(context: dict[str, Any], recent: list[str]) -> dict[str, Any]:
    """What the judge sees: the work item on screen and the last minute of actions. Nothing else."""
    mail = context.get("mail") or {}
    email, attachment = mail.get("email"), mail.get("attachment")
    state: dict[str, Any] = {"desk": "Finance desk of an insurance broker (Mail, Sheets, ERP)",
                             "tool_in_front": context.get("tool"), "actions_in_the_last_minute": recent[-10:]}
    if email:
        state["open_email"] = {"from": email.get("from"), "subject": email.get("subject"),
                               "body": (email.get("body") or "")[:600], "attachments": email.get("attachments") or []}
    if attachment:
        state["open_attachment"] = {
            "filename": attachment.get("filename"), "kind": attachment.get("kind"),
            "header_lines": attachment.get("title_lines") or [], "columns": attachment.get("columns") or [],
            "first_rows": (attachment.get("rows") or [])[:3], "total_line": attachment.get("total_line") or ""}
    return state


def q_process(corpus: tuple[sops.Sop, ...]) -> Question:
    return Question(
        id=PROCESS, kind="choice",
        instructions=("Which of the organisation's documented processes is the person carrying out on this work item? "
                      "Judge from the open email, the open attachment and what they did in the last minute."),
        options=[Option(id=s.id, label=s.title, description=f"{s.title}. {s.when}", prior=s.runs,
                        payload={"cues": s.cues}) for s in corpus],
    )


# Wordings of the yes/no gate, compared on the recorded traces (ENCORE_WORKING_WORDING picks one).
WORKING_WORDINGS = {
    "v1": ("Has the person started to carry out one of the organisation's documented processes on the open "
           "email, and is it already clear which one? Answer no while they are only looking through the "
           "inbox, reading something that needs no action, or when the email could still belong to "
           "several different processes."),
    "v2": ("Judging only from the open email, the open attachment and the last actions: is it clear which one of "
           "the organisation's documented processes this work item needs? Answer no if no email is open, if the "
           "email needs no action, or if what is visible would fit several different processes equally well."),
    "v3": ("Does what is on screen show beyond reasonable doubt which documented process the person is carrying "
           "out on this work item?"),
    "v4": "Is it clear which one of the organisation's documented processes the person is carrying out on this work item?",
    "v5": ("Look at the open email and, if one is open, the open attachment. Do they identify exactly one of the "
           "organisation's documented processes as the work this email needs? It does not matter whether the person "
           "has started yet, has only opened the email or the attachment, or is already in Sheets or the ERP doing "
           "the work. Answer yes when the subject, the text or the attachment's columns point to one process. Answer "
           "no only if no email is open, the email asks for nothing (for example a newsletter), or what is visible "
           "still fits several processes, for example a vague subject with the attachment not opened yet."),
}
# For wordings that describe the two answers instead of packing everything into the question.
WORKING_OUTCOMES = {
    "v4": {"yes": ("An email is open and what is visible, its text and where the process needs one the opened "
                   "attachment, identifies exactly one documented process."),
           "no": ("No email is open, or the email needs no action, or what is visible would still fit several "
                  "different processes, for example a vague subject line with the attachment not opened yet.")},
}


def q_working() -> Question:
    import os

    wording = os.getenv("ENCORE_WORKING_WORDING", "v5")
    return Question(id=WORKING, kind="noul", instructions=WORKING_WORDINGS.get(wording, WORKING_WORDINGS["v1"]),
                    payload=WORKING_OUTCOMES.get(wording, {}))


def match_questions(corpus: tuple[sops.Sop, ...]) -> list[Question]:
    return [q_process(corpus), q_working()]


ABSENT = "__absent__"  # the column answer for "this file has no such column"; the clerk is asked instead


def column_questions(sop: sops.Sop, attachment: dict[str, Any]) -> list[Question]:
    columns, rows = attachment.get("columns") or [], attachment.get("rows") or []
    out = []
    if not columns:  # a brochure or a letter has no table: nothing to ask, and an empty choice cannot be judged
        return out
    for field in sop.row_fields:
        seen = {sops.norm(k): v for k, v in field.seen_as.items()}
        options = []
        for i, header in enumerate(columns):
            samples = ", ".join(str(r[i]) for r in rows[:3] if i < len(r))
            options.append(Option(id=header, label=header, prior=seen.get(sops.norm(header), 0),
                                  description=f"Column “{header}” with values such as {samples}"))
        if os.getenv("ENCORE_COLUMN_ABSENT", "1") == "1":  # measured: see docs/experiments.md
            # Without this the judge must pick some column even when the file has none for this field,
            # and it then fills, say, the agent with the policyholder's name.
            options.append(Option(id=ABSENT, label="None of these columns", prior=0,
                                  description=f"The file has no column that holds the {field.label}"))
        out.append(Question(
            id=f"{COL}{sop.id}:{field.id}", kind="choice", options=options, payload={"field": field.id},
            instructions=(f"The person is carrying out this process: {sop.title}. Which column of the open attachment "
                          f"holds the {field.label} of each row?"),
        ))
    return out


class Match(BaseModel):
    """The outcome of a judged moment on the desk."""

    outcome: str  # offer | ask | quiet
    reason: str
    sop_id: str | None = None
    p: float = 0.0  # probability of the matched process
    p_working: float = 0.0
    mapping: dict[str, str] = Field(default_factory=dict)  # field id -> column header
    unsure: list[str] = Field(default_factory=list)  # field ids that are close calls


def match_verdict(decisions: dict[str, Decision], th: Thresholds) -> Match:
    """Is one process far enough ahead, and is the person really working on it?"""
    process, working = decisions[PROCESS], decisions[WORKING].probabilities.get("yes", 0.0)
    base = {"sop_id": process.top, "p": process.p_top, "p_working": working}
    if working < th.gate:
        return Match(outcome="quiet", reason="not_working_yet", **base)
    if process.p_top < th.include or process.margin < MARGIN:
        return Match(outcome="quiet", reason="unsure_which_process", **base)
    return Match(outcome="offer", reason="matched", **base)


def column_verdict(match: Match, sop: sops.Sop, decisions: dict[str, Decision], th: Thresholds,
                   resolved: dict[str, str] | None = None) -> Match:
    """Which column holds which value; close calls become questions, too many of them silence."""
    resolved = resolved or {}
    mapping: dict[str, str] = {}
    unsure: list[str] = []
    confidence: dict[str, float] = {}
    for field in sop.row_fields:
        d = decisions.get(f"{COL}{sop.id}:{field.id}")
        if field.id in resolved:
            mapping[field.id], confidence[field.id] = resolved[field.id], 1.0
        elif d is not None and d.p_top >= th.include and d.top != ABSENT:
            mapping[field.id], confidence[field.id] = d.top, d.p_top
        else:
            unsure.append(field.id)
    # Two values cannot come from one column: keep the surer one, ask about the other.
    for a in list(mapping):
        for b in list(mapping):
            if a < b and a in mapping and b in mapping and mapping[a] == mapping[b]:
                loser = a if confidence[a] < confidence[b] else b
                unsure.append(loser)
                del mapping[loser]
    update = {"mapping": mapping, "unsure": unsure}
    if len(unsure) > MAX_QUESTIONS:
        return match.model_copy(update=update | {"outcome": "quiet", "reason": "cannot_read_attachment"})
    if unsure:
        return match.model_copy(update=update | {"outcome": "ask", "reason": "close_call_column"})
    return match.model_copy(update=update | {"outcome": "offer", "reason": "matched"})


def missing_values(sop: sops.Sop, values: dict[str, Any]) -> list[str]:
    """Placeholders the process needs that could not be read off the screen, for example the month."""
    known = {k for k, v in values.items() if v not in (None, "")} | {f.id for f in sop.row_fields} | {"left"}
    missing: list[str] = []
    for step in sop.steps:
        used = set(re.findall(r"\{(\w+)\}", f"{step.say} {step.do}"))
        missing += sorted(used - known)
        known |= set(step.learn or {})
    return missing + sorted(set(re.findall(r"\{(\w+)\}", sop.reply or "")) - known)


def settle(match: Match, context: dict[str, Any], clicks: list[str]) -> tuple[Match, dict[str, Any]]:
    """From a matched process to a concrete plan, or a reason why there is none yet.

    Returns the (possibly downgraded) match and the plan: process, values, rows, steps, actions left.
    """
    if match.outcome == "quiet" or not match.sop_id:
        return match, {}
    sop = sops.by_id(match.sop_id)
    attachment = (context.get("mail") or {}).get("attachment") or {}
    if sop.needs_attachment and not attachment:
        return match.model_copy(update={"outcome": "quiet", "reason": "attachment_not_open"}), {}
    rows = sops.rows_from(attachment, match.mapping, sop.row_fields) if sop.row_fields else []
    if sop.row_fields and not rows and match.outcome == "offer":
        return match.model_copy(update={"outcome": "quiet", "reason": "no_rows_found"}), {}
    values = work_values(sop, sops.base_values(context), rows)
    if match.outcome == "offer" and missing_values(sop, values):
        return match.model_copy(update={"outcome": "quiet", "reason": "missing_value"}), {}  # never type a blank
    steps = sops.plan(sop, values, rows, sops.steps_done(sop, context, clicks))
    left = sops.actions_left(steps)
    pending = {"sop": sop, "values": values, "rows": rows, "steps": steps, "left": left}
    if match.outcome == "offer" and left < MIN_ACTIONS:
        return match.model_copy(update={"outcome": "quiet", "reason": "too_little_left"}), pending
    return match, pending
