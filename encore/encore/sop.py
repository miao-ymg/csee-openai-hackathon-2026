"""The organisation's process corpus: what work is done here and how.

One JSON file per process in corpus/. A process says when it applies, how often it was carried
out (the prior), which values it needs from the work item, and its steps as plain UI actions.
The same steps serve three purposes: the plan shown to the person, the actions the agent runs
after a handover, and the scripted runs that produce evaluation traces.

Actions are small lists:
  ["click", role, name]      click the control with this accessible name
  ["fill", label, value]     type a value into the field with this label
  ["select", label, value]   choose an option in the dropdown with this label
Text in {braces} is filled in from the values taken off the work item.
"""

from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "corpus"

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september",
          "october", "november", "december"]


class RowField(BaseModel):
    """One value per statement row that the process needs, and how past runs found it."""

    id: str
    label: str  # how the card names it, for example "commission"
    kind: str = "text"  # text | money | date
    seen_as: dict[str, int] = Field(default_factory=dict)  # column header -> past runs that used it
    # The process can go on without it (the cell stays empty) when the judge is sure the file has no
    # such column. ENCORE_OPTIONAL_ABSENT=0 turns this off: a missing column is then always a question.
    optional: bool = False


class Step(BaseModel):
    id: str
    say: str  # the plan line, with {placeholders}
    do: list[list[str]]
    at: list[str] = Field(default_factory=list)  # where the step happens: tool, then screen (clicked only if not in front)
    each: bool = False  # repeat once per row taken from the attachment
    seen: str | None = None  # dotted path into the page context that is set once the step is done
    outward: bool = False  # the step leaves the desk (sends something, books something)
    skip_if_listed: list[str] | None = None  # [table name, value, ...]: skip the row when the table has it
    learn: dict[str, str] = Field(default_factory=dict)  # value name -> context path, read after the step
    expect_status: str | None = None  # status text the page must show after the step


class Sop(BaseModel):
    id: str
    title: str
    when: str  # what triggers it and what tells it apart; shown to the judge as the option text
    cues: list[str] = Field(default_factory=list)  # keywords, used only by the offline baseline
    desk: str = "finance"
    runs: int = 0  # times carried out in the corpus: the prior before any evidence
    needs_attachment: bool = True
    row_fields: list[RowField] = Field(default_factory=list)
    steps: list[Step] = Field(default_factory=list)
    reply: str = ""  # reply text template

    def actions_total(self, rows: int) -> int:
        return sum(len(s.do) * (rows if s.each else 1) for s in self.steps)


@lru_cache
def corpus(desk: str = "finance") -> tuple[Sop, ...]:
    sops = [Sop.model_validate_json(p.read_text()) for p in sorted(CORPUS.glob("*.json"))]
    return tuple(s for s in sops if s.desk == desk)


def by_id(sop_id: str, desk: str = "finance") -> Sop:
    return next(s for s in corpus(desk) if s.id == sop_id)


# --------------------------------------------------------------- reading values


def dig(data: Any, path: str) -> Any:
    """Follow a dotted path through dicts and lists; -1 means the last item. None if absent."""
    for part in path.split("."):
        if data is None:
            return None
        if isinstance(data, list):
            index = int(part)
            data = data[index] if -len(data) <= index < len(data) else None
        else:
            data = data.get(part) if isinstance(data, dict) else None
    return data


def norm(header: str) -> str:
    return re.sub(r"[^a-z0-9#]+", " ", header.lower()).strip()


def month_of(texts: list[str]) -> str | None:
    """The statement month as YYYY-MM, from header lines or the file name. Dates are read in code."""
    for text in texts:
        found = re.search(r"(20\d{2})[-_/.](0[1-9]|1[0-2])(?!\d)", text)
        if found:
            return f"{found.group(1)}-{found.group(2)}"
    for text in texts:
        found = re.search(r"\b(" + "|".join(m[:3] for m in MONTHS) + r")[a-z]*\.?\s+(20\d{2})\b", text.lower())
        if found:
            number = [m[:3] for m in MONTHS].index(found.group(1)) + 1
            return f"{found.group(2)}-{number:02d}"
    return None


def month_without_year(texts: list[str], received: str) -> str | None:
    """A month named without a year ("the November figures"), dated by the email: the latest such
    month that is not after the month the email was received. None without a readable date."""
    date = re.match(r"(20\d{2})-(0[1-9]|1[0-2])", received or "")
    if not date:
        return None
    year, now = int(date.group(1)), int(date.group(2))
    for text in texts:
        # Capitalised names only, so that "you may find" is not read as May.
        found = re.search(r"\b(" + "|".join(m.capitalize() for m in MONTHS) + r")\b", text)
        if found:
            number = MONTHS.index(found.group(1).lower()) + 1
            return f"{year if number <= now else year - 1}-{number:02d}"
    return None


def money(text: str) -> float | None:
    cleaned = re.sub(r"[^0-9.\-]", "", str(text).replace(",", ""))
    try:
        return float(cleaned)
    except ValueError:
        return None


def clean(value: str, kind: str) -> str:
    if kind == "money":
        number = money(value)
        return f"{number:.2f}" if number is not None else str(value).strip()
    return str(value).strip()


def total_in(line: str | None) -> float | None:
    """The last amount written in a total line such as 'Total commission due: $1,482.40'."""
    amounts = re.findall(r"-?\$?\d[\d,]*\.\d{2}", line or "")
    return money(amounts[-1]) if amounts else None


def rows_from(attachment: dict[str, Any], mapping: dict[str, str], fields: list[RowField]) -> list[dict[str, str]]:
    """Attachment rows in the process's own field names, given which column holds which field."""
    columns = attachment.get("columns") or []
    index = {f.id: columns.index(mapping[f.id]) for f in fields if mapping.get(f.id) in columns}
    out = []
    for cells in attachment.get("rows") or []:
        row = {f.id: clean(cells[index[f.id]], f.kind) for f in fields if f.id in index and index[f.id] < len(cells)}
        if any(row.values()):
            row |= {f.id: "" for f in fields if f.optional and f.id not in mapping}  # left out on purpose: empty, never "{agent}"
            out.append(row)
    return out


# --------------------------------------------------------------------- the plan


def fill(text: str, values: dict[str, Any]) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: str(values.get(m.group(1), m.group(0))), text)


def signature(step: Step) -> tuple[str, str] | None:
    """The action that completes a step, as (verb, name pattern); None if it names nothing fixed."""
    verb, *rest = step.do[-1]
    name = rest[-1] if verb == "click" else rest[0]
    if re.fullmatch(r"\{\w+\}", name):
        return None
    return verb, "^" + re.sub(r"\\\{\w+\\\}", ".+", re.escape(name)) + "$"


def steps_done(sop: Sop, context: dict[str, Any], clicks: list[str]) -> dict[str, int]:
    """How far the person already is: per step id, how many times they completed it.

    A step counts as done when the page context shows its result (`seen`) or when the person
    clicked the control that completes it.
    """
    done: dict[str, int] = {}
    for step in sop.steps:
        if step.seen:
            done[step.id] = 1 if dig(context, step.seen) else 0
            continue
        sig = signature(step)
        done[step.id] = sum(1 for name in clicks if sig and re.match(sig[1], name)) if sig else 0
    return done


class PlanStep(BaseModel):
    id: str
    say: str
    state: str  # done | todo
    actions: list[list[str]] = Field(default_factory=list)  # every UI action still to do in this step
    values: list[dict[str, str]] = Field(default_factory=list)  # the row behind each repetition
    outward: bool = False


def plan(sop: Sop, values: dict[str, Any], rows: list[dict[str, str]], done: dict[str, int]) -> list[PlanStep]:
    """The remaining work as a list of steps, each with the concrete actions still to run."""
    out = []
    reached = max((i for i, s in enumerate(sop.steps) if done.get(s.id)), default=-1)
    for i, step in enumerate(sop.steps):
        repeats = rows if step.each else [{}]
        todo = repeats[min(done.get(step.id, 0), len(repeats)):] if step.each else ([] if done.get(step.id) else repeats)
        if i < reached and not step.each:
            todo = []  # the person is already past it
        say = fill(step.say, values | {"n": len(rows), "left": len(todo)})
        out.append(PlanStep(
            id=step.id, say=say, state="todo" if todo else "done", outward=step.outward, values=list(todo),
            # one entry per action, so the count is the number of clicks and fields still to do
            actions=[[fill(part, values | row) for part in action] for row in todo for action in step.do],
        ))
    return out


def actions_left(steps: list[PlanStep]) -> int:
    """UI actions still to do: clicks, fields to fill, dropdowns to set."""
    return sum(len(s.actions) for s in steps)


def base_values(context: dict[str, Any]) -> dict[str, Any]:
    """Values every process can use, read off the open email and attachment in code."""
    mail = context.get("mail") or {}
    email, attachment = mail.get("email") or {}, mail.get("attachment") or {}
    texts = (attachment.get("title_lines") or []) + [attachment.get("filename") or "", email.get("subject") or ""]
    month = month_of(texts)
    if not month and os.getenv("ENCORE_MONTH_FROM_DATE", "1") == "1":
        month = month_without_year(texts, email.get("received") or "")
    values = {"carrier": email.get("from"), "email_name": f"{email.get('from')} \u2014 {email.get('subject')}",
              "attachment": attachment.get("filename") or (email.get("attachments") or [None])[0], "month": month}
    if month:
        values["month_name"] = f"{MONTHS[int(month[5:]) - 1].capitalize()} {month[:4]}"
    return {k: v for k, v in values.items() if v}


def not_in_front(at: list[str], context: dict[str, Any]) -> list[str]:
    """Which of a step's navigation buttons still need a click, given what is in front now."""
    if not at:
        return []
    tool = at[0].lower()
    if context.get("tool") != tool:
        return list(at)
    here = (context.get(tool) or {}).get("sheet") or (context.get(tool) or {}).get("screen")
    return [name for name in at[1:] if name != here]


def load_case(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())
