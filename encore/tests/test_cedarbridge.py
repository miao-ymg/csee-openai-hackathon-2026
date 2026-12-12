"""The companion on the team's Cedarbridge ERP: page reader, matching, and a handover with read-back."""

import asyncio

from encore import matcher
from encore.cedarbridge import (CedarbridgeBridge, CedarbridgeCompanion, body_table, judge_moment, kind_of,
                                single_policy_notice, work_context)
from encore.judge import PoolConfig, StubJudge
from encore.policy import Thresholds

TH = Thresholds(gate=0.6, include=0.9, exclude=0.3)  # the stub's fitted desk settings
COLS = PoolConfig(a=3.0, b=0.5)


class SureJudge:
    """Fixed answers: the commission process is under way and clear. Exercises the loop, not a model."""

    name = "scripted"

    async def ask(self, state, questions):
        out = {}
        for q in questions:
            base = q.id.removesuffix("::rev")
            if base == matcher.WORKING:
                out[q.id] = {"yes": 0.95, "no": 0.05}
            elif base == matcher.PROCESS:
                out[q.id] = {i: 0.95 if i == "commission_reconciliation" else 0.05 / (len(q.options) - 1)
                             for i in q.option_ids()}
            else:
                out[q.id] = {i: 1 / len(q.options) for i in q.option_ids()}
        return out


async def until(condition, timeout=30.0):
    for _ in range(int(timeout / 0.05)):
        if condition():
            return
        await asyncio.sleep(0.05)
    raise AssertionError("timed out waiting")


async def read(bridge, memory):
    raw = (await bridge.facts())["context"]
    return work_context(raw, bridge.base_url, memory)


def test_body_table_and_value_kinds():
    table = body_table("Hi\n\nPolicy No. | Name | Commission\nHI-1 | A B | $1.00\nHI-2 | C D | $2.50\nTOTAL $3.50\n")
    assert table["columns"] == ["Policy No.", "Name", "Commission"] and len(table["rows"]) == 2
    assert table["total_line"] == "TOTAL $3.50"
    assert body_table("no table here") is None
    assert kind_of("$1,280.00") == {"money"} and "percent" in kind_of("12%") and kind_of("PP-A716304") == {"id"}
    assert kind_of("Avery Mitchell") == {"name"}


async def test_reader_on_a_pdf_statement_an_inline_table_and_the_statement_page():
    async with CedarbridgeBridge(headless=True) as bridge:
        memory = {}
        page = await bridge.open("/mail/scenario_04")
        ctx = await read(bridge, memory)
        email = ctx["mail"]["email"]
        assert email["subject"].startswith("Agency production and commission summary")
        assert email["from"] and email["attachments"] == ["scenario_04.pdf"]
        assert email["record"]["id"] == "PP-113026-CB" and email["record"]["label"] == "Open reconciliation"
        assert ctx["mail"]["attachment"] is None  # not open until the clerk expands the preview
        await page.locator("details.attachment summary").click()
        att = (await read(bridge, memory))["mail"]["attachment"]
        assert att["columns"] == ["Policy Number", "Policyholder Name", "Premium", "Commission Rate", "Commission Amount"]
        assert len(att["rows"]) == 12 and att["rows"][0][0] == "PP-A716304" and "2,052.53" in att["total_line"]

        await bridge.open("/mail/scenario_06")  # rows in the email body, no attachment
        ctx = await read(bridge, memory)
        att = ctx["mail"]["attachment"]
        assert att["kind"] == "email body" and att["columns"] == ["Policy No.", "Policyholder", "Commission"]
        assert len(att["rows"]) == 5 and "562.75" in att["total_line"]

        await bridge.open("/finance/reconciliation/PP-113026-CB?tab=policy-lines")
        ctx = await read(bridge, memory)
        st = ctx["statement"]
        assert st["id"] == "PP-113026-CB" and st["revision"] == 0 and st["tab"] == "Policy Lines"
        assert st["columns"][0] == "Policy number" and len(st["rows"]) == 12
        assert ctx["mail"]["email"]["id"] == "scenario_04"  # the work item is still the email seen before


async def test_offer_ask_and_quiet_on_the_inbox_with_the_keyword_baseline():
    async with CedarbridgeBridge(headless=True) as bridge:
        outcomes = {}
        for case in ("scenario_04", "scenario_08", "scenario_09", "scenario_10"):
            page = await bridge.open(f"/mail/{case}")
            if await page.locator("details.attachment summary").count():
                await page.locator("details.attachment summary").click()
            ctx = await read(bridge, {})
            outcomes[case] = await judge_moment(StubJudge(), PoolConfig(a=0.0, b=2.0), COLS, TH, ctx, [f"Clicked {case}"])
        assert outcomes["scenario_04"]["outcome"] == "offer" and len(outcomes["scenario_04"]["rows"]) == 12
        assert outcomes["scenario_09"]["outcome"] == "ask" and outcomes["scenario_09"]["reason"] == "single_policy_notice"
        assert outcomes["scenario_08"]["outcome"] == "quiet" and outcomes["scenario_10"]["outcome"] == "quiet"
        assert single_policy_notice({"mail": {"email": {"body": ""}, "attachment": None}}) is None


async def test_tab_hands_over_and_the_saved_statement_is_read_back():
    async with CedarbridgeBridge(headless=True) as bridge:
        companion = CedarbridgeCompanion(bridge, StubJudge(), PoolConfig(a=0.0, b=2.0), TH, COLS, log_path=None, fast=True)
        page = await bridge.open("/mail/scenario_04")
        await page.locator("details.attachment summary").click()
        await until(lambda: companion.mode == "offer")
        assert any(e["label"] == "Check" and "the same" in e["text"] for e in companion.last_ui["evidence"])
        await page.keyboard.press("Tab")
        await until(lambda: companion.mode == "done", 60)
        ended = next(h for h in companion.history if h["kind"] == "run_ended")
        assert ended["problem"] is None, ended
        assert ended["checked"]["revision"] == 1 and ended["checked"]["status"] == "Saved"
        record = next(r for r in bridge.workspace.snapshot()["records"] if r["id"] == "PP-113026-CB")
        assert record["revision"] == 1 and record["sheet"]["total"] == "2,052.53"
        assert record["sheet"]["entries"] == companion.result["rows"]
        assert page.url.endswith("tab=policy-lines") or "/finance/reconciliation/PP-113026-CB" in page.url
        # The agent's own clicks and keys never counted as the clerk's.
        assert not any("Save statement" in line for _, line in companion.actions)


async def test_missing_premium_and_rate_stay_blank_and_the_statement_stays_needs_review():
    async with CedarbridgeBridge(headless=True) as bridge:
        companion = CedarbridgeCompanion(bridge, SureJudge(), PoolConfig(), TH, PoolConfig(a=1.0), log_path=None, fast=True)
        page = await bridge.open("/mail/scenario_06")
        await until(lambda: companion.mode == "offer")
        assert sorted(companion.result["absent"]) == ["premium", "rate"]
        assert all(row[2] == "" and row[3] == "" for row in companion.result["rows"])
        await page.keyboard.press("Tab")
        await until(lambda: companion.mode == "done", 60)
        ended = next(h for h in companion.history if h["kind"] == "run_ended")
        assert ended["problem"] is None, ended
        assert ended["checked"]["status"] == "Needs review"
        record = next(r for r in bridge.workspace.snapshot()["records"] if r["id"] == "HI-2026-10")
        assert record["status"] == "Needs review" and record["sheet"]["total"] == "562.75"


async def test_esc_stops_the_run_where_it_is():
    async with CedarbridgeBridge(headless=True) as bridge:
        companion = CedarbridgeCompanion(bridge, StubJudge(), PoolConfig(a=0.0, b=2.0), TH, COLS, log_path=None, fast=True)
        page = await bridge.open("/mail/scenario_04")
        await page.locator("details.attachment summary").click()
        await until(lambda: companion.mode == "offer")
        await page.keyboard.press("Tab")
        await until(lambda: ": 2 done" in companion.last_progress)  # two rows typed
        await page.keyboard.press("Escape")
        await until(lambda: companion.mode == "done", 30)
        ended = next(h for h in companion.history if h["kind"] == "run_ended")
        assert ended["problem"] == "Stopped when you pressed Esc" and ended["left"]
        assert companion.last_ui["stopped"] and companion.last_ui["meta"].startswith("Stopped, ")
        record = next(r for r in bridge.workspace.snapshot()["records"] if r["id"] == "PP-113026-CB")
        assert record["revision"] == 0  # stopped before Save statement: nothing was saved


async def test_two_close_processes_get_one_question_and_the_answer_brings_the_plan():
    async with CedarbridgeBridge(headless=True) as bridge:
        companion = CedarbridgeCompanion(bridge, StubJudge(), PoolConfig(a=0.0, b=2.0), TH, COLS, log_path=None, fast=True)
        page = await bridge.open("/mail/scenario_11")  # a commission report and an invoice in one email
        await until(lambda: companion.mode == "ask")
        assert companion.result["reason"] == "two_processes"
        assert "commission_reconciliation" in companion.result["processes"]
        await page.keyboard.press(str(companion.result["processes"].index("commission_reconciliation") + 1))
        await until(lambda: companion.mode == "offer")
        assert companion.result["record"] == "HI-2026-11" and len(companion.result["rows"]) == 2
