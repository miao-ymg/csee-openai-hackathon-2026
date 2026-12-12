"""Optional Langfuse tracing. See docs/langfuse.md.

Tracing is on only when the `langfuse` package is installed and LANGFUSE_PUBLIC_KEY and
LANGFUSE_SECRET_KEY are in the environment. Otherwise every call here does nothing, and nothing
is imported from langfuse.

    judge = tracing.traced(judge)
    with tracing.moment("desk.moment", session=case_id, input=state, tags=["jev", "desk"]) as m:
        decisions = await decide(judge, state, questions, cfg)   # shows up under the moment
        m.done(output={...}, scores={"p_process": 0.93, "offered": True, "outcome": "offer"})
    tracing.flush()

One moment is one trace in Langfuse. `session` groups the moments of one work item. Tracing must
never break the app: an error raised by the SDK is caught here and reported once on stderr.

Written against langfuse 5.3 (the OpenTelemetry-based SDK): `get_client()`,
`start_as_current_observation()`, `propagate_attributes()`, `score()` / `score_trace()`.
"""

from __future__ import annotations

import math
import os
import sys
import threading
from functools import partial
from typing import Any, Callable

PUBLIC_KEY, SECRET_KEY = "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"
SWITCH = "LANGFUSE_TRACING_ENABLED"  # set to "false" to turn tracing off without removing the keys

# USD per million tokens, by judge name. A judge listed here gets its cost from us. For any other
# model Langfuse works the cost out itself, if it knows a price for the model name.
PRICES: dict[str, dict[str, float]] = {"jev": {"input": 0.042, "output": 0.0}}

# How the token counts may be named on a judge's `last_usage`, most specific name first.
_TOKEN_FIELDS = {
    "input": ("input_tokens", "prompt_tokens", "input"),
    "output": ("output_tokens", "completion_tokens", "output"),
    "total": ("total_tokens", "total"),
}

_client: Any = None  # the Langfuse client, made on first use (tests put a fake here with set_client)
_propagate: Any = None  # langfuse.propagate_attributes: sets session, tags and trace name
_broken = False  # the SDK could not be loaded: stay off for the rest of the run
_warned = False


def _warn(error: BaseException) -> None:
    global _warned
    if not _warned:
        _warned = True
        print(f"[tracing] Langfuse call failed, the app carries on without it: {error!r}", file=sys.stderr, flush=True)


def _try(call: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    try:
        return call(*args, **kwargs)
    except Exception as error:
        _warn(error)
        return None


def _configured() -> bool:
    env = os.environ
    return bool(env.get(PUBLIC_KEY) and env.get(SECRET_KEY)) and env.get(SWITCH, "true").strip().lower() != "false"


def _load() -> bool:
    """Import the SDK and make the client. No network call happens here."""
    global _client, _propagate, _broken
    try:
        from langfuse import get_client, propagate_attributes

        _client, _propagate = get_client(), propagate_attributes  # reads the keys and LANGFUSE_BASE_URL
    except Exception as error:  # not installed, or it would not start
        _broken = True
        _warn(error)
        return False
    return True


def enabled() -> bool:
    """True only if the langfuse package imports and the keys are in the environment.

    The first True answer imports the SDK, which takes about a second. Call this once at startup
    so that the pause does not fall on the first judged moment.
    """
    if _client is not None:
        return True
    if _broken or not _configured():
        return False
    return _load()


def set_client(client: Any, propagate: Any = None) -> None:
    """For tests: use this client (and this stand-in for `propagate_attributes`) instead of the
    real ones. `set_client(None)` goes back to deciding from the environment."""
    global _client, _propagate, _broken, _warned
    _client, _propagate, _broken, _warned = client, propagate, False, False


def flush(timeout: float = 10.0) -> None:
    """Send everything recorded so far. Safe to call when tracing is off.

    Waits at most `timeout` seconds, also when the network is down. Meant for shutdown; inside a
    running loop use `await asyncio.to_thread(tracing.flush)`.
    """
    client = _client
    if client is None:
        return
    worker = threading.Thread(target=lambda: _try(lambda: client.flush()), name="tracing-flush", daemon=True)
    worker.start()
    worker.join(timeout)
    if worker.is_alive():
        _warn(TimeoutError(f"flush did not finish within {timeout:.0f} s"))


# --------------------------------------------------------------------------- spans


class _Off:
    """What moment() and step() hand out when tracing is off. Every call does nothing."""

    __slots__ = ()

    def __enter__(self) -> "_Off":
        return self

    def __exit__(self, *exc: Any) -> bool:
        return False

    def step(self, name: str, **_: Any) -> "_Off":
        return self

    def done(self, **_: Any) -> None:
        return None


_OFF = _Off()


class _Span:
    """One observation in Langfuse, used as `with ... as m:`.

    The SDK keeps the current observation in a context variable, so a plain `with` inside an
    `async` function is enough: whatever is started before the block ends, also after an `await`,
    becomes a child of this one.
    """

    def __init__(self, start: Callable[[], Any], around: Callable[[], Any] | None = None, root: bool = False) -> None:
        self._start = start  # gives the SDK context manager that yields the observation
        self._around = around  # gives the SDK context manager that sets session, tags and trace name
        self._root = root  # a moment (scores go on the trace) or a step (scores go on the step)
        self._open: list[Any] = []  # SDK context managers entered so far, left in reverse order
        self._obs: Any = None

    def __enter__(self) -> "_Span":
        try:
            if self._around is not None:
                self._enter(self._around())
            self._obs = self._enter(self._start())
        except Exception as error:
            self._obs = None
            _warn(error)
        return self

    def _enter(self, manager: Any) -> Any:
        value = manager.__enter__()
        self._open.append(manager)
        return value

    def __exit__(self, kind: Any, error: BaseException | None, tb: Any) -> bool:
        if error is not None and self._obs is not None:
            _try(lambda: self._obs.update(level="ERROR", status_message=f"{type(error).__name__}: {error}"[:500]))
        while self._open:
            manager = self._open.pop()
            try:
                manager.__exit__(kind, error, tb)  # ends the observation
            except Exception as raised:
                if raised is not error:
                    _warn(raised)
        return False  # an exception from the block always carries on to the caller

    def step(self, name: str, *, input: Any = None, metadata: Any = None, as_type: str = "span") -> "_Span | _Off":
        """A child of this observation, for one part of the work: `with run.step("enter_rows") as s:`."""
        obs = self._obs
        if obs is None:
            return _OFF
        return _Span(lambda: obs.start_as_current_observation(name=name, as_type=as_type, input=input, metadata=metadata))

    def done(self, *, output: Any = None, scores: dict[str, Any] | None = None, level: str | None = None,
             status_message: str | None = None, **fields: Any) -> None:
        """Record the result. Optional: leaving the block ends the observation either way.

        `level` is DEBUG, DEFAULT, WARNING or ERROR. `scores` maps a name to a number (numeric
        score), a bool (boolean score) or a string (categorical score). Anything else given by
        keyword, for example `metadata`, is passed to the SDK's `update()` as it is.
        """
        obs = self._obs
        if obs is None:
            return
        update = {"output": output, "level": level, "status_message": status_message, **fields}
        update = {key: value for key, value in update.items() if value is not None}
        if update:
            _try(lambda: obs.update(**update))
        for name, value in (scores or {}).items():
            _try(self._score, obs, name, value)

    def _score(self, obs: Any, name: str, value: Any) -> None:
        send = obs.score_trace if self._root else obs.score
        if isinstance(value, bool):  # before the number check: a bool is also an int
            send(name=name, value=1.0 if value else 0.0, data_type="BOOLEAN")
        elif isinstance(value, (int, float)):
            if math.isfinite(value):
                send(name=name, value=float(value), data_type="NUMERIC")
        elif isinstance(value, str) and value:
            send(name=name, value=value, data_type="CATEGORICAL")


def _ascii(value: Any) -> str:
    """Langfuse drops a session id, tag or trace name that is not ASCII or is over 200 characters."""
    return str(value).encode("ascii", "replace").decode()[:200]


def moment(name: str, *, session: str | None = None, input: Any = None, metadata: Any = None,
           tags: list[str] | None = None, as_type: str = "span") -> "_Span | _Off":
    """One judged moment or one handover, as one trace: `with tracing.moment(...) as m:`.

    `session` is the Langfuse session id: use the same value for all moments of one work item.
    `tags` are trace tags. `input` and `metadata` go on the trace's root observation.
    """
    if not enabled():
        return _OFF
    client, propagate = _client, _propagate
    around = None
    if propagate is not None:
        attributes: dict[str, Any] = {"trace_name": _ascii(name)}
        if session:
            attributes["session_id"] = _ascii(session)
        if tags:
            attributes["tags"] = [_ascii(tag) for tag in tags]
        around = partial(propagate, **attributes)
    return _Span(lambda: client.start_as_current_observation(name=name, as_type=as_type, input=input, metadata=metadata),
                 around, root=True)


# ------------------------------------------------------------------------- prompts

_prompts: dict[tuple[str, int], Any] = {}  # prompt clients fetched so far, so a judge call can be linked to one


def prompt(name: str, label: str, fallback: str) -> tuple[str, dict[str, Any]]:
    """The text of a prompt kept in Langfuse prompt management, and a note of which version it was.

    With tracing off, or if the prompt cannot be fetched, the local text is used and the note says
    so (`source: local`). The SDK caches a fetched prompt, so this costs a network call only now and then.
    """
    ref: dict[str, Any] = {"name": name, "label": label, "version": None, "source": "local"}
    if not enabled():
        return fallback, ref
    get = getattr(_client, "get_prompt", None)
    if get is None:
        return fallback, ref
    found = _try(lambda: get(name, label=label, fallback=fallback, cache_ttl_seconds=300, max_retries=1,
                             fetch_timeout_seconds=5))
    if found is None or getattr(found, "is_fallback", False) or not isinstance(getattr(found, "prompt", None), str):
        return fallback, ref
    _prompts[(name, found.version)] = found
    return found.prompt, ref | {"version": found.version, "source": "langfuse"}


def prompt_client(ref: dict[str, Any] | None) -> Any:
    """The fetched prompt a note from `prompt()` points at, or None."""
    if not ref or ref.get("source") != "langfuse":
        return None
    return _prompts.get((ref.get("name"), ref.get("version")))


# --------------------------------------------------------------------------- judge


def _question(q: Any) -> dict[str, Any]:
    return {"id": q.id, "kind": q.kind, "instructions": q.instructions, "options": q.option_ids()}


def _usage(usage: Any) -> dict[str, int] | None:
    """Token counts as Langfuse names them (input, output, total), from whatever the judge keeps."""
    if usage is None:
        return None
    if not isinstance(usage, dict):
        dump = getattr(usage, "model_dump", None)
        if callable(dump):
            usage = dump()
        else:
            usage = {name: getattr(usage, name, None) for names in _TOKEN_FIELDS.values() for name in names}
    out: dict[str, int] = {}
    for key, names in _TOKEN_FIELDS.items():
        for name in names:
            value = usage.get(name)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                out[key] = int(value)
                break
    return out or None


def _cost(judge_name: str, usage: dict[str, int] | None) -> dict[str, float] | None:
    """Cost in USD for the judges we know a price for (see PRICES)."""
    price = PRICES.get(judge_name)
    if not price or not usage or "input" not in usage:
        return None
    spent = {side: usage.get(side, 0) * price[side] / 1_000_000 for side in ("input", "output")}
    return {**spent, "total": spent["input"] + spent["output"]}


class _TracedJudge:
    """A judge whose every `ask` is recorded as a generation named `judge.ask`."""

    def __init__(self, judge: Any) -> None:
        self._judge = judge
        self.name = judge.name

    def __getattr__(self, item: str) -> Any:  # aclose, calibrated, model, ...: straight to the judge
        if item == "_judge":
            raise AttributeError(item)
        return getattr(self._judge, item)

    async def ask(self, state: dict[str, Any], questions: list[Any]) -> dict[str, dict[str, float]]:
        judge, client = self._judge, _client
        if client is None:
            return await judge.ask(state, questions)
        # A question whose text came from Langfuse prompt management links this call to that prompt version.
        refs = [q.payload["prompt"] for q in questions if isinstance(getattr(q, "payload", None), dict)
                and isinstance(q.payload.get("prompt"), dict)]
        linked = next((p for p in map(prompt_client, refs) if p is not None), None)
        extra: dict[str, Any] = {"prompt": linked} if linked is not None else {}
        metadata: dict[str, Any] = {"judge": self.name, "questions": len(questions)}
        if refs:
            metadata["prompts"] = [f"{r['name']}:{r['version'] or 'local'}" for r in refs]
        span = _Span(lambda: client.start_as_current_observation(
            name="judge.ask", as_type="generation", model=str(getattr(judge, "model", judge.name)),
            input={"state": state, "questions": [_question(q) for q in questions]},
            metadata=metadata, **extra))
        with span:
            out = await judge.ask(state, questions)
            usage = _try(lambda: _usage(getattr(judge, "last_usage", None)))
            span.done(output=out, usage_details=usage, cost_details=_cost(self.name, usage))
            return out


def traced(judge: Any) -> Any:
    """Wrap a judge so that its calls are recorded. Returns the judge itself when tracing is off."""
    if isinstance(judge, _TracedJudge) or not enabled():
        return judge
    return _TracedJudge(judge)
