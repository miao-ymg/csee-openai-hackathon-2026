"""End to end on the finance desk: match the process, show the plan, one approval, every step done."""

import asyncio
import json
from pathlib import Path

from encore import matcher
from encore.browser import Bridge
from encore.handover import DeskCompanion

ROOT = Path(__file__).resolve().parents[1]
RECON = "commission_reconciliation"


class DeskJudge:
    """Fixed answers, so the test exercises the loop and not a model: sure of `sop` once the attachment is open."""

    name = "scripted"

    def __init__(self, sop: str = RECON, unsure_column: str | None = None):
        self.sop, self.unsure_column = sop, unsure_column

    async def ask(self, state, questions):
        seen = bool(state.get("open_attachment"))
        out = {}
        for q in questions:
            base = q.id.removesuffix("::rev")
            if base == matcher.WORKING:
                out[q.id] = {"yes": 0.95 if seen else 0.3, "no": 0.05 if seen else 0.7}
            elif base == matcher.PROCESS:
                ids = q.option_ids()
                out[q.id] = {i: (0.9 if i == self.sop else 0.1 / (len(ids) - 1)) if seen else 1 / len(ids) for i in ids}
            else:  # a column: the header past runs used, unless told to lean towards another one here
                best = max(q.options, key=lambda o: o.prior or 0).id
                if q.payload.get("field") == self.unsure_column:
                    other = sorted(o.id for o in q.options if o.id != best)[0]  # the same one in either listed order
                    rest = 0.2 / max(len(q.options) - 2, 1)
                    out[q.id] = {o.id: 0.2 if o.id == best else 0.6 if o.id == other else rest for o in q.options}
                else:
                    out[q.id] = {o.id: 0.94 if o.id == best else 0.06 / (len(q.options) - 1) for o in q.options}
        return out


async def until(condition, timeout=20.0):
    for _ in range(int(timeout / 0.05)):
        if condition():
            return
        await asyncio.sleep(0.05)
    raise AssertionError("timed out waiting")


def case(case_id):
    data = json.loads((ROOT / f"desk/data/{case_id}.json").read_text())
    email = next(e for e in data["emails"] if e["id"] == data["work_item"]["email_id"])
    return data, email, f"{email['from']} — {email['subject']}"


async def open_desk(bridge, case_id, **judge):
    companion = DeskCompanion(bridge, DeskJudge(**judge), case_id, log_path=None)
    page = await bridge.open(f"/desk/index.html?case={case_id}")
    return companion, page


async def test_vague_email_is_matched_only_once_the_statement_is_open_then_one_tab_does_the_rest():
    data, email, name = case("recon-vague-pdf")
    expected = data["work_item"]["expected"]
    async with Bridge(ROOT, headless=True) as bridge:
        companion, page = await open_desk(bridge, "recon-vague-pdf")
        await page.get_by_role("button", name=name, exact=True).click()
        await until(lambda: any(h["kind"] == "moment" for h in companion.history))
        assert companion.mode == "idle"  # "October documents" could be several processes: no card
        await page.get_by_role("button", name=f"Open {email['attachments'][0]['filename']}", exact=True).click()
        await until(lambda: companion.mode == "offer")

        ui = companion.last_ui
        todo = [s for s in ui["steps"] if s["state"] in ("next", "todo")]
        assert ui["title"] == "Reconcile a carrier's commission statement"
        assert len(todo) == 5 and companion.pending["left"] >= 20  # one approval covers the whole rest
        assert [r["policy_no"] for r in companion.pending["rows"]] == [r["policy_no"] for r in expected["rows"]]
        assert "the same" in next(e["text"] for e in ui["evidence"] if e["label"] == "Check")

        await page.keyboard.press("Tab")
        await until(lambda: companion.mode == "done", timeout=90)
        ended = next(h for h in companion.history if h["kind"] == "run_ended")
        assert ended["problem"] is None and ended["left"] == []
        context = (await bridge.facts())["context"]
        assert [e["file"] for e in context["sheets"]["exports"]] == [expected["csv"]]
        assert context["erp"]["batches"][0]["rows"] == len(expected["rows"])
        assert any(f"Imported {len(expected['rows'])} rows" in line for line in ended["confirmed"])
        assert any(f"Reply sent to {email['from']}" in line for line in ended["confirmed"])
        assert context["mail"]["view"] == "inbox"  # archived


async def test_esc_during_the_run_stops_at_once_and_says_what_is_left():
    data, email, name = case("recon-vague-pdf")
    async with Bridge(ROOT, headless=True) as bridge:
        companion, page = await open_desk(bridge, "recon-vague-pdf")
        await page.get_by_role("button", name=name, exact=True).click()
        await page.get_by_role("button", name=f"Open {email['attachments'][0]['filename']}", exact=True).click()
        await until(lambda: companion.mode == "offer")
        await page.keyboard.press("Tab")
        await until(lambda: companion.mode == "running")
        before = len(data["tracker_rows"])
        for _ in range(400):  # wait until the agent has entered its first row, then stop it
            if (await bridge.facts())["context"]["sheets"]["tracker_rows"] > before:
                break
            await asyncio.sleep(0.05)
        await page.keyboard.press("Escape")
        await until(lambda: companion.mode == "done")
        ended = next(h for h in companion.history if h["kind"] == "run_ended")
        assert "Esc" in ended["problem"] and "Archive the email" in ended["left"]
        context = (await bridge.facts())["context"]
        assert context["erp"]["batches"] == [] and not context["mail"]["email"]["answered"]  # nothing left the desk


async def test_typing_by_hand_withdraws_the_plan():
    data, email, name = case("recon-vague-pdf")
    async with Bridge(ROOT, headless=True) as bridge:
        companion, page = await open_desk(bridge, "recon-vague-pdf")
        await page.get_by_role("button", name=name, exact=True).click()
        await page.get_by_role("button", name=f"Open {email['attachments'][0]['filename']}", exact=True).click()
        await until(lambda: companion.mode == "offer")
        await page.get_by_role("button", name="Sheets", exact=True).click()
        await page.get_by_label("Carrier", exact=True).click()
        await page.keyboard.type("Bright", delay=30)
        await until(lambda: any(h["kind"] == "withdrawn" for h in companion.history), timeout=2)
        assert companion.mode == "idle"


async def test_an_unknown_column_is_asked_about_once_and_the_answer_is_used():
    data, email, name = case("recon-vague-pdf")
    async with Bridge(ROOT, headless=True) as bridge:
        companion, page = await open_desk(bridge, "recon-vague-pdf", unsure_column="commission")
        await page.get_by_role("button", name=name, exact=True).click()
        await page.get_by_role("button", name=f"Open {email['attachments'][0]['filename']}", exact=True).click()
        await until(lambda: companion.mode == "ask")
        assert "commission" in companion.last_ui["meta"]
        key = str(companion.ask_options.index(data["work_item"]["expected"].get("mapping", {}).get("commission", "Comm amt")) + 1)
        await page.keyboard.press(key)
        await until(lambda: companion.mode == "offer")
        assert companion.match.mapping["commission"] == "Comm amt"
