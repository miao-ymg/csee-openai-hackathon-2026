"""End to end on the fixture site: recognise -> offer -> Tab -> prepared -> Enter -> saved -> read back."""

import asyncio
from pathlib import Path

import pytest

from encore.browser import Bridge
from encore.companion import Companion
from encore.policy import Thresholds
from encore.schema import NO, YES

ROOT = Path(__file__).resolve().parents[1]
SITE = "/tests/fixtures/mini_site/index.html"


class ScriptedJudge:
    """Fixed answers, so the test exercises the loop and not a model."""

    name = "scripted"

    def __init__(self, excerpts: dict[str, float] | None = None, same_product: float = 0.95):
        self.excerpts, self.same_product, self.calls = excerpts or {}, same_product, 0

    async def ask(self, state, questions):
        self.calls += 1
        out = {}
        for q in questions:
            if q.kind == "noul":
                p = self.same_product if q.id == "same_product" else self.excerpts.get(q.id, 0.95)
                out[q.id] = {YES: p, NO: 1 - p}
            else:
                ids = sorted(q.option_ids())  # same winner whatever the listed order
                out[q.id] = {i: (0.9 if i == ids[0] else 0.1 / max(len(ids) - 1, 1)) for i in ids}
        return out


def quoted(quotes):
    return " ".join(f"“{q['quote']}”" for q in quotes)


async def until(predicate, timeout=8.0):
    deadline = asyncio.get_event_loop().time() + timeout
    while asyncio.get_event_loop().time() < deadline:
        if predicate():
            return
        await asyncio.sleep(0.05)
    raise AssertionError("condition not reached in time")


@pytest.fixture
async def session():
    bridge = Bridge(ROOT, headless=True)
    await bridge.start()
    made = {}

    async def start(judge=None, thresholds=None):
        companion = Companion(bridge, judge or ScriptedJudge(), "mini", thresholds=thresholds or Thresholds(), log_path=None)
        page = await bridge.open(SITE)
        made["companion"] = companion
        return companion, page

    yield start
    await bridge.stop()


async def test_offer_tab_enter_saves_and_reads_back(session):
    companion, page = await session()
    field = page.locator('[data-encore="short-description"]')
    original = await field.input_value()
    await page.get_by_role("button", name="Reviews").click()
    await until(lambda: companion.mode == "offer")
    quotes = companion.pending["quotes"]
    # Both excerpts of the approved review were chosen and joined back into the customer's wording.
    assert [q["quote"] for q in quotes] == ["I wear it to every class. It is the best hoodie ive ever owned."]

    await page.keyboard.press("Tab")
    await until(lambda: companion.mode == "confirm")
    prepared = await field.input_value()
    assert prepared == f"{original} {quoted(quotes)}"
    assert not any(h["kind"] == "saved" for h in companion.history)  # nothing saved before Enter

    await page.keyboard.press("Enter")
    await until(lambda: companion.mode == "done")
    saved = next(h for h in companion.history if h["kind"] == "saved")
    assert saved["verified"] and saved["saved"] == prepared


async def test_typing_withdraws_the_offer_and_nothing_pops_up(session):
    companion, page = await session()
    await page.get_by_role("button", name="Reviews").click()
    await until(lambda: companion.mode == "offer")
    field = page.locator('[data-encore="short-description"]')
    await field.click()
    await page.keyboard.press("M")
    await until(lambda: any(h["kind"] == "withdrawn" for h in companion.history), timeout=0.25)  # on the first key
    await page.keyboard.type("y own words", delay=20)
    await asyncio.sleep(0.5)
    assert companion.mode == "idle"
    assert (await field.input_value()).endswith("My own words")


async def test_escape_silences_the_case(session):
    companion, page = await session()
    await page.get_by_role("button", name="Reviews").click()
    await until(lambda: companion.mode == "offer")
    await page.keyboard.press("Escape")
    await until(lambda: companion.dismissed)
    judged = len([h for h in companion.history if h["kind"] == "decision"])
    await page.get_by_role("button", name="Reviews").click()
    await asyncio.sleep(0.4)
    assert companion.mode == "idle"
    assert len([h for h in companion.history if h["kind"] == "decision"]) == judged


async def test_close_call_asks_and_the_answer_is_used(session):
    companion, page = await session(judge=ScriptedJudge(excerpts={"unit:197.1": 0.5}))
    await page.get_by_role("button", name="Reviews").click()
    await until(lambda: companion.mode == "ask")
    assert companion.ask_unit["quote"] == "I wear it to every class."
    await page.keyboard.press("2")  # leave that one out
    await until(lambda: companion.mode == "confirm")
    text = await page.locator('[data-encore="short-description"]').input_value()
    assert text.endswith("“It is the best hoodie ive ever owned.”") and "I wear it" not in text


async def test_nothing_worth_quoting_stays_quiet(session):
    companion, page = await session(judge=ScriptedJudge(excerpts={"unit:197.1": 0.05, "unit:197.2": 0.1}))
    await page.get_by_role("button", name="Reviews").click()
    await until(lambda: any(h["kind"] == "decision" and h["checkpoint"] == "reviews_open" for h in companion.history))
    await asyncio.sleep(0.2)
    assert companion.mode == "idle" and companion.history[-1]["reason"] == "no_fit"


async def test_unsure_product_asks_first(session):
    companion, page = await session(judge=ScriptedJudge(same_product=0.5))
    await page.get_by_role("button", name="Reviews").click()
    await until(lambda: companion.mode == "ask_product")
    await page.keyboard.press("1")
    await until(lambda: companion.mode == "offer")


async def test_save_is_refused_without_confirmation(session):
    companion, page = await session()
    with pytest.raises(PermissionError):
        await companion.executor.commit("mini", "anything")
