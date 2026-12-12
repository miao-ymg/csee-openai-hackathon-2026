"""The process corpus (corpus/) and the labelled cases the evaluation runs on (desk/data/).

A process file must parse and may only use values the runner can fill in. A labelled case must
be one the scripted clerk can carry out on the real desk from start to end, and its labels must
agree with what its attachment says.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import encore.browser as browser_module
from encore.browser import Bridge
from encore.deskrun import PlainHands, carry_out, context_of, run_step, work_values
from encore.sop import Sop, base_values, dig, norm, rows_from

ROOT = Path(__file__).resolve().parent.parent
CORPUS_FILES = sorted((ROOT / "corpus").glob("*.json"))
CASE_FILES = sorted((ROOT / "desk" / "data").glob("*.json"))

# The cases that came with the desk. tests/test_desk.py fixes their keys, so they may hold no
# split, no hard flag, no mapping and no month. What they lack is read off the attachment here.
DESK_CASES = {"recon-northwind-oct", "recon-vague-pdf", "recon-scan-alt", "invoice-lookalike",
              "cancellation-lookalike"}

# Values a step may use: read off the open email (sop.base_values) and counted from the rows
# (deskrun.work_values, sop.plan).
SPLITS = {"tune", "heldout", "fresh", "sealed"}  # fresh: written after the settings were fitted, never tuned on;
# sealed: the final test set, written before the next round of changes and not to be looked at until the end
BASE_NAMES = {"carrier", "email_name", "attachment", "month", "month_name"}
WORK_NAMES = {"n", "left", "total", "reply_text"}
# Where a finished process leaves one entry per row, in the desk's own state.
BOOKED_IN = {
    "commission_reconciliation": "tracker_rows",
    "premium_invoice": "scheduled_payments",
    "commission_clawback": "disputes",
    "commission_dispute": "disputes",
    "carrier_onboarding": "carriers",
}


def stem(path: Path) -> str:
    return path.stem


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def read_sop(path: Path) -> Sop:
    return Sop.model_validate_json(path.read_text(encoding="utf-8"))


SOPS = {sop.id: sop for sop in map(read_sop, CORPUS_FILES)}


def sop_of(case: dict) -> Sop | None:
    return SOPS.get(case["work_item"]["sop"])


def work_email(case: dict) -> dict:
    return next(e for e in case["emails"] if e["id"] == case["work_item"]["email_id"])


def inbox_name(email: dict) -> str:
    return f"{email['from']} — {email['subject']}"


def names_in(texts: list[str]) -> set[str]:
    return {name for text in texts for name in re.findall(r"\{(\w+)\}", text)}


def typed(sop: Sop, rows: list[dict]) -> list[dict[str, str]]:
    """Labelled rows as the clerk types them: only the process's own fields, money with two decimals."""
    return [{f.id: f"{float(row[f.id]):.2f}" if f.kind == "money" else str(row[f.id]) for f in sop.row_fields}
            for row in rows]


def by_seen_headers(sop: Sop, attachment: dict) -> dict[str, str]:
    """For each row field, the one column whose header a past run has used for it."""
    picked = {}
    for field in sop.row_fields:
        seen = {norm(header) for header in field.seen_as}
        hits = [column for column in attachment["columns"] if norm(column) in seen]
        assert len(hits) == 1, f"{attachment['filename']}: {field.id} matches columns {hits}"
        picked[field.id] = hits[0]
    return picked


def labels_of(case: dict, sop: Sop) -> dict:
    """The work item's rows (as typed), column mapping and month; from the attachment where a desk case has none."""
    expected = case["work_item"]["expected"]
    if not sop.row_fields:
        return {"rows": [], "mapping": {}, "month": None}
    attachment = work_email(case)["attachments"][0]
    mapping = expected.get("mapping") or by_seen_headers(sop, attachment)
    rows = typed(sop, expected["rows"]) if "rows" in expected else rows_from(attachment, mapping, sop.row_fields)
    month = expected.get("month") or next((row["month"] for row in expected.get("rows", []) if "month" in row), None)
    return {"rows": rows, "mapping": mapping, "month": month}


PROCESS_CASES = [p for p in CASE_FILES if load(p)["work_item"]["sop"] != "none"]
NO_PROCESS_CASES = [p for p in CASE_FILES if load(p)["work_item"]["sop"] == "none"]
ROW_CASES = [p for p in PROCESS_CASES if SOPS[load(p)["work_item"]["sop"]].row_fields]
# An ambiguous case may put two headers past runs know side by side (premium and written premium): the
# label is the one the clerk books, and asking is right, so reading by seen headers alone cannot settle it.
SEEN_CASES = [p for p in ROW_CASES if not load(p)["work_item"].get("unseen_header")
              and not load(p)["work_item"].get("ambiguous")]
AMBIGUOUS_CASES = [p for p in ROW_CASES if load(p)["work_item"].get("ambiguous")]
UNSEEN_CASES = [p for p in ROW_CASES if load(p)["work_item"].get("unseen_header")]


@pytest.fixture
async def desk(tmp_path, monkeypatch):
    # The desk on its own; the overlay in overlay/ is not part of these runs.
    monkeypatch.setattr(browser_module, "OVERLAY_DIR", tmp_path / "no-overlay")
    bridge = Bridge(ROOT, headless=True)
    await bridge.start()
    try:
        yield bridge
    finally:
        await bridge.stop()


# ---------------------------------------------------------------- the corpus


@pytest.mark.parametrize("path", CORPUS_FILES, ids=stem)
def test_process_file_parses_and_uses_only_values_the_runner_has(path):
    sop = read_sop(path)
    assert sop.id == path.stem and sop.desk == "finance"
    assert sop.title and sop.when and sop.cues and sop.reply and sop.runs > 0

    ids = [step.id for step in sop.steps]
    assert len(set(ids)) == len(ids)
    row_names = [field.id for field in sop.row_fields]
    assert len(set(row_names)) == len(row_names)

    # Every process starts by opening the email (and its attachment) and ends with reply and archive.
    assert ids[0] == "open_email" and sop.steps[0].seen == "mail.email"
    if sop.needs_attachment:
        assert ids[1] == "open_attachment" and sop.steps[1].seen == "mail.attachment"
        assert sop.row_fields
    else:
        assert not sop.row_fields and not any(step.each for step in sop.steps)
    assert ids[-2:] == ["reply", "archive"] and sop.steps[-2].outward

    learned: set[str] = set()
    for step in sop.steps:
        assert step.do and all(len(action) == 3 and action[0] in {"click", "fill", "select"} for action in step.do)
        known = BASE_NAMES | WORK_NAMES | learned
        # The plan line and the status are filled in without a row, the actions once per row.
        assert names_in([step.say, step.expect_status or ""]) <= known, step.id
        in_row = known | (set(row_names) if step.each else set())
        assert names_in([part for action in step.do for part in action]) <= in_row, step.id
        assert names_in(step.skip_if_listed or []) <= in_row, step.id
        learned |= set(step.learn)
    # The reply text is written before any step runs, from the email and the row counts.
    assert names_in([sop.reply]) <= BASE_NAMES | {"n", "total"}

    # Column headers past runs have seen: a few spellings per field, none claimed by two fields.
    claimed: dict[str, str] = {}
    for field in sop.row_fields:
        assert field.kind in {"text", "money", "date"}
        assert 4 <= len(field.seen_as) <= 5
        assert all(3 <= count <= 16 for count in field.seen_as.values())
        for header in field.seen_as:
            assert claimed.setdefault(norm(header), field.id) == field.id, f"{header!r} is seen for two fields"


def test_processes_can_be_told_apart():
    assert len(SOPS) == len(CORPUS_FILES) >= 6
    assert len({sop.when for sop in SOPS.values()}) == len(SOPS)
    assert len({sop.title for sop in SOPS.values()}) == len(SOPS)
    # The two processes that share a form differ in what they write into it.
    issue = {name: next(action[2] for step in SOPS[name].steps for action in step.do if action[1] == "Issue")
             for name in ("commission_clawback", "commission_dispute")}
    assert issue["commission_clawback"] != issue["commission_dispute"]


# ----------------------------------------------------------------- the cases


@pytest.mark.parametrize("path", CASE_FILES, ids=stem)
def test_case_file_is_labelled(path):
    case = load(path)
    item = case["work_item"]
    assert case["case_id"] == path.stem
    assert 8 <= len(case["emails"]) <= 10
    names = [inbox_name(email) for email in case["emails"]]
    assert len(set(names)) == len(names)  # the clerk opens an email by this name
    email = work_email(case)
    sop = sop_of(case)
    assert sop is not None or item["sop"] == "none"
    if sop is not None and sop.needs_attachment:
        assert email["attachments"]
    if path.stem in DESK_CASES and "month" not in item.get("expected", {}):
        assert case.get("split", "tune") in {"tune", "heldout"}
        return  # a desk case as it came: the tests below read its attachment instead

    assert case["split"] in SPLITS
    assert isinstance(item["hard"], bool)
    expected = item["expected"]
    if item["hard"] and not item.get("misleading"):
        # Subject, body and file name do not say what the email is: no keyword of any process.
        told = " ".join([email["subject"], email["body"]] + [a["filename"] for a in email["attachments"]]).lower()
        assert not [cue for other in SOPS.values() for cue in other.cues if cue in told]
    if sop is None or not sop.row_fields:
        assert expected == {}
        return

    attachment = email["attachments"][0]
    fields = {field.id for field in sop.row_fields}
    assert {"rows", "mapping", "month"} <= set(expected)
    assert re.fullmatch(r"20\d{2}-(0[1-9]|1[0-2])", expected["month"])
    assert set(expected["mapping"]) == fields
    assert set(expected["mapping"].values()) <= set(attachment["columns"])
    assert len(expected["rows"]) == len(attachment["rows"]) >= 1
    for row in expected["rows"]:
        assert fields <= set(row)
        assert all(isinstance(row[f.id], (int, float)) for f in sop.row_fields if f.kind == "money")
    if sop.id == "commission_reconciliation":
        assert all(row["carrier"] == email["from"] and row["month"] == expected["month"] for row in expected["rows"])
        code = next(c["code"] for c in case["carriers"] if c["name"] == email["from"])
        assert expected["csv"] == f"commissions_{code.lower()}_{expected['month']}.csv"
        assert expected["total_commission"] == round(sum(row["commission"] for row in expected["rows"]), 2)


def test_the_case_set_covers_every_process():
    # The tune and held-out cases as they were when the settings were fitted; the fresh ones are checked below.
    cases = [load(path) for path in CASE_FILES if load(path).get("split") not in {"fresh", "sealed"}]
    for sop in SOPS.values():
        own = [case for case in cases if case["work_item"]["sop"] == sop.id]
        assert len(own) >= 3, sop.id
        assert any(case.get("split") == "heldout" for case in own), sop.id
        assert any(case.get("split", "tune") == "tune" for case in own), sop.id
    assert len([c for c in cases if c["work_item"]["sop"] == "none"]) >= 2
    assert 2 <= len([c for c in cases if c["work_item"].get("unseen_header")]) <= 3
    labelled = [case for case in cases if "split" in case]
    hard = [case for case in labelled if case["work_item"].get("hard", False)]
    assert len(labelled) / 3 <= len(hard) <= 2 * len(labelled) / 3  # about half
    # The same vague subject line is used by hard cases of different processes.
    by_subject: dict[str, set[str]] = {}
    for case in hard:
        by_subject.setdefault(work_email(case)["subject"], set()).add(case["work_item"]["sop"])
    assert all(len(kinds) >= 2 for kinds in by_subject.values()), by_subject


def test_the_fresh_cases_cover_every_process_and_stay_new():
    fresh = [load(path) for path in CASE_FILES if load(path).get("split") == "fresh"]
    old = [load(path) for path in CASE_FILES if load(path).get("split") not in {"fresh", "sealed"}]
    for sop in SOPS.values():
        assert len([c for c in fresh if c["work_item"]["sop"] == sop.id]) >= 2, sop.id
    assert len([c for c in fresh if c["work_item"]["sop"] == "none"]) >= 2
    assert len([c for c in fresh if c["work_item"].get("detour")]) >= len(fresh) / 3
    assert len([c for c in fresh if c["work_item"].get("misleading")]) >= 3
    # No carrier that sends a fresh work item appears anywhere in the older cases.
    old_text = json.dumps(old)
    for case in fresh:
        assert work_email(case)["from"] not in old_text, case["case_id"]
    # A detour only clicks emails that are in the case's own inbox.
    for case in fresh:
        names = {inbox_name(e) for e in case["emails"]}
        for clicks in (case["work_item"].get("detour") or {}).values():
            for verb, role, name in clicks:
                assert verb == "click" and role == "button"
                assert name in names or name.startswith("Open ") or name in {
                    "Back to inbox", "Mail", "Sheets", "ERP", "Commission tracker", "Disputes log", "Payables", "Carriers"}


def test_the_sealed_cases_cover_every_process_and_stay_new():
    sealed = [load(path) for path in CASE_FILES if load(path).get("split") == "sealed"]
    older = [load(path) for path in CASE_FILES if load(path).get("split") != "sealed"]
    assert len(sealed) == 20
    for sop in SOPS.values():
        assert len([c for c in sealed if c["work_item"]["sop"] == sop.id]) >= 2, sop.id
    items = [c["work_item"] for c in sealed]
    assert len([i for i in items if i["sop"] == "none"]) >= 4
    assert len([i for i in items if i.get("withdrawn")]) >= 3
    assert all(i["sop"] == "none" for i in items if i.get("withdrawn"))
    assert len([i for i in items if i.get("ambiguous")]) >= 3
    assert len([i for i in items if i.get("misleading")]) >= 5
    assert len([i for i in items if i.get("detour")]) >= len(sealed) / 3
    # No carrier that sends a sealed work item appears anywhere in the older cases.
    old_text = json.dumps(older)
    for case in sealed:
        assert work_email(case)["from"] not in old_text, case["case_id"]
        names = {inbox_name(e) for e in case["emails"]}
        for clicks in (case["work_item"].get("detour") or {}).values():
            for verb, role, name in clicks:
                assert verb == "click" and role == "button"
                assert name in names or name.startswith("Open ") or name in {
                    "Back to inbox", "Mail", "Sheets", "ERP", "Commission tracker", "Disputes log", "Payables", "Carriers"}


@pytest.mark.parametrize("path", AMBIGUOUS_CASES, ids=stem)
def test_ambiguous_case_has_two_columns_for_one_value(path):
    case = load(path)
    sop = sop_of(case)
    expected = case["work_item"]["expected"]
    attachment = work_email(case)["attachments"][0]
    assert rows_from(attachment, expected["mapping"], sop.row_fields) == typed(sop, expected["rows"])
    # Some field has a second column of the same kind next to the labelled one: a person would be asked.
    used = set(expected["mapping"].values())
    spare = [c for c in attachment["columns"] if c not in used]
    assert any(norm(c) in {norm(h) for f in sop.row_fields for h in f.seen_as}
               or any(w in norm(c) for w in norm(expected["mapping"][f.id]).split()) for c in spare for f in sop.row_fields)


@pytest.mark.parametrize("path", NO_PROCESS_CASES, ids=stem)
def test_case_without_a_process_loads(path):
    case = load(path)
    assert work_email(case)["id"] == case["work_item"]["email_id"]
    assert case["work_item"]["expected"] == {}


@pytest.mark.parametrize("path", SEEN_CASES, ids=stem)
def test_seen_headers_read_the_attachment_as_labelled(path):
    case = load(path)
    sop = sop_of(case)
    expected = case["work_item"]["expected"]
    attachment = work_email(case)["attachments"][0]
    picked = by_seen_headers(sop, attachment)
    if "mapping" in expected:
        assert picked == expected["mapping"]
    if "rows" in expected:
        assert rows_from(attachment, picked, sop.row_fields) == typed(sop, expected["rows"])


@pytest.mark.parametrize("path", UNSEEN_CASES, ids=stem)
def test_unseen_header_case_has_one_header_no_past_run_used(path):
    case = load(path)
    sop = sop_of(case)
    expected = case["work_item"]["expected"]
    attachment = work_email(case)["attachments"][0]
    unseen = [field.id for field in sop.row_fields
              if norm(expected["mapping"][field.id]) not in {norm(header) for header in field.seen_as}]
    assert len(unseen) == 1
    assert rows_from(attachment, expected["mapping"], sop.row_fields) == typed(sop, expected["rows"])


@pytest.mark.parametrize("path", PROCESS_CASES, ids=stem)
async def test_scripted_clerk_carries_the_case_out_on_the_desk(desk, path):
    case = load(path)
    sop = sop_of(case)
    email = work_email(case)
    want = labels_of(case, sop)
    rows = want["rows"]

    values = {"carrier": email["from"], "email_name": inbox_name(email)}
    if email["attachments"]:
        values["attachment"] = email["attachments"][0]["filename"]
    page = await desk.open(f"/desk/index.html?case={case['case_id']}")
    hands = PlainHands(page)

    # Open the email and, where the process has one, the attachment; then read the values off the page.
    opening = sop.steps[:2] if sop.needs_attachment else sop.steps[:1]
    for step in opening:
        await run_step(hands, desk, step, values, [])
        assert dig(await context_of(desk), step.seen), step.id
    base = base_values(await context_of(desk))
    assert {name: base.get(name) for name in values} == values
    if want["month"]:
        assert base.get("month") == want["month"]
    values = work_values(sop, values | base, rows)
    assert not names_in([values["reply_text"]])  # nothing left unfilled in the reply

    await carry_out(hands, desk, sop, values, rows, skip={step.id for step in opening})

    # The desk can say what a finished run left behind (not part of its contract, so only if it does).
    state = await page.evaluate("() => (window.__deskState ? window.__deskState() : null)")
    if state:
        assert email["id"] in state["archived"]
        assert [r["text"] for r in state["replies"] if r["email_id"] == email["id"]] == [values["reply_text"]]
        if sop.id in BOOKED_IN:
            table = BOOKED_IN[sop.id]
            assert len(state[table]) == len(case[table]) + len(rows)  # every row was accepted, none twice
