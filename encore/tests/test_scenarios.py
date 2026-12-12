"""The matcher on the teammate's scenarios (encore/scenarios.py). Skipped when her data is not there."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from encore import scenarios, tracing
from encore import sop as sops

if not (scenarios.DATA / "manifest.json").exists():
    pytest.skip("data/synthetic_data is missing", allow_module_level=True)

ROOT = Path(__file__).resolve().parents[1]
HER_TWO = {"vendor_invoice_processing", "customer_refund_request"}


@pytest.fixture(autouse=True)
def tracing_off(monkeypatch):
    """No test here sends anything, whatever keys the developer's shell has."""
    monkeypatch.setenv("LANGFUSE_TRACING_ENABLED", "false")
    tracing.set_client(None)
    yield
    tracing.set_client(None)


def pdf(name: str) -> dict:
    return scenarios.read_pdf(scenarios.DATA / name / "attachment.pdf")


def files_outside_out() -> dict[str, tuple[int, int]]:
    """Every file of the project and of her data with size and time, without out/ and tool caches."""
    found = {}
    for top in (ROOT, scenarios.DATA.parent):
        for folder, names, files in os.walk(top):
            names[:] = [n for n in names if n not in {"out", ".venv", "__pycache__", ".pytest_cache", ".git"}]
            for name in files:
                stat = os.stat(os.path.join(folder, name))
                found[os.path.join(folder, name)] = (stat.st_size, stat.st_mtime_ns)
    return found


# ------------------------------------------------------------------ PDF text


def test_a_clean_statement_gives_its_table_and_total():
    got = pdf("scenario_01")  # the notes promise 15 policy rows with premiums, rates, amounts and totals
    assert got["error"] is None
    assert got["columns"] == ["Policy Number", "Policyholder Name", "Premium", "Commission Rate", "Commission Amount"]
    assert len(got["rows"]) == 15 and got["rows"][0] == ["LM-80421761", "Avery Mitchell", "$1,280.00", "12%", "$153.60"]
    assert "Monthly commission statement" in got["title_lines"]
    assert got["total_line"] == "TOTAL  $19,613.20  $2,442.69"


def test_the_invoice_and_the_receipt_carry_the_numbers_the_notes_name():
    invoice, receipt = pdf("scenario_02"), pdf("scenario_03")
    text = "\n".join(invoice["title_lines"])
    assert "INV-88213" in text and "PO-55210" in text
    assert invoice["columns"] == ["SKU", "Description", "Qty", "Unit price", "Amount"] and len(invoice["rows"]) == 5
    assert invoice["total_line"] == "TOTAL DUE  $2,495.36"
    # The receipt has labels with values and no real table: the lines are kept as they are.
    assert receipt["columns"] == [] and receipt["rows"] == []
    assert "Order number  #58291" in receipt["title_lines"] and "TOTAL PAID  $86.39" in receipt["title_lines"]


def test_a_rough_layout_and_a_spreadsheet_print_still_give_clean_rows():
    rough, sheet = pdf("scenario_05"), pdf("scenario_07")
    # Cells set at uneven heights on a tilted page still fall into their rows.
    assert rough["columns"] == ["Policy #", "Name", "Premium", "Rate", "Commission $"]
    assert len(rough["rows"]) == 8 and all(len(row) == 5 for row in rough["rows"])
    assert rough["rows"][-1] == ["STM-61518", "Colin Ross", "$755.00", "10%", "$75.50"]
    # Row numbers and column letters of the spreadsheet frame are not data.
    assert sheet["columns"] == ["Policy ID", "Insured name", "Premium USD", "Rate %", "Commission USD"]
    assert sheet["rows"][0] == ["NG-26-03017", "Elena Fischer", "1,260.00", "13%", "163.80"] and len(sheet["rows"]) == 9
    assert sheet["total_line"] == "TOTAL  12,467.69  1,453.76" and "A  B  C  D  E" not in sheet["title_lines"]


def test_the_brochure_and_the_renewal_notice_have_text_and_no_table():
    brochure, notice = pdf("scenario_08"), pdf("scenario_09")
    assert brochure["columns"] == [] and "PARTNER REWARDS" in brochure["lines"]
    assert not any(char.isdigit() for char in "".join(brochure["lines"]))  # no figures at all, as the notes say
    assert notice["columns"] == [] and "Policy number  LM-HO-72815490" in notice["lines"]
    assert "$1,486.00" in notice["lines"]


def test_a_file_that_is_not_a_pdf_is_reported_and_does_not_raise(tmp_path):
    broken = tmp_path / "attachment.pdf"
    broken.write_bytes(b"%PDF-1.4\nnothing useful here")
    got = scenarios.read_pdf(broken)
    assert got["error"] and got["lines"] == [] and got["columns"] == []


# ----------------------------------------------------------- state and options


def test_all_eleven_scenarios_load_into_a_state_with_an_open_email():
    loaded = scenarios.load_scenarios()
    manifest = json.loads((scenarios.DATA / "manifest.json").read_text())
    assert [sc["id"] for sc in loaded] == [e["scenario_id"] for e in manifest] == [f"scenario_{n:02d}" for n in range(1, 12)]
    for sc in loaded:
        email = sc["state"]["open_email"]
        assert email["from"] and email["subject"] and email["body"], sc["id"]
        assert sc["state"]["tool_in_front"] == "mail" and sc["pdf_error"] is None
        actions = sc["state"]["actions_in_the_last_minute"]
        assert actions[0].startswith(f"Clicked {email['from']}")
        if sc["id"] in ("scenario_06", "scenario_10", "scenario_11"):  # figures in the body, or nothing attached
            assert "open_attachment" not in sc["state"] and email["attachments"] == [] and len(actions) == 1
        else:
            assert sc["state"]["open_attachment"]["kind"] == "pdf" and actions[1] == "Clicked Open attachment.pdf"
    assert "HI-407183" in loaded[5]["state"]["open_email"]["body"]
    assert {sc["expected"] for sc in loaded} == {"commission_reconciliation", "none"} | HER_TWO
    assert loaded[10]["tier"] == "ambiguous" and loaded[8]["tier"] == "none"  # scenario_09 changed, 11 is new


def test_her_two_processes_join_the_options_and_ours_are_unchanged():
    ours = sops.corpus("finance")
    on_disk = [sops.Sop.model_validate_json(p.read_text()) for p in sorted(sops.CORPUS.glob("*.json"))]
    got = scenarios.options()
    assert got[:len(ours)] == ours and list(ours) == on_disk and len(on_disk) == 6  # nothing copied into our corpus
    extra = {s.id: s for s in got[len(ours):]}
    assert set(extra) == HER_TWO  # her reconciliation process is our commission_reconciliation, not a third option
    hers = json.loads((scenarios.DATA.parent / scenarios.HER_CORPUS / "vendor_invoice_processing.json").read_text())
    vendor = extra["vendor_invoice_processing"]
    assert vendor.when.startswith(hers["trigger"]) and all(line in vendor.when for line in hers["not_this_when"])
    assert vendor.title == hers["title"] and vendor.cues
    assert vendor.runs == extra["customer_refund_request"].runs == 10  # the median of 4, 7, 9, 12, 21, 46
    question = scenarios.matcher.q_process(got)
    assert [o.id for o in question.options] == [s.id for s in ours] + sorted(HER_TWO)


# --------------------------------------------------------------------- judging


async def test_the_keyword_baseline_gives_eleven_scored_rows_and_writes_nothing_outside_out():
    before = files_outside_out()
    result = await scenarios.run("stub")
    assert files_outside_out() == before
    assert result["judge"] == "stub" and result["total"] == len(result["rows"]) == 11
    assert result["mode"] == "live" and result["her_steps"] == "none"
    assert set(result["totals"]) == {"verdict", "live_none", "live_minimal"}
    for name, t in result["totals"].items():
        errors = sum(t[e] for e in ("wrong_offer", "wrong_ask", "asked", "missed"))
        assert t["right"] + errors == 11 and t["right"] == sum(r["modes"][name]["right"] for r in result["rows"])
        low, high = t["wilson95"]
        assert low <= t["right"] / 11 <= high
    for row in result["rows"]:
        assert 0.0 <= row["p_top"] <= 1.0 and 0.0 <= row["p_working"] <= 1.0
        assert row["outcome"] in ("offer", "ask", "quiet") and isinstance(row["right"], bool)
        assert row["outcome"] == row["modes"]["live_none"]["outcome"]  # the headline is the live path
        verdict, live = row["modes"]["verdict"], row["modes"]["live_none"]
        assert verdict["outcome"] in ("offer", "quiet")  # the verdict alone never asks
        if verdict["outcome"] == "quiet":
            assert live["outcome"] == "quiet" and live["reason"] == verdict["reason"]  # settle only ever downgrades
        if row["expected"] == "none":
            assert row["p_expected"] is None and row["right"] == (row["outcome"] == "quiet")
            assert verdict["right"] == (verdict["outcome"] != "offer")
        else:
            assert row["right"] == (row["offered"] == row["expected"])
    assert "scenario_11" in scenarios.format_table(result) and "Wilson 95%" in scenarios.format_table(result)


async def test_the_verdict_mode_keeps_the_old_score():
    result = await scenarios.run("stub", mode="verdict")
    for row in result["rows"]:
        assert row["outcome"] == row["modes"]["verdict"]["outcome"] and row["right"] == row["modes"]["verdict"]["right"]
    assert result["right"] == result["totals"]["verdict"]["right"]


def decisions(top: str, working: float = 1.0) -> dict:
    from encore.schema import Decision

    return {"process": Decision(question_id="process", probabilities={top: 1.0}, top=top, p_top=1.0, margin=1.0),
            "working": Decision(question_id="working", probabilities={"yes": working, "no": 1 - working},
                                top="yes" if working >= 0.5 else "no", p_top=max(working, 1 - working), margin=1.0)}


async def test_the_live_path_stops_what_the_verdict_alone_would_offer():
    from encore.judge import PoolConfig
    from encore.policy import Thresholds

    loaded = {sc["id"]: sc for sc in scenarios.load_scenarios()}
    th, judge = Thresholds(), None  # no column questions are asked in these three moments

    async def live(scenario: str, top: str, her_steps: str):
        sc = loaded[scenario]
        corpus = {s.id: s for s in scenarios.options(her_steps=her_steps)}
        return await scenarios.live_moment(judge, sc["state"], sc["context"], sc["state"]["actions_in_the_last_minute"],
                                           decisions(top), PoolConfig(), th, corpus, {})

    # Her vendor invoice as her files give it has no plan: recognised, but not worth a card.
    match, pending = await live("scenario_02", "vendor_invoice_processing", "none")
    assert (match.outcome, match.reason, pending["left"]) == ("quiet", "too_little_left", 0)
    # With our minimal stand-in steps (one action per sentence, the open email done) it is offered.
    match, pending = await live("scenario_02", "vendor_invoice_processing", "minimal")
    assert (match.outcome, match.reason) == ("offer", "matched") and pending["left"] == 7
    # Figures in the body and no attachment: read from the body (ENCORE_BODY_TABLE, on by default).
    assert loaded["scenario_06"]["context"]["mail"]["attachment"]["kind"] == "email_body"
    os.environ["ENCORE_BODY_TABLE"] = "0"
    try:  # switched off, the body is not read and our reconciliation still needs an attachment
        sc6 = next(sc for sc in scenarios.load_scenarios() if sc["id"] == "scenario_06")
        loaded["scenario_06"] = sc6
        match, _ = await live("scenario_06", "commission_reconciliation", "none")
        assert (match.outcome, match.reason) == ("quiet", "attachment_not_open")
    finally:
        del os.environ["ENCORE_BODY_TABLE"]
    assert scenarios.sops.by_id.__module__ == "encore.sop"  # the lookup is restored afterwards


def test_minimal_steps_are_marked_and_only_used_when_asked():
    plain = {s.id: s for s in scenarios.options()}
    minimal = {s.id: s for s in scenarios.options(her_steps="minimal")}
    assert all(not plain[i].steps for i in HER_TWO)
    assert all(minimal[i].steps and all(st.id.startswith("her_") for st in minimal[i].steps) for i in HER_TWO)
    assert minimal["vendor_invoice_processing"].needs_attachment and not minimal["customer_refund_request"].needs_attachment
    assert scenarios.matcher.q_process(tuple(plain.values())) == scenarios.matcher.q_process(tuple(minimal.values()))


def test_the_fitted_file_follows_the_working_wording(monkeypatch):
    monkeypatch.setenv("ENCORE_WORKING_WORDING", "v1")
    assert scenarios.fitted_file("openai").name == "fitted_desk_openai_v1.json"
    assert scenarios.load_fitted("openai")[2].gate == json.loads(
        (ROOT / "eval/fitted_desk_openai_v1.json").read_text())["thresholds"]["gate"]
    assert scenarios.fitted_file("stub").name == "fitted_desk_stub.json"  # no per-wording file: the shared one
    monkeypatch.delenv("ENCORE_WORKING_WORDING")
    assert scenarios.fitted_file("openai").name == "fitted_desk_openai_v5.json"


def test_the_wilson_interval():
    low, high = scenarios.wilson(7, 11)
    assert abs(low - 0.354) < 0.001 and abs(high - 0.848) < 0.001
    assert scenarios.wilson(11, 11)[1] == 1.0 and scenarios.wilson(0, 0) == (0.0, 1.0)


async def test_every_scenario_is_one_trace_with_its_scores():
    from tests.test_tracing import FakeLangfuse

    client = FakeLangfuse()
    tracing.set_client(client, client.propagate_attributes)
    result = await scenarios.run("stub")
    assert len(client.roots) == 11 and client.flushed == 1
    first = client.roots[0]
    assert first.fields["name"] == "scenario" and first.fields["input"]["open_email"]["subject"]
    assert first.trace["session_id"] == "scenarios" and first.trace["tags"] == ["stub", "scenarios"]
    scores = {s["name"]: s["value"] for s in first.trace_scores}
    assert scores == {"correct": float(result["rows"][0]["right"]), "expected": "commission_reconciliation",
                      "p_working": result["rows"][0]["p_working"]}
    # The judge calls sit under the moment: the process question, then the column questions if offered,
    # then a second look at the columns the judge was sure of (matcher.second_look_questions).
    names = [child.fields["name"] for child in first.children]
    offered = result["rows"][0]["modes"]["verdict"]["outcome"] == "offer"
    assert set(names) == {"judge.ask"} and (len(names) in (2, 3) if offered else len(names) == 1)


async def test_an_unreadable_pdf_is_named_in_the_row_and_the_run_goes_on(tmp_path):
    data = tmp_path / "synthetic_data"
    shutil.copytree(scenarios.DATA, data)
    (data / "scenario_04" / "attachment.pdf").write_bytes(b"%PDF-1.4\nnothing useful here")
    result = await scenarios.run("stub", data)
    row = result["rows"][3]
    assert result["total"] == 11 and row["id"] == "scenario_04" and row["pdf_error"]
    assert "scenario_04: the PDF could not be read" in scenarios.format_table(result)
    assert [r["pdf_error"] for r in result["rows"] if r["id"] != "scenario_04"] == [None] * 10


def test_a_statement_pasted_into_the_body_is_read_as_a_table():
    body = ("Figures below.\n\nPolicy ID | Holder | Premium | Commission\nA-1 | Ann Lee | $100.00 | $10.00\n"
            "A-2 | Bo Kim | $200.00 | $20.00\nA-3 | Cy Ito | $300.00 | $30.00\nTotal commission: $60.00")
    table = scenarios.body_table(body)
    assert table["columns"] == ["Policy ID", "Holder", "Premium", "Commission"] and len(table["rows"]) == 3
    assert table["total_line"] == "Total commission: $60.00"
    assert scenarios.body_table("Hello, see you on Monday.") is None


def test_a_month_without_a_year_takes_the_year_of_the_email(monkeypatch):
    assert sops.month_without_year(["the November figures"], "2026-12-10T14:30:00-05:00") == "2026-11"
    assert sops.month_without_year(["the December figures"], "2027-01-03T09:00:00") == "2026-12"
    assert sops.month_without_year(["you may find it below"], "2026-12-10") is None
    assert sops.month_without_year(["the November figures"], "") is None
    context = {"mail": {"email": {"subject": "November amounts", "received": "2026-12-10T14:30:00"}}}
    monkeypatch.setenv("ENCORE_MONTH_FROM_DATE", "0")
    assert "month" not in sops.base_values(context)
    monkeypatch.delenv("ENCORE_MONTH_FROM_DATE")
    assert sops.base_values(context)["month"] == "2026-11"  # on by default


def test_an_optional_value_the_file_lacks_is_left_empty_unless_switched_off(monkeypatch):
    from encore import matcher
    from encore.policy import Thresholds
    from encore.schema import Decision

    sop = sops.by_id("commission_reconciliation")
    th = Thresholds(gate=0.9, include=0.9)
    sure = {"policy_no": "Policy ID", "premium": "Premium", "commission": "Commission"}
    decisions = {f"{matcher.COL}{sop.id}:{f}": Decision(question_id=f, probabilities={c: 0.99}, top=c, p_top=0.99, margin=0.98)
                 for f, c in sure.items()}
    decisions[f"{matcher.COL}{sop.id}:agent"] = Decision(question_id="agent", probabilities={matcher.ABSENT: 0.99},
                                                         top=matcher.ABSENT, p_top=0.99, margin=0.98)
    match = matcher.Match(outcome="offer", reason="matched", sop_id=sop.id)
    monkeypatch.setenv("ENCORE_OPTIONAL_ABSENT", "0")
    assert matcher.column_verdict(match, sop, decisions, th).outcome == "ask"
    monkeypatch.delenv("ENCORE_OPTIONAL_ABSENT")
    got = matcher.column_verdict(match, sop, decisions, th)
    assert got.outcome == "offer" and "agent" not in got.mapping
    rows = sops.rows_from({"columns": ["Policy ID", "Premium", "Commission"], "rows": [["A-1", "$100.00", "$10.00"]]},
                          got.mapping, sop.row_fields)
    assert rows[0]["agent"] == ""
