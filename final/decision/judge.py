"""The calibrated judge: turns a state dict plus a choice of options into a probability
distribution, instead of trusting a single self-reported confidence number.

Ported and trimmed from encore/encore/judge.py (team Con-Fusion, Encore track). The original
also supports TypeSafe AI's "Jev" judge; that half is dropped here since this project only
needs a judge that runs on a plain OpenAI key. What's kept, unchanged in spirit:

- `OpenAIJudge` reads token log-probabilities to get an actual distribution over the options,
  not just "ask the model for a number and trust it."
- `decide()` asks every choice question twice with the option order reversed and averages the
  two answers, because models lean toward whichever option is listed first.
- `decide()` pools the judge's answer with a prior from past-run counts:
  p(option) is proportional to prior^a * judge^b. With a uniform prior (the default here,
  since this project has no real historical run counts yet) this just adds smoothing.
"""
from __future__ import annotations

import asyncio
import math
import re
import time
from typing import Any, Protocol

from pydantic import BaseModel

from .schema import NO, YES, Decision, Question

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


def normalise(d: Dist) -> Dist:
    total = sum(max(v, 0.0) for v in d.values())
    if total <= 0:
        return {k: 1.0 / len(d) for k in d} if d else {}
    return {k: max(v, 0.0) / total for k, v in d.items()}


def prior_from_counts(question: Question, smoothing: float = 1.0) -> Dist:
    """Counts of what past runs did -> a smoothed prior. No counts at all -> uniform."""
    ids = question.option_ids()
    if not any(o.prior is not None for o in question.options):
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
        final = pool(judged, prior, cfg.a, cfg.b) if q.kind == "choice" else judged
        top, p_top, margin = top_and_margin(final)
        out[q.id] = Decision(
            question_id=q.id, probabilities=final, top=top, p_top=p_top, margin=margin,
            raw=judged, prior=prior, latency_ms=latency_ms,
        )
    return out


def decide_sync(judge: Judge, state: dict[str, Any], questions: list[Question], cfg: PoolConfig | None = None) -> dict[str, Decision]:
    """Convenience wrapper for callers (like matcher.py) that are not themselves async."""
    return asyncio.run(decide(judge, state, questions, cfg))


# -------------------------------------------------------------------------- OpenAI

_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


class OpenAIJudge:
    """A judge that runs on a plain OpenAI key: one-letter answers read through token
    log-probabilities, so the distribution reflects the model's actual uncertainty rather
    than a single sampled guess.

    `calibrated` turns False if the model did not return log-probabilities; the distribution
    is then a guess around the single answered letter and must not be reported as calibrated.
    """

    name = "openai"

    def __init__(self, model: str | None = None) -> None:
        import os

        self.model = model or os.environ.get("MATCHER_JUDGE_MODEL") or "gpt-4.1"
        self.calibrated = True
        self._client = None

    def _get_client(self):
        if self._client is None:
            from openai import AsyncOpenAI

            self._client = AsyncOpenAI()
        return self._client

    async def ask(self, state: dict[str, Any], questions: list[Question]) -> dict[str, Dist]:
        answers = await asyncio.gather(*(self._one(state, q) for q in questions))
        return {q.id: a for q, a in zip(questions, answers)}

    async def _one(self, state: dict[str, Any], q: Question) -> Dist:
        import json

        if q.kind == "noul":
            labelled = [("Y", YES, "Yes"), ("N", NO, "No")]
        else:
            labelled = [(_LETTERS[i], o.id, f"{o.id}: {o.description or o.label}") for i, o in enumerate(q.options)]
        lines = "\n".join(f"{letter}. {text}" for letter, _, text in labelled)
        prompt = (
            f"{q.instructions}\n\nContext (JSON):\n{json.dumps(state, ensure_ascii=False)}\n\n"
            f"Options:\n{lines}\n\nAnswer with the single letter of the best option and nothing else."
        )
        response = await self._get_client().chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1,
            temperature=0,
            logprobs=True,
            top_logprobs=20,
        )
        by_letter = _letter_probabilities(response, {letter for letter, _, _ in labelled})
        if not by_letter:
            self.calibrated = False
            answered = (response.choices[0].message.content or "").strip()[:1].upper()
            by_letter = {letter: (0.9 if letter == answered else 0.1 / max(len(labelled) - 1, 1)) for letter, _, _ in labelled}
        return normalise({option_id: by_letter.get(letter, 0.0) for letter, option_id, _ in labelled})


def _letter_probabilities(response: Any, letters: set[str]) -> Dist:
    """Read the first output token's top log-probabilities from a chat completion."""
    try:
        token_logprobs = response.choices[0].logprobs.content[0].top_logprobs
    except (AttributeError, IndexError, TypeError):
        return {}
    found: Dist = {}
    for alt in token_logprobs or []:
        letter = str(getattr(alt, "token", "")).strip().upper()
        if letter in letters:
            found[letter] = found.get(letter, 0.0) + math.exp(float(alt.logprob))
    return found


# ------------------------------------------------------------------------------ Stub

_POSITIVE = re.compile(r"\b(best|love|loved|great|perfect)\b", re.I)


class StubJudge:
    """Offline keyword baseline -- no network. Returns a uniform-ish guess so the pipeline
    stays runnable without a key; not meant to be reported as a real result."""

    name = "stub"

    async def ask(self, state: dict[str, Any], questions: list[Question]) -> dict[str, Dist]:
        return {q.id: {i: 1.0 / len(q.option_ids()) for i in q.option_ids()} for q in questions}
