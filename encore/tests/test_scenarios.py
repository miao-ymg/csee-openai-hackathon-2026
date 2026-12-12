"""The matcher on the teammate's ten scenarios (encore/scenarios.py). Skipped when her data is not there."""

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


def test_all_ten_scenarios_load_into_a_state_with_an_open_email():
    loaded = scenarios.load_scenarios()
    assert [sc["id"] for sc in loaded] == [f"scenario_{n:02d}" for n in range(1, 11)]
    for sc in loaded:
        email = sc["state"]["open_email"]
        assert email["from"] and email["subject"] and email["body"], sc["id"]
        assert sc["state"]["tool_in_front"] == "mail" and sc["pdf_error"] is None
        actions = sc["state"]["actions_in_the_last_minute"]
        assert actions[0].startswith(f"Clicked {email['from']}")
        if sc["id"] in ("scenario_06", "scenario_10"):  # the figures are in the body, or there is nothing to attach
            assert "open_attachment" not in sc["state"] and email["attachments"] == [] and len(actions) == 1
        else:
            assert sc["state"]["open_attachment"]["kind"] == "pdf" and actions[1] == "Clicked Open attachment.pdf"
    assert "HI-407183" in loaded[5]["state"]["open_email"]["body"]
    assert {sc["expected"] for sc in loaded} == {"commission_reconciliation", "none"} | HER_TWO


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


async def test_the_keyword_baseline_gives_ten_scored_rows_and_writes_nothing_outside_out():
    before = files_outside_out()
    result = await scenarios.run("stub")
    assert files_outside_out() == before
    assert result["judge"] == "stub" and result["total"] == len(result["rows"]) == 10
    assert result["right"] + result["wrong_offers"] + result["missed"] == 10
    for row in result["rows"]:
        assert 0.0 <= row["p_top"] <= 1.0 and 0.0 <= row["p_working"] <= 1.0
        assert row["outcome"] in ("offer", "ask", "quiet") and isinstance(row["right"], bool)
        if row["expected"] == "none":
            assert row["p_expected"] is None and row["right"] == (row["outcome"] != "offer")
        else:
            assert row["right"] == (row["offered"] == row["expected"])
    assert "scenario_10" in scenarios.format_table(result)


async def test_every_scenario_is_one_trace_with_its_scores():
    from tests.test_tracing import FakeLangfuse

    client = FakeLangfuse()
    tracing.set_client(client, client.propagate_attributes)
    result = await scenarios.run("stub")
    assert len(client.roots) == 10 and client.flushed == 1
    first = client.roots[0]
    assert first.fields["name"] == "scenario" and first.fields["input"]["open_email"]["subject"]
    assert first.trace["session_id"] == "scenarios" and first.trace["tags"] == ["stub", "scenarios"]
    scores = {s["name"]: s["value"] for s in first.trace_scores}
    assert scores == {"correct": float(result["rows"][0]["right"]), "expected": "commission_reconciliation",
                      "p_working": result["rows"][0]["p_working"]}
    assert [child.fields["name"] for child in first.children] == ["judge.ask"]  # the judge call sits under the moment


async def test_an_unreadable_pdf_is_named_in_the_row_and_the_run_goes_on(tmp_path):
    data = tmp_path / "synthetic_data"
    shutil.copytree(scenarios.DATA, data)
    (data / "scenario_04" / "attachment.pdf").write_bytes(b"%PDF-1.4\nnothing useful here")
    result = await scenarios.run("stub", data)
    row = result["rows"][3]
    assert result["total"] == 10 and row["id"] == "scenario_04" and row["pdf_error"]
    assert "scenario_04: the PDF could not be read" in scenarios.format_table(result)
    assert [r["pdf_error"] for r in result["rows"] if r["id"] != "scenario_04"] == [None] * 9
