"""The judge: turns visible context plus a set of options into a probability distribution.

`JevJudge` is the real one. `OpenAIJudge` stands in while there is no Jev key. `StubJudge` is a
keyword baseline that needs no network; it keeps tests and the evaluation runnable offline.

`decide()` wraps any judge with the two things we add on top of the raw model:
order averaging (Jev leans toward the first option listed) and pooling with the prior from
past runs: p(option) is proportional to prior^a * judge^b.
"""

from __future__ import annotations

import asyncio
import json
import math
import os
import re
import time
from typing import Any, Protocol

from pydantic import BaseModel

from encore.schema import NO, YES, Decision, Question

REV = "::rev"
EPS = 1e-6

Dist = dict[str, float]


class Judge(Protocol):
    name: str

    async def ask(self, state: dict[str, Any], questions: list[Question]) -> dict[str, Dist]:
        """Return, per question id, a probability per option id (or yes/no)."""
        ...


class PoolConfig(BaseModel):
    a: float = 0.5  # weight of the prior from past runs
    b: float = 1.0  # weight of the judge
    smoothing: float = 1.0  # add-k smoothing on prior counts
    order_average: bool = True
    # Calibration of the per-excerpt yes/no, fitted on the tune split: p' = sigmoid(scale * logit(p) + shift)
    cal_scale: float = 1.0
    cal_shift: float = 0.0


UNIT = "unit:"


def calibrate(p: float, scale: float, shift: float) -> float:
    p = min(max(p, 1e-4), 1 - 1e-4)
    return 1.0 / (1.0 + math.exp(-(scale * math.log(p / (1 - p)) + shift)))


def finalise(question: Question, judged: Dist, prior: Dist, cfg: PoolConfig) -> Dist:
    """From the judge's raw answer to the distribution the policy uses."""
    if question.kind == "choice":
        return pool(judged, prior, cfg.a, cfg.b)
    if question.id.startswith(UNIT):
        yes = calibrate(judged.get(YES, 0.0), cfg.cal_scale, cfg.cal_shift)
        return {YES: yes, NO: 1.0 - yes}
    return judged


def normalise(d: Dist) -> Dist:
    total = sum(max(v, 0.0) for v in d.values())
    if total <= 0:
        return {k: 1.0 / len(d) for k in d} if d else {}
    return {k: max(v, 0.0) / total for k, v in d.items()}


def prior_from_counts(question: Question, smoothing: float = 1.0) -> Dist:
    """Counts of what past runs did -> a smoothed prior. No counts at all -> uniform."""
    ids = question.option_ids()
    if question.kind == "noul" or not any(o.prior is not None for o in question.options):
        return {i: 1.0 / len(ids) for i in ids}
    counts = {o.id: float(o.prior or 0.0) for o in question.options}
    return normalise({i: counts[i] + smoothing for i in ids})


def pool(judged: Dist, prior: Dist, a: float, b: float) -> Dist:
    """Log-linear pooling: prior^a * judged^b, renormalised."""
    out = {}
    for k in judged:
        out[k] = math.exp(a * math.log(max(prior.get(k, EPS), EPS)) + b * math.log(max(judged[k], EPS)))
    return normalise(out)


def top_and_margin(d: Dist) -> tuple[str, float, float]:
    ranked = sorted(d.items(), key=lambda kv: kv[1], reverse=True)
    top, p_top = ranked[0]
    runner_up = ranked[1][1] if len(ranked) > 1 else 0.0
    return top, p_top, p_top - runner_up


def _reversed_copy(q: Question) -> Question:
    return q.model_copy(update={"id": q.id + REV, "options": list(reversed(q.options))})


async def decide(
    judge: Judge, state: dict[str, Any], questions: list[Question], cfg: PoolConfig | None = None
) -> dict[str, Decision]:
    """Ask every question in one call and return pooled decisions keyed by question id."""
    cfg = cfg or PoolConfig()
    asked = list(questions)
    if cfg.order_average:
        asked += [_reversed_copy(q) for q in questions if q.kind == "choice" and len(q.options) > 1]
    started = time.perf_counter()
    raw = await judge.ask(state, asked)
    latency_ms = (time.perf_counter() - started) * 1000

    out: dict[str, Decision] = {}
    for q in questions:
        ids = q.option_ids()
        judged = normalise({i: raw[q.id].get(i, 0.0) for i in ids})
        if q.id + REV in raw:
            rev = normalise({i: raw[q.id + REV].get(i, 0.0) for i in ids})
            judged = normalise({i: (judged[i] + rev[i]) / 2 for i in ids})
        prior = prior_from_counts(q, cfg.smoothing)
        final = finalise(q, judged, prior, cfg)
        top, p_top, margin = top_and_margin(final)
        out[q.id] = Decision(
            question_id=q.id, probabilities=final, top=top, p_top=p_top, margin=margin,
            jev=judged, prior=prior, latency_ms=latency_ms,
        )
    return out


# --------------------------------------------------------------------------- Jev


class JevJudge:
    """TypeSafe AI's Jev through the official SDK. One request carries all questions."""

    name = "jev"

    def __init__(self, model: str | None = None) -> None:
        self.model = model or os.getenv("ENCORE_JEV_MODEL") or "jev-latest"
        self._client = None

    def _get_client(self):
        if self._client is None:
            from typesafe_sdk import AsyncTypeSafeClient

            self._client = AsyncTypeSafeClient()  # reads TYPESAFE_API_KEY
        return self._client

    async def ask(self, state: dict[str, Any], questions: list[Question]) -> dict[str, Dist]:
        from typesafe_sdk import Choice, Noul

        payload = {}
        for q in questions:
            if q.kind == "noul":
                said = q.payload or {}  # optional descriptions of what yes and no mean
                outcomes = {k: said[v] for k, v in (("true", "yes"), ("false", "no")) if said.get(v)}
                payload[q.id] = Noul(instructions=q.instructions, criteria=outcomes or None)
            else:
                payload[q.id] = Choice(
                    instructions=q.instructions,
                    criteria={o.id: (o.description or o.label or None) for o in q.options},
                )
        response = await self._get_client().system_one(state=state, questions=payload, model=self.model)
        self.last_usage = getattr(response, "usage", None)  # token counts, for cost tracking
        out: dict[str, Dist] = {}
        for q in questions:
            answer = response.answers[q.id]
            if q.kind == "noul":
                out[q.id] = {YES: float(answer.noul), NO: 1.0 - float(answer.noul)}
            else:
                out[q.id] = {o.id: float(answer.probabilities.get(o.id, 0.0)) for o in q.options}
        return out

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()


# ------------------------------------------------------------------------ OpenAI

_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


class OpenAIJudge:
    """Stand-in while there is no Jev key: one-letter answers read through token log-probabilities.

    `calibrated` turns False if the model did not return log-probabilities; the distribution is then
    a guess around the single answered letter and must not be reported as calibrated.
    """

    name = "openai"

    def __init__(self, model: str | None = None) -> None:
        self.model = model or os.getenv("ENCORE_OPENAI_MODEL") or "gpt-6-luna"
        self.calibrated = True
        self._client = None

    def _get_client(self):
        if self._client is None:
            from openai import AsyncOpenAI

            # The SDK waits up to 10 minutes for a stalled request, which freezes the desk with no card.
            # Give up after 20 s instead; the SDK retries twice, and the desk shows its dot if all fail.
            self._client = AsyncOpenAI(timeout=float(os.getenv("ENCORE_OPENAI_TIMEOUT") or 20))
        return self._client

    async def ask(self, state: dict[str, Any], questions: list[Question]) -> dict[str, Dist]:
        answers = await asyncio.gather(*(self._one(state, q) for q in questions))
        return {q.id: a for q, a in zip(questions, answers)}

    # Request options from most to least informative. A model that rejects one set (for example
    # no log-probabilities, or no way to switch reasoning off) is asked again with the next.
    _OPTIONS = (
        {"reasoning": {"effort": "none"}, "top_logprobs": 20, "include": ["message.output_text.logprobs"], "max_output_tokens": 16},
        {"top_logprobs": 20, "include": ["message.output_text.logprobs"], "max_output_tokens": 16},
        {"reasoning": {"effort": "low"}},
        {},
    )
    _level = 0

    async def _create(self, prompt: str):
        from openai import BadRequestError

        while True:
            try:
                return await self._get_client().responses.create(model=self.model, input=prompt, **self._OPTIONS[self._level])
            except BadRequestError:
                if self._level >= len(self._OPTIONS) - 1:
                    raise
                self._level += 1  # remembered for the rest of the run

    async def _one(self, state: dict[str, Any], q: Question) -> Dist:
        if q.kind == "noul":
            labelled = [("Y", YES, "Yes"), ("N", NO, "No")]
        else:
            labelled = [(_LETTERS[i], o.id, f"{o.id}: {o.description or o.label}") for i, o in enumerate(q.options)]
        lines = "\n".join(f"{letter}. {text}" for letter, _, text in labelled)
        prompt = (
            f"{q.instructions}\n\nContext (JSON):\n{json.dumps(state, ensure_ascii=False)}\n\n"
            f"Options:\n{lines}\n\nAnswer with the single letter of the best option and nothing else."
        )
        response = await self._create(prompt)
        by_letter = _letter_probabilities(response.model_dump(), {letter for letter, _, _ in labelled})
        if not by_letter:
            self.calibrated = False
            answered = (getattr(response, "output_text", "") or "").strip()[:1].upper()
            by_letter = {letter: (0.9 if letter == answered else 0.1 / max(len(labelled) - 1, 1)) for letter, _, _ in labelled}
        return normalise({option_id: by_letter.get(letter, 0.0) for letter, option_id, _ in labelled})


class VerbalJudge(OpenAIJudge):
    """The same prompt, but the model writes its confidence: "<letter> <0-100>" in plain text.

    Only choice questions change; yes/no questions stay on log-probabilities. The written number
    goes to the answered letter and the rest is shared evenly by the other options, so `decide`
    can order-average and pool it exactly as it does the log-probability answer. `raw` keeps
    every written answer (letter, number, text) for the analysis.
    """

    name = "openai-verbal"
    _VERBAL = {"reasoning": {"effort": "none"}, "max_output_tokens": 16}

    def __init__(self, model: str | None = None) -> None:
        super().__init__(model)
        self.raw: list[dict[str, Any]] = []

    async def _one(self, state: dict[str, Any], q: Question) -> Dist:
        if q.kind == "noul":
            return await super()._one(state, q)
        labelled = [(_LETTERS[i], o.id, f"{o.id}: {o.description or o.label}") for i, o in enumerate(q.options)]
        lines = "\n".join(f"{letter}. {text}" for letter, _, text in labelled)
        prompt = (
            f"{q.instructions}\n\nContext (JSON):\n{json.dumps(state, ensure_ascii=False)}\n\n"
            f"Options:\n{lines}\n\nAnswer with the single letter of the best option, a space, and how confident you "
            f"are that it is right as a whole number from 0 to 100, for example \"B 70\". Nothing else."
        )
        response = await self._get_client().responses.create(model=self.model, input=prompt, **self._VERBAL)
        text = (getattr(response, "output_text", "") or "").strip()
        found = re.match(r"\W*([A-Z])\W+(\d{1,3})", text.upper())
        letters = [letter for letter, _, _ in labelled]
        if not found or found.group(1) not in letters:  # unreadable: no information, a flat answer
            self.raw.append({"question": q.id, "text": text, "letter": None, "confidence": None})
            return {option_id: 1.0 / len(labelled) for _, option_id, _ in labelled}
        letter, c = found.group(1), min(int(found.group(2)), 100) / 100
        self.raw.append({"question": q.id, "text": text, "letter": letter, "confidence": c})
        rest = (1.0 - c) / max(len(labelled) - 1, 1)
        return {option_id: (c if lt == letter else rest) for lt, option_id, _ in labelled}


def _letter_probabilities(dump: dict[str, Any], letters: set[str]) -> Dist:
    """Find the first output token's top log-probabilities anywhere in a Responses payload."""
    for item in dump.get("output") or []:
        for part in item.get("content") or []:
            for token in part.get("logprobs") or []:
                found: Dist = {}
                for alt in token.get("top_logprobs") or []:
                    letter = str(alt.get("token", "")).strip().upper()
                    if letter in letters:
                        found[letter] = found.get(letter, 0.0) + math.exp(float(alt.get("logprob", -99)))
                if found:
                    return found
    return {}


# -------------------------------------------------------------------------- Stub

_POSITIVE = re.compile(
    r"\b(best|love|loved|great|perfect|perfectly|comfortable|comfy|soft|amazing|favorite|favourite|excellent|"
    r"recommend|happy|warm|cozy|cosy|beautiful|flattering|fantastic|wonderful|awesome|quality|durable)\b", re.I)
_QUALIFIER = re.compile(
    r"\b(but|however|though|although|wish|only|except|unfortunately|tight|loose|shrunk|shrank|pilled|pilling|"
    r"returned|return|disappointed|disappointing|small|large|short|long|thin|itchy|faded|not|never|cheap)\b|n't", re.I)


def _sentiment(text: str) -> float:
    return len(_POSITIVE.findall(text)) - 2.0 * len(_QUALIFIER.findall(text))


class StubJudge:
    """Offline keyword baseline. Also the 'no model' row of the ablation table."""

    name = "stub"

    async def ask(self, state: dict[str, Any], questions: list[Question]) -> dict[str, Dist]:
        return {q.id: self._one(state, q) for q in questions}

    def _one(self, state: dict[str, Any], q: Question) -> Dist:
        base = q.id.removesuffix(REV)
        if q.kind == "noul":
            if base == "task":
                p = 0.2 + (0.5 if state.get("request") else 0.0) + 0.1 * min(len(state.get("recent_actions") or []), 2)
            elif base.startswith("unit:"):
                score = _sentiment(q.payload.get("quote", ""))
                p = 0.85 if score > 0 else (0.45 if score == 0 else 0.1)
            elif base == "same_product":
                request = (state.get("request") or "").lower()
                name = ((state.get("product_on_screen") or {}).get("name") or "").lower()
                words = [w for w in name.split() if len(w) > 2]
                hits = sum(1 for w in words if w in request)
                p = 0.9 if words and hits == len(words) else (0.5 if hits >= max(len(words) - 1, 1) else 0.1)
            elif base == "working":
                # Clear when the visible email and attachment single out one process: the lead in keyword hits
                # of the best process over the runner-up. A vague email with nothing opened has no lead.
                if not state.get("open_email"):
                    p = 0.05
                else:
                    from encore import sop as sops

                    text = json.dumps([state.get("open_email"), state.get("open_attachment")], ensure_ascii=False).lower()
                    hits = sorted((sum(1 for cue in s.cues if cue.lower() in text) for s in sops.corpus("finance")),
                                  reverse=True) + [0, 0]
                    p = min(0.25 + 0.2 * (hits[0] - hits[1]), 0.95)
            else:
                p = 0.5
            return {YES: p, NO: 1 - p}
        if base == "process":
            # Count each process's keywords in the visible email and attachment.
            text = json.dumps([state.get("open_email"), state.get("open_attachment")], ensure_ascii=False).lower()
            return normalise({o.id: math.exp(1.2 * sum(1 for cue in o.payload.get("cues", []) if cue.lower() in text))
                              for o in q.options})
        return {o.id: 1.0 / len(q.options) for o in q.options}


def make_judge(name: str | None = None) -> Judge:
    from encore import tracing

    name = (name or os.getenv("ENCORE_JUDGE") or "stub").lower()
    judge: Judge = JevJudge() if name == "jev" else OpenAIJudge() if name == "openai" else StubJudge()
    return tracing.traced(judge)  # the judge itself when no Langfuse keys are set
