"""Tracing is invisible when off, records the right things when on, and never breaks the app.

No test here talks to the network. Most use a small fake in place of the Langfuse client. The last
one runs the real SDK with its spans kept in memory and its HTTP calls answered locally.
"""

import asyncio
import json
import os
import subprocess
import sys
import uuid
from contextlib import contextmanager
from pathlib import Path

import pytest
from pydantic import BaseModel

from encore import tracing
from encore.judge import PoolConfig, StubJudge, decide
from encore.schema import Option, Question

ROOT = Path(__file__).resolve().parents[1]
KEYS = ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_BASE_URL", "LANGFUSE_HOST", "LANGFUSE_TRACING_ENABLED")
PROCESS = Question(id="process", kind="choice", instructions="Which process is this?", options=[Option(id="a"), Option(id="b")])
STATE = {"open_email": {"subject": "Statement March"}, "actions_in_the_last_minute": ["Clicked Inbox"]}


@pytest.fixture(autouse=True)
def tracing_off(monkeypatch):
    """Every test starts with no keys and no client, whatever the developer's shell has set."""
    for key in KEYS:
        monkeypatch.delenv(key, raising=False)
    tracing.set_client(None)
    yield
    tracing.set_client(None)


class Jev:
    """A judge that looks like the Jev one: a model name, token counts after each call, extras."""

    name = "jev"
    model = "jev-latest"
    calibrated = True

    def __init__(self, usage=None):
        self.usage, self.closed = usage, False

    async def ask(self, state, questions):
        await asyncio.sleep(0)  # a real judge waits for the network here
        self.last_usage = self.usage
        return {q.id: {i: 1.0 / len(q.option_ids()) for i in q.option_ids()} for q in questions}

    async def aclose(self):
        self.closed = True


class FakeObservation:
    def __init__(self, client, parent, trace, fields):
        self.client, self.parent, self.trace, self.fields = client, parent, trace, dict(fields)
        self.children, self.scores, self.trace_scores, self.ended = [], [], [], False

    def update(self, **fields):
        self.fields.update(fields)

    def score(self, **score):
        self.scores.append(score)

    def score_trace(self, **score):
        self.trace_scores.append(score)

    def start_as_current_observation(self, **fields):
        return self.client.open(self, fields)


class FakeLangfuse:
    """Stands in for the Langfuse client and for `propagate_attributes`: keeps what would be sent."""

    def __init__(self):
        self.roots, self.current, self.attributes, self.flushed = [], [], {}, 0

    def start_as_current_observation(self, **fields):
        return self.open(self.current[-1] if self.current else None, fields)

    @contextmanager
    def open(self, parent, fields):
        obs = FakeObservation(self, parent, dict(self.attributes), fields)
        (parent.children if parent else self.roots).append(obs)
        self.current.append(obs)
        try:
            yield obs
        finally:
            self.current.pop()
            obs.ended = True

    @contextmanager
    def propagate_attributes(self, **attributes):
        before, self.attributes = self.attributes, {**self.attributes, **attributes}
        try:
            yield
        finally:
            self.attributes = before

    def flush(self):
        self.flushed += 1


@pytest.fixture
def fake():
    client = FakeLangfuse()
    tracing.set_client(client, client.propagate_attributes)
    return client


# ------------------------------------------------------------------------- off


async def test_without_keys_everything_is_a_no_op():
    judge = StubJudge()
    assert tracing.enabled() is False
    assert tracing.traced(judge) is judge
    with tracing.moment("desk.moment", session="case-1", input=STATE, metadata={"judge": "stub"}, tags=["stub"]) as m:
        decisions = await decide(tracing.traced(judge), STATE, [PROCESS], PoolConfig())
        m.done(output={"outcome": "quiet"}, scores={"p_process": 0.4, "offered": False, "outcome": "quiet"})
    with tracing.moment("desk.handover", session="case-1") as run:
        with run.step("enter_rows", input={"rows": 3}) as s:
            s.done(output={"status": "Row added"})
        run.done(output={}, scores={"completed": True, "actions": 51}, level="ERROR", status_message="Stopped")
    with tracing.moment("desk.moment"):
        pass  # done() is optional
    tracing.flush()
    assert decisions["process"].top in ("a", "b")


def test_an_exception_passes_through_when_off():
    with pytest.raises(ValueError):
        with tracing.moment("desk.moment"):
            raise ValueError("boom")


def test_the_switch_turns_tracing_off_even_with_keys(monkeypatch):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-test")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-test")
    monkeypatch.setenv("LANGFUSE_TRACING_ENABLED", "false")
    assert tracing.enabled() is False


def test_keys_without_the_package_stay_off_and_say_so_once(monkeypatch, capsys):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-test")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-test")
    monkeypatch.setitem(sys.modules, "langfuse", None)  # makes `import langfuse` fail
    judge = StubJudge()
    assert tracing.enabled() is False and tracing.enabled() is False
    assert tracing.traced(judge) is judge
    with tracing.moment("desk.moment") as m:
        m.done(output={})
    assert capsys.readouterr().err.count("[tracing]") == 1


def test_nothing_is_imported_from_langfuse_while_off():
    code = (
        "import sys\n"
        "from encore import tracing\n"
        "assert not tracing.enabled()\n"
        "with tracing.moment('desk.moment', session='c') as m:\n"
        "    with m.step('s') as s:\n"
        "        s.done(output={})\n"
        "    m.done(scores={'x': 1})\n"
        "tracing.flush()\n"
        "print(sorted(name for name in sys.modules if name.split('.')[0] in ('langfuse', 'opentelemetry')))\n"
    )
    env = {key: value for key, value in os.environ.items() if key not in KEYS}
    result = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "[]"


# -------------------------------------------------------------------------- on


async def test_a_moment_records_the_judge_call_under_it(fake):
    raw = Jev(usage={"input_tokens": 2_000_000, "output_tokens": 500})
    judge = tracing.traced(raw)
    assert tracing.enabled() is True and judge is not raw

    with tracing.moment("desk.moment", session="case-7", input=STATE, metadata={"judge": "jev"}, tags=["jev", "desk"]) as m:
        decisions = await decide(judge, STATE, [PROCESS], PoolConfig(order_average=False))
        m.done(output={"outcome": "offer", "reason": "sure of the process"},
               scores={"p_process": 0.93, "offered": True, "outcome": "offer"})

    assert decisions["process"].probabilities == {"a": 0.5, "b": 0.5}
    (root,) = fake.roots
    assert root.fields["name"] == "desk.moment" and root.fields["as_type"] == "span"
    assert root.fields["input"] == STATE and root.fields["metadata"] == {"judge": "jev"}
    assert root.fields["output"] == {"outcome": "offer", "reason": "sure of the process"}
    assert root.trace == {"trace_name": "desk.moment", "session_id": "case-7", "tags": ["jev", "desk"]}
    assert root.ended

    (call,) = root.children  # the judge call is a child of the moment, across the await
    assert call.fields["name"] == "judge.ask" and call.fields["as_type"] == "generation"
    assert call.fields["model"] == "jev-latest"
    assert call.fields["input"] == {"state": STATE, "questions": [
        {"id": "process", "kind": "choice", "instructions": "Which process is this?", "options": ["a", "b"]}]}
    assert call.fields["output"] == {"process": {"a": 0.5, "b": 0.5}}
    assert call.fields["usage_details"] == {"input": 2_000_000, "output": 500}
    assert call.fields["cost_details"] == {"input": pytest.approx(0.084), "output": 0.0, "total": pytest.approx(0.084)}
    assert call.trace["session_id"] == "case-7" and call.ended

    assert root.trace_scores == [  # one of each type, on the trace
        {"name": "p_process", "value": 0.93, "data_type": "NUMERIC"},
        {"name": "offered", "value": 1.0, "data_type": "BOOLEAN"},
        {"name": "outcome", "value": "offer", "data_type": "CATEGORICAL"},
    ]
    assert root.scores == [] and call.scores == [] and call.trace_scores == []


async def test_a_handover_records_its_steps_and_an_error_level(fake):
    with tracing.moment("desk.handover", session="case-7", input={"sop": "statement"}) as run:
        with run.step("enter_rows", input={"rows": 3}) as s:
            await asyncio.sleep(0)
            s.done(output={"status": "Row added"}, scores={"confirmed": True})
        with run.step("reply"):
            pass
        run.done(output={"left": ["reply"]}, scores={"completed": False, "actions": 51},
                 level="ERROR", status_message="Stopped: the Save button is not there")

    (root,) = fake.roots
    assert [child.fields["name"] for child in root.children] == ["enter_rows", "reply"]
    rows, reply = root.children
    assert rows.fields["input"] == {"rows": 3} and rows.fields["output"] == {"status": "Row added"}
    assert rows.scores == [{"name": "confirmed", "value": 1.0, "data_type": "BOOLEAN"}]  # on the step itself
    assert rows.ended and reply.ended and "output" not in reply.fields
    assert root.fields["level"] == "ERROR" and root.fields["status_message"].startswith("Stopped")
    assert root.trace_scores == [{"name": "completed", "value": 0.0, "data_type": "BOOLEAN"},
                                 {"name": "actions", "value": 51.0, "data_type": "NUMERIC"}]
    assert "tags" not in root.trace and root.trace["session_id"] == "case-7"


def test_an_exception_in_the_block_marks_the_moment_and_is_raised_again(fake):
    with pytest.raises(ValueError, match="boom"):
        with tracing.moment("desk.moment", session="case-7") as m:
            m.done(output={"half": "way"})
            raise ValueError("boom")
    (root,) = fake.roots
    assert root.ended and root.fields["level"] == "ERROR" and root.fields["status_message"] == "ValueError: boom"
    assert fake.current == [] and fake.attributes == {}


async def test_a_failing_judge_call_is_marked_and_is_raised_again(fake):
    class Broken(Jev):
        async def ask(self, state, questions):
            raise TimeoutError("no answer")

    with pytest.raises(TimeoutError):
        with tracing.moment("desk.moment"):
            await tracing.traced(Broken()).ask(STATE, [PROCESS])
    call = fake.roots[0].children[0]
    assert call.ended and call.fields["level"] == "ERROR" and "output" not in call.fields


async def test_the_wrapped_judge_keeps_its_name_and_passes_the_rest_through(fake):
    raw = Jev()
    judge = tracing.traced(raw)
    assert judge.name == "jev" and judge.model == "jev-latest" and judge.calibrated is True
    assert tracing.traced(judge) is judge  # wrapping twice changes nothing
    await judge.aclose()
    assert raw.closed
    with pytest.raises(AttributeError):
        judge.no_such_thing

    stub = tracing.traced(StubJudge())  # no model attribute: the judge's name stands in
    await stub.ask(STATE, [PROCESS])
    assert fake.roots[-1].fields["model"] == "stub"


class Counts(BaseModel):
    input_tokens: int | None = None
    output_tokens: int | None = None


class Plain:
    prompt_tokens, completion_tokens, total_tokens = 7, 3, 10


@pytest.mark.parametrize("usage, expected", [
    (None, None),
    ({}, None),
    ({"input_tokens": 120, "output_tokens": 12}, {"input": 120, "output": 12}),
    ({"prompt_tokens": 120, "completion_tokens": 12, "total_tokens": 132}, {"input": 120, "output": 12, "total": 132}),
    ({"input_tokens": 120}, {"input": 120}),
    (Counts(input_tokens=120, output_tokens=None), {"input": 120}),
    (Plain(), {"input": 7, "output": 3, "total": 10}),
])
async def test_usage_is_read_in_whatever_shape_the_judge_keeps_it(fake, usage, expected):
    await tracing.traced(Jev(usage=usage)).ask(STATE, [PROCESS])
    fields = fake.roots[0].fields
    assert fields.get("usage_details") == expected
    if expected:
        assert fields["cost_details"]["total"] == pytest.approx(expected["input"] * 0.042 / 1_000_000)
        assert fields["cost_details"]["output"] == 0.0
    else:
        assert "cost_details" not in fields


async def test_only_the_jev_judge_gets_a_cost_from_us(fake):
    class Other(Jev):
        name, model = "openai", "gpt-6-luna"

    await tracing.traced(Other(usage={"input_tokens": 120, "output_tokens": 12})).ask(STATE, [PROCESS])
    fields = fake.roots[0].fields
    assert fields["model"] == "gpt-6-luna" and fields["usage_details"] == {"input": 120, "output": 12}
    assert "cost_details" not in fields


def test_scores_of_other_kinds_are_left_out(fake):
    with tracing.moment("desk.moment") as m:
        m.done(scores={"none": None, "nan": float("nan"), "empty": "", "list": [1], "count": 3})
    assert fake.roots[0].trace_scores == [{"name": "count", "value": 3.0, "data_type": "NUMERIC"}]


def test_flush_reaches_the_client(fake):
    tracing.flush()
    assert fake.flushed == 1


# ------------------------------------------------------------ the SDK misbehaves


class Exploding:
    """A client on which every call raises."""

    def start_as_current_observation(self, **fields):
        raise RuntimeError("sdk down")

    def propagate_attributes(self, **attributes):
        raise RuntimeError("sdk down")

    def flush(self):
        raise RuntimeError("sdk down")


async def test_an_sdk_that_raises_on_every_call_does_not_reach_the_app(capsys):
    client = Exploding()
    tracing.set_client(client, client.propagate_attributes)
    judge = tracing.traced(Jev())
    with tracing.moment("desk.moment", session="case-7", input=STATE, tags=["jev"]) as m:
        answer = await judge.ask(STATE, [PROCESS])
        with m.step("enter_rows") as s:
            s.done(output={})
        m.done(output={"outcome": "offer"}, scores={"p_process": 0.9, "offered": True, "outcome": "offer"})
    tracing.flush()
    assert answer == {"process": {"a": 0.5, "b": 0.5}}
    assert capsys.readouterr().err.count("[tracing]") == 1  # said once, then silent


async def test_an_observation_that_raises_later_does_not_reach_the_app(fake, capsys, monkeypatch):
    def explode(self, **_):
        raise RuntimeError("sdk down")

    for method in ("update", "score", "score_trace", "start_as_current_observation"):
        monkeypatch.setattr(FakeObservation, method, explode)
    with tracing.moment("desk.moment") as m:
        with m.step("enter_rows") as s:
            s.done(output={}, scores={"ok": True})
        answer = await tracing.traced(Jev(usage={"input_tokens": 5})).ask(STATE, [PROCESS])
        m.done(output={"outcome": "offer"}, scores={"p_process": 0.9, "offered": True, "outcome": "offer"})
    with pytest.raises(KeyError):  # the app's own exception still comes through unchanged
        with tracing.moment("desk.moment"):
            raise KeyError("mine")
    assert answer == {"process": {"a": 0.5, "b": 0.5}}
    assert all(root.ended for root in fake.roots)
    assert capsys.readouterr().err.count("[tracing]") == 1


async def test_a_judge_whose_usage_cannot_be_read_still_answers(fake):
    class Odd(Jev):
        @property
        def last_usage(self):
            raise RuntimeError("no usage today")

        @last_usage.setter
        def last_usage(self, value):
            pass

    answer = await tracing.traced(Odd()).ask(STATE, [PROCESS])
    assert answer == {"process": {"a": 0.5, "b": 0.5}}
    assert "usage_details" not in fake.roots[0].fields and fake.roots[0].ended


# ------------------------------------------------------------------ the real SDK


async def test_the_real_sdk_takes_our_calls():
    """The same flow through langfuse itself. Spans stay in memory; the score request is answered here."""
    langfuse = pytest.importorskip("langfuse")
    import httpx
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    posted = []

    def answer(request: httpx.Request) -> httpx.Response:
        posted.append((request.url.path, json.loads(request.content)))
        return httpx.Response(202, json={"message": "Accepted"})

    exporter = InMemorySpanExporter()
    public_key = f"pk-lf-test-{uuid.uuid4().hex[:8]}"
    client = langfuse.Langfuse(
        public_key=public_key, secret_key="sk-lf-test", base_url="http://127.0.0.1:9",  # nothing listens there
        span_exporter=exporter, tracer_provider=TracerProvider(),  # our own provider: the global one stays untouched
        httpx_client=httpx.Client(transport=httpx.MockTransport(answer)))
    tracing.set_client(client, langfuse.propagate_attributes)
    try:
        judge = tracing.traced(Jev(usage=Counts(input_tokens=1000, output_tokens=12)))
        with tracing.moment("desk.moment", session="case-7", input=STATE, metadata={"judge": "jev"}, tags=["jev", "desk"]) as m:
            # two calls side by side, as tasks: both must still land under the moment
            await asyncio.gather(decide(judge, STATE, [PROCESS], PoolConfig()),
                                 decide(judge, STATE, [PROCESS], PoolConfig(order_average=False)))
            m.done(output={"outcome": "offer"}, scores={"p_process": 0.93, "offered": True, "outcome": "offer"})
        with tracing.moment("desk.handover", session="case-7") as run:
            with run.step("enter_rows", input={"rows": 3}) as s:
                s.done(output={"status": "Row added"}, scores={"confirmed": True})
            run.done(scores={"completed": False}, level="ERROR", status_message="Stopped")
        with pytest.raises(ValueError):
            with tracing.moment("desk.moment", session="case-7"):
                raise ValueError("boom")
        tracing.flush()
    finally:
        tracing.set_client(None)
        client.shutdown()
        try:  # forget this client, so that a later get_client() does not find it
            from langfuse._client.resource_manager import LangfuseResourceManager

            LangfuseResourceManager._instances.pop(public_key, None)
        except Exception:
            pass

    spans = exporter.get_finished_spans()
    by_id = {span.context.span_id: span for span in spans}
    parent = lambda span: by_id[span.parent.span_id].name if span.parent else None  # noqa: E731
    assert sorted((span.name, parent(span)) for span in spans) == [
        ("desk.handover", None), ("desk.moment", None), ("desk.moment", None),
        ("enter_rows", "desk.handover"), ("judge.ask", "desk.moment"), ("judge.ask", "desk.moment")]
    assert all(span.attributes["session.id"] == "case-7" for span in spans)

    moment = next(span for span in spans if span.name == "desk.moment" and "langfuse.observation.output" in span.attributes)
    assert json.loads(moment.attributes["langfuse.observation.input"]) == STATE
    assert json.loads(moment.attributes["langfuse.observation.output"]) == {"outcome": "offer"}
    assert moment.attributes["langfuse.trace.name"] == "desk.moment"
    assert tuple(moment.attributes["langfuse.trace.tags"]) == ("jev", "desk")
    assert json.loads(moment.attributes["langfuse.observation.metadata.judge"]) == "jev"

    calls = [span for span in spans if span.name == "judge.ask"]
    assert {span.context.trace_id for span in calls} == {moment.context.trace_id}
    for call in calls:
        assert call.attributes["langfuse.observation.type"] == "generation"
        assert call.attributes["langfuse.observation.model.name"] == "jev-latest"
        assert json.loads(call.attributes["langfuse.observation.usage_details"]) == {"input": 1000, "output": 12}
        assert json.loads(call.attributes["langfuse.observation.cost_details"]) == pytest.approx(
            {"input": 0.000042, "output": 0.0, "total": 0.000042})
        assert json.loads(call.attributes["langfuse.observation.input"])["state"] == STATE
        assert set(json.loads(call.attributes["langfuse.observation.output"])) >= {"process"}

    failed = [span for span in spans if span.attributes.get("langfuse.observation.level") == "ERROR"]
    assert sorted(span.attributes["langfuse.observation.status_message"] for span in failed) == ["Stopped", "ValueError: boom"]

    assert {path for path, _ in posted} == {"/api/public/scores"}
    scores = {score["name"]: score for _, batch in posted for score in batch}
    trace_id = format(moment.context.trace_id, "032x")
    assert (scores["p_process"]["value"], scores["p_process"]["dataType"], scores["p_process"]["traceId"]) == (0.93, "NUMERIC", trace_id)
    assert (scores["offered"]["value"], scores["offered"]["dataType"]) == (1.0, "BOOLEAN")
    assert (scores["outcome"]["value"], scores["outcome"]["dataType"]) == ("offer", "CATEGORICAL")
    assert "observationId" not in scores["p_process"]  # a moment's scores are on the trace
    step = next(span for span in spans if span.name == "enter_rows")
    assert scores["confirmed"]["observationId"] == format(step.context.span_id, "016x")  # a step's scores are on the step
    assert (scores["completed"]["value"], scores["completed"]["dataType"]) == (0.0, "BOOLEAN")
