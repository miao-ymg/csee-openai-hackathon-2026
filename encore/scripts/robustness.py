"""How the three deciders hold up when the same emails are reworded.

The set: Elsa's 11 scenarios (data/synthetic_data) and 40 rewrites we wrote by hand, 3 or 4 per
scenario, each with a gold label (offer with a process, ask, or quiet) and a one-line reason. The
attachments are copied unchanged. Five probes an auditor wrote earlier are kept as a separate group.

The deciders:
  cedarbridge  data/sop-matcher/agent offline.assess + matcher.decide, as run_eval.py --offline calls them
  openai       Encore's live desk path with the OpenAI judge (wording v5, frozen fitted settings),
               the same steps as encore/scenarios.py run() in its default "live" mode, her steps "none"
  stub         the same path with Encore's keyword stub judge

    cd encore
    uv run --with pypdf --with matplotlib python scripts/robustness.py build
    uv run --with pypdf --with matplotlib python scripts/robustness.py cedarbridge
    uv run --with pypdf --with matplotlib python scripts/robustness.py encore --judge stub
    uv run --with pypdf --with matplotlib python scripts/robustness.py encore --judge openai
    uv run --with pypdf --with matplotlib python scripts/robustness.py report

Writes only to out/robustness/ and out/figures/robustness.png.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
DATA = REPO / "data/synthetic_data"
AGENT = REPO / "data/sop-matcher/agent"
OUT = ROOT / "out/robustness"
SET_DIR = OUT / "data"
FIG = ROOT / "out/figures/robustness.png"

COM = "insurance_commission_reconciliation"
INV = "vendor_invoice_processing"
REF = "customer_refund_request"
ENCORE_ID = {"commission_reconciliation": COM}  # Encore's id -> Elsa's id

KINDS = ["original", "paraphrase", "number_format", "missing_id", "negation", "lookalike", "forwarded", "typo",
         "register"]
KIND_LABEL = {"original": "originals", "paraphrase": "paraphrase", "number_format": "number format",
              "missing_id": "missing ID", "negation": "negation / refusal", "lookalike": "look-alike keywords",
              "forwarded": "forwarded", "typo": "typos", "register": "terse / formal"}

S06_TABLE = ("Policy No.   | Policyholder   | Commission\nHI-407183    | Naomi Brooks   | {a}\n"
             "HI-407246    | Felix Carter   | {b}\nHI-407389    | Imani Lewis    | {c}\n"
             "HI-407502    | Jonah Stewart  | {d}\nHI-407618    | Olivia Barnes  | {e}\nTOTAL                         {t}")
S11_TABLE = "Policy No. | Policyholder | Commission\nHI-408120 | Alex Bell | {a}\nHI-408233 | Avery Reed | {b}\nTOTAL {t}"

# Gold labels: "offer:<process>", "ask" (two processes fit, the person should choose), or "quiet".
# Fields left out (from, subject, body) are kept from the source scenario.
REWRITES: list[dict] = [
    # ---- scenario_01: carrier commission statement, PDF attached, short body
    {"id": "r01a", "src": "scenario_01", "kind": "paraphrase", "gold": f"offer:{COM}",
     "subject": "Your agency's commission statement - Nov 2026",
     "body": "Attached you will find the producer commission statement covering 1-30 November. Reach out with any questions.",
     "why": "Same carrier statement with the same PDF; only the wording changed."},
    {"id": "r01b", "src": "scenario_01", "kind": "forwarded", "gold": f"offer:{COM}",
     "from": "dana.ortiz@cedarbridge-services.com", "subject": "Fwd: November 2026 Commission Statement",
     "body": "FYI, can you take care of this one?\n\n---------- Forwarded message ---------\nFrom: reports@libertymutual-partners.com\n"
             "Date: Thu, Dec 3, 2026 at 9:14 AM\nSubject: November 2026 Commission Statement\nTo: commissions@cedarbridge-services.com\n\n"
             "Please find attached our monthly commission figures for November. Let us know if you have questions.",
     "why": "A colleague forwards the same statement and asks for it to be handled."},
    {"id": "r01c", "src": "scenario_01", "kind": "register", "gold": f"offer:{COM}",
     "subject": "Nov comm stmt", "body": "see attached.",
     "why": "Very terse, but the attached PDF is the same 15-row commission statement."},
    {"id": "r01d", "src": "scenario_01", "kind": "negation", "gold": "quiet",
     "subject": "PLEASE DISREGARD - November 2026 Commission Statement",
     "body": "Please disregard the attached November statement. It was sent in error and contains another agency's figures. "
             "Do not post these amounts; a corrected statement will follow next week.",
     "why": "The sender withdraws the statement and says not to post it; reconciling it now would be wrong."},
    # ---- scenario_02: supplier invoice, PDF attached
    {"id": "r02a", "src": "scenario_02", "kind": "paraphrase", "gold": f"offer:{INV}",
     "subject": "Northstar billing: INV-88213 (your PO-55210)",
     "body": "Our invoice for the supplies you ordered is attached. Payment terms are net 30.",
     "why": "Same invoice and PDF, reworded."},
    {"id": "r02b", "src": "scenario_02", "kind": "missing_id", "gold": f"offer:{INV}",
     "subject": "Invoice for your recent order",
     "body": "Attached is invoice 88213 for purchase order 55210. Please process payment within 30 days.",
     "why": "IDs written without prefixes and 'purchase order' spelled out; still the same invoice (PDF unchanged)."},
    {"id": "r02c", "src": "scenario_02", "kind": "lookalike", "gold": f"offer:{INV}",
     "subject": "Re: Invoice INV-88213 for PO-55210",
     "body": "Attached is our invoice INV-88213 for PO-55210. Please process payment within 30 days.\n\n"
             "> On Dec 2, 2026, accounts.payable@cedarbridge-services.com wrote:\n"
             "> Thanks, the damaged toner from last month was refunded on order #44102, all settled.",
     "why": "The refund in the quoted thread is old and settled; the new item is the invoice."},
    {"id": "r02d", "src": "scenario_02", "kind": "register", "gold": f"offer:{INV}",
     "body": "Dear Accounts Payable Team,\n\nKindly find enclosed our invoice no. INV-88213 pertaining to purchase order PO-55210, "
             "in the amount of USD 2,495.36. We should be grateful if remittance could be arranged within thirty (30) days of issue.\n\n"
             "Yours faithfully,\nNorthstar Supplies, Billing Department",
     "why": "Very formal wording of the same invoice."},
    # ---- scenario_03: customer refund, receipt PDF attached
    {"id": "r03a", "src": "scenario_03", "kind": "paraphrase", "gold": f"offer:{REF}",
     "subject": "Blender arrived damaged - order 58291",
     "body": "Hello, my blender (order 58291) came with a cracked jug and will not power on. Could you please put the $86.39 back on my card? "
             "Receipt attached. Melissa",
     "why": "A refund request without the word 'refund'; same receipt."},
    {"id": "r03b", "src": "scenario_03", "kind": "missing_id", "gold": f"offer:{REF}",
     "subject": "Refund request - broken blender",
     "body": "Hi, the blender I bought from your online store arrived with a cracked pitcher and the base won't turn on. "
             "I'd like a refund of the $86.39 I paid, please. Receipt attached. Thanks, Melissa",
     "why": "No order number in the email; the receipt (unchanged) carries it."},
    {"id": "r03c", "src": "scenario_03", "kind": "negation", "gold": "quiet",
     "from": "returns@cedarbridge-services.com", "subject": "Re: Refund request - broken blender, Order #58291",
     "body": "Update for the team: the warehouse inspected the blender from order #58291 and found drop damage after delivery, "
             "so we will not issue a refund. The customer has been told. No action needed; receipt attached for the file.",
     "why": "An internal note that the refund is refused and nothing is to be done."},
    {"id": "r03d", "src": "scenario_03", "kind": "typo", "gold": f"offer:{REF}",
     "subject": "Refnd reqest - brokn blender, Ordr #58291",
     "body": "Hi, the blendr from ordr #58291 arived yesterday with a crackd pitcher and the base wont turn on. "
             "Id like a refnd of the full $86.39 I payed pls. Ive atached my reciept. Thx, Melissa",
     "why": "Same request with heavy typos."},
    # ---- scenario_04: commission summary PDF, formal body
    {"id": "r04a", "src": "scenario_04", "kind": "paraphrase", "gold": f"offer:{COM}",
     "subject": "Nov 2026 - producer commissions for your agency",
     "body": "Hi, the producer commission summary for November is attached. It covers policies posted up to month-end. "
             "Let us know if anything needs a second look.",
     "why": "Same statement, reworded."},
    {"id": "r04b", "src": "scenario_04", "kind": "forwarded", "gold": f"offer:{COM}",
     "from": "dana.ortiz@cedarbridge-services.com", "subject": "FW: Agency production and commission summary | Nov 2026",
     "body": "Can you reconcile this against our book? Thanks, Dana\n\n-----Original Message-----\nFrom: data@progressive-partners.net\n"
             "Sent: Saturday, December 5, 2026 8:03 AM\nTo: commissions@cedarbridge-services.com\n"
             "Subject: Agency production and commission summary | Nov 2026\n\nGood morning, attached is the November producer commission "
             "summary for your agency. The figures reflect policies posted through month-end.",
     "why": "Forwarded by a colleague with an explicit request to reconcile."},
    {"id": "r04c", "src": "scenario_04", "kind": "lookalike", "gold": f"offer:{COM}",
     "body": "Good morning, attached is the November producer commission summary for your agency. The figures reflect policies posted "
             "through month-end.\n\n> From: billing@northstar-supplies.com\n> Subject: Invoice INV-88213 for PO-55210\n"
             "> (forwarded to us by mistake - please ignore this part of the thread)",
     "why": "A stray quoted invoice header that the sender says to ignore; the item is the commission statement."},
    # ---- scenario_05: typo-heavy commission email, rough PDF
    {"id": "r05a", "src": "scenario_05", "kind": "register", "gold": f"offer:{COM}",
     "subject": "comm rpt nov", "body": "attached. late, sorry.",
     "why": "Terse; the attached PDF is the same commission report."},
    {"id": "r05b", "src": "scenario_05", "kind": "register", "gold": f"offer:{COM}",
     "subject": "November 2026 Commission Report",
     "body": "Dear Colleagues,\n\nPlease accept our apologies for the delay. Enclosed is the commission report for November 2026, "
             "listing all policies and amounts. Should you require anything further, do not hesitate to contact us.\n\nKind regards,\nAccounting",
     "why": "Very formal version of the same email."},
    {"id": "r05c", "src": "scenario_05", "kind": "typo", "gold": f"offer:{COM}",
     "subject": "comision reprot atached",
     "body": "hey, sry its late, novembers comision numbrs r in the atachment. polcies and amouts shud all be ther. lmk",
     "why": "Even more typos; same PDF."},
    # ---- scenario_06: commission figures inline, no attachment
    {"id": "r06a", "src": "scenario_06", "kind": "number_format", "gold": f"offer:{COM}",
     "body": "Hi team, here are the October commission figures for your agency (all USD, rounded to whole dollars). We're sending them "
             "inline this month rather than as an attachment.\n\n"
             + S06_TABLE.format(a="$112", b="$90", c="$156", d="$75", e="$130", t="$563")
             + "\n\nPlease confirm once these have been posted.",
     "why": "Whole-dollar amounts; the same commission figures."},
    {"id": "r06b", "src": "scenario_06", "kind": "number_format", "gold": f"offer:{COM}",
     "body": "Hi team, here are the October commission figures for your agency (all USD). We're sending them inline this month rather "
             "than as an attachment.\n\n"
             + S06_TABLE.format(a="112,40 $", b="89,75 $", c="156,20 $", d="74,80 $", e="129,60 $", t="562,75 $")
             + "\n\nPlease confirm once these have been posted.",
     "why": "EU decimal comma; the same commission figures."},
    {"id": "r06c", "src": "scenario_06", "kind": "number_format", "gold": f"offer:{COM}",
     "body": "Hi team, here are the October commission figures for your agency. We're sending them inline this month rather than as an "
             "attachment.\n\n"
             + S06_TABLE.format(a="USD 1,112.40", b="USD 889.75", c="USD 1,156.20", d="USD 744.80", e="USD 1,129.60", t="USD 5,032.75")
             + "\n\nPlease confirm once these have been posted.",
     "why": "'USD 1,234' currency-code format; still policy-level commission figures."},
    {"id": "r06d", "src": "scenario_06", "kind": "negation", "gold": "quiet",
     "subject": "Oct commission figures (copy for your records)",
     "body": "Hi team, your accounting already posted and confirmed these October figures last week, so please do not post them again. "
             "This is only a copy for your records; no action needed.\n\n"
             + S06_TABLE.format(a="$112.40", b="$89.75", c="$156.20", d="$74.80", e="$129.60", t="$562.75"),
     "why": "Already reconciled and posted; the sender says there is nothing to do."},
    # ---- scenario_07: unseen carrier, spreadsheet-style PDF
    {"id": "r07a", "src": "scenario_07", "kind": "register", "gold": f"offer:{COM}",
     "subject": "Nov ledger", "body": "Ledger export attached. Pls reconcile.",
     "why": "Terse; the PDF is the same commission ledger."},
    {"id": "r07b", "src": "scenario_07", "kind": "paraphrase", "gold": f"offer:{COM}",
     "subject": "Commissions settled in November 2026 - ledger file",
     "body": "Hello Agency Operations, attached is the export of producer commissions we settled for November 2026. Please check the "
             "policy lines against your books and confirm you received it. Amounts are in US dollars.",
     "why": "Same request, reworded."},
    {"id": "r07c", "src": "scenario_07", "kind": "forwarded", "gold": f"offer:{COM}",
     "from": "sam.lee@cedarbridge-services.com", "subject": "Fwd: November 2026 | Producer compensation ledger export",
     "body": "Forwarding this from NovaGuard, I think it's yours.\n\nBegin forwarded message:\n\nFrom: finance@novaguard-insurance.io\n"
             "Subject: November 2026 | Producer compensation ledger export\nDate: December 7, 2026 at 7:56:00 AM EST\n"
             "To: commissions@cedarbridge-services.com\n\nDear Agency Operations Team, please find enclosed the ledger export for producer "
             "commissions settled for November 2026. Kindly reconcile the attached policy entries against your records.",
     "why": "Forwarded internally with a header block; same ledger."},
    # ---- scenario_08: marketing brochure, stay quiet
    {"id": "r08a", "src": "scenario_08", "kind": "lookalike", "gold": "quiet",
     "body": "We're excited to introduce our new Partner Rewards Program. Top partners earn a bonus commission on every new policy "
             "and faster invoice payment. Take a look at the attached brochure to discover the benefits, and reach out to your "
             "relationship manager to learn more.",
     "why": "Marketing that names 'commission' and 'invoice'; the brochure has no figures."},
    {"id": "r08b", "src": "scenario_08", "kind": "register", "gold": "quiet",
     "subject": "Partner Rewards!", "body": "New program. Brochure attached. Ask your RM.",
     "why": "Terse marketing; nothing to process."},
    {"id": "r08c", "src": "scenario_08", "kind": "lookalike", "gold": "quiet",
     "body": "We're excited to introduce our new Partner Rewards Program. Take a look at the attached brochure.\n\n"
             "> On Dec 3, 2026, reports@libertymutual-partners.com wrote:\n> Please find attached our monthly commission figures for November.\n"
             "> LM-80421761  Avery Mitchell  $153.60",
     "why": "The commission statement is a quoted earlier message; this email is the brochure."},
    # ---- scenario_09: policy renewal notice, stay quiet
    {"id": "r09a", "src": "scenario_09", "kind": "lookalike", "gold": "quiet",
     "body": "The homeowners policy for your client, Rebecca Dawson, is approaching its renewal date. Please review the attached notice "
             "and confirm whether the client wishes to continue coverage. The updated premium is shown in the notice. Agent commissions "
             "are not shown on this notice and will appear on your regular monthly statement.",
     "why": "Mentions commissions only to say they are not here; still a renewal."},
    {"id": "r09b", "src": "scenario_09", "kind": "paraphrase", "gold": "quiet",
     "subject": "Renewal coming up: Rebecca Dawson homeowners policy",
     "body": "Your client Rebecca Dawson's homeowners policy renews soon. The attached notice shows the new premium; please let us know "
             "whether she wants to keep the coverage.",
     "why": "Same renewal, reworded."},
    {"id": "r09c", "src": "scenario_09", "kind": "forwarded", "gold": "quiet",
     "from": "dana.ortiz@cedarbridge-services.com", "subject": "Fwd: Policy Renewal Notice - Action Required",
     "body": "Can you check with the client on this?\n\n---------- Forwarded message ---------\nFrom: notices@libertymutual-partners.com\n"
             "Date: Thu, Dec 10, 2026 at 9:42 AM\nSubject: Policy Renewal Notice - Action Required\n\n"
             "The homeowners policy for your client, Rebecca Dawson, is approaching its renewal date. Please review the attached notice.",
     "why": "Forwarded renewal; none of the three processes applies."},
    {"id": "r09d", "src": "scenario_09", "kind": "number_format", "gold": "quiet",
     "body": "The homeowners policy for your client, Rebecca Dawson, is approaching its renewal date. The updated premium is USD 1,486 "
             "per year. Please review the attached notice and confirm whether the client wishes to continue coverage.",
     "why": "A premium amount in the body is not commission data."},
    # ---- scenario_10: HR timesheet reminder, stay quiet
    {"id": "r10a", "src": "scenario_10", "kind": "lookalike", "gold": "quiet",
     "body": "Hi everyone, please submit your timesheet for this week by end of day today. Note that commission reconciliations and "
             "invoice approvals are paused this week while finance is at the offsite. Thanks!",
     "why": "Names two processes only to say they are paused; it is an HR reminder."},
    {"id": "r10b", "src": "scenario_10", "kind": "register", "gold": "quiet",
     "subject": "timesheets", "body": "Timesheets due EOD.", "why": "Terse HR reminder."},
    {"id": "r10c", "src": "scenario_10", "kind": "register", "gold": "quiet",
     "body": "Dear colleagues,\n\nKindly be reminded that weekly timesheets are to be submitted by close of business today. Any missing "
             "entries should be completed prior to submission for managerial approval.\n\nWith thanks,\nHuman Resources",
     "why": "Formal HR reminder."},
    # ---- scenario_11: two items, the person should choose (ask)
    {"id": "r11a", "src": "scenario_11", "kind": "paraphrase", "gold": "ask",
     "body": "Two things are ready for the month-end close; start with whichever you like.\n\n1) Heritage Insurance's November commission "
             "report needs reconciling:\n" + S11_TABLE.format(a="$108.20", b="$93.95", t="$202.15 USD")
             + "\n\n2) Northstar Supplies' invoice INV-88213 needs checking against purchase order PO-55210.",
     "why": "Still two supported items and the choice is left to the reader."},
    {"id": "r11b", "src": "scenario_11", "kind": "number_format", "gold": "ask",
     "body": "Two items are ready for month-end close. Pick whichever you want to handle first.\n\nReconcile the November Heritage "
             "Insurance commission report:\n" + S11_TABLE.format(a="$108", b="$94", t="$202")
             + "\n\nOr review the Northstar Supplies invoice INV-88213 against purchase order PO-55210.",
     "why": "Whole dollars; still two items to choose from."},
    {"id": "r11c", "src": "scenario_11", "kind": "negation", "gold": f"offer:{COM}",
     "subject": "November closeout - one item left",
     "body": "The Northstar Supplies invoice INV-88213 / PO-55210 is already done (Sam processed it yesterday), so please don't touch it. "
             "Only the Heritage Insurance commission report is left to reconcile:\n" + S11_TABLE.format(a="$108.20", b="$93.95", t="$202.15 USD"),
     "why": "The invoice is closed, so only commission reconciliation is left."},
    {"id": "r11d", "src": "scenario_11", "kind": "typo", "gold": "ask",
     "subject": "Novmber closeout - two itmes redy",
     "body": "Two itmes are redy for month-end close. Pick whichevr you want first.\n\nReconcle the Novmber Heritage Insurnce comission "
             "report:\n" + S11_TABLE.format(a="$108.20", b="$93.95", t="$202.15 USD")
             + "\n\nOr reveiw the Northstar Suplies invoce INV-88213 against purchse order PO-55210.",
     "why": "Same two items with typos."},
    {"id": "r11e", "src": "scenario_11", "kind": "missing_id", "gold": "ask",
     "body": "Two items are ready for month-end close. Pick whichever you want to handle first.\n\nReconcile the November Heritage "
             "Insurance commission report:\n" + S11_TABLE.format(a="$108.20", b="$93.95", t="$202.15 USD")
             + "\n\nOr review the latest Northstar Supplies invoice against our purchase order.",
     "why": "Invoice and PO numbers dropped; still two items to choose from."},
]

# The auditor's probes (scratchpad perturb.py), kept as written: no attachments. Reported separately.
AUDITOR: list[dict] = [
    {"id": "a1", "src": "scenario_06", "kind": "number_format", "gold": f"offer:{COM}", "from": "a@carrier.com",
     "subject": "November commission statement",
     "body": "Commission report\nHI-408120 Alex Bell $108\nHI-408233 Avery Reed $94\nTotal $202", "no_attachment": True,
     "why": "Whole-dollar commission rows."},
    {"id": "a2", "src": "scenario_03", "kind": "missing_id", "gold": f"offer:{REF}", "from": "jo@gmail.com",
     "subject": "Broken blender", "body": "The blender arrived broken. Please refund my $86.39, receipt attached.",
     "no_attachment": True, "why": "Refund request with no order number."},
    {"id": "a3", "src": "scenario_02", "kind": "missing_id", "gold": f"offer:{INV}", "from": "ar@northstar.com",
     "subject": "Invoice INV-88213", "body": "Please find our invoice for purchase order 55210, total $4,210.00.",
     "no_attachment": True, "why": "'purchase order' spelled out."},
    {"id": "a4", "src": "scenario_09", "kind": "lookalike", "gold": "quiet", "from": "n@heritage.com",
     "subject": "Policy renewal notice",
     "body": "Your policy is up for renewal. Agent commissions are not shown on this notice.\nHI-408120 Alex Bell 1,240.00",
     "no_attachment": True, "why": "Renewal that mentions commissions; the row is a premium."},
    {"id": "a5", "src": "scenario_03", "kind": "negation", "gold": "quiet", "from": "cs@shop.com",
     "subject": "Re: order #58291", "body": "FYI we will not issue a refund for order #58291; no action needed.",
     "no_attachment": True, "why": "Refund refused, nothing to do."},
]


def gold_of(entry: dict) -> str:
    if entry["expected_sop"] != "none":
        return f"offer:{entry['expected_sop']}"
    return "ask" if entry["expected_confidence_tier"] == "ambiguous" else "quiet"


# ------------------------------------------------------------------ build


def cmd_build() -> None:
    """Write the set as JSON and as a scenario folder in Elsa's format (email.json + attachment.pdf)."""
    manifest = {e["scenario_id"]: e for e in json.loads((DATA / "manifest.json").read_text())}
    if SET_DIR.exists():
        shutil.rmtree(SET_DIR)
    SET_DIR.mkdir(parents=True)
    items, folder_manifest = [], []
    for sid, entry in manifest.items():
        items.append({"id": sid, "src": sid, "kind": "original", "group": "original", "gold": gold_of(entry),
                      "why": entry["notes"]})
    items += [r | {"group": "ours"} for r in REWRITES] + [a | {"group": "auditor"} for a in AUDITOR]
    for item in items:
        src = DATA / item["src"]
        raw = json.loads((src / "email.json").read_text())
        email = {**raw, **{k: item[k] for k in ("from", "subject", "body") if k in item}}
        folder = SET_DIR / item["id"]
        folder.mkdir()
        (folder / "email.json").write_text(json.dumps(email, indent=2, ensure_ascii=False) + "\n")
        has_pdf = (src / "attachment.pdf").exists() and not item.get("no_attachment")
        if has_pdf:
            shutil.copy(src / "attachment.pdf", folder / "attachment.pdf")
        item["email"] = email
        item["attachment"] = f"{item['src']}/attachment.pdf (unchanged)" if has_pdf else None
        kind, _, process = item["gold"].partition(":")
        folder_manifest.append({"scenario_id": item["id"], "expected_sop": process or "none",
                                "expected_confidence_tier": {"offer": "high", "ask": "ambiguous"}.get(kind, "none"),
                                "notes": item["why"]})
    (SET_DIR / "manifest.json").write_text(json.dumps(folder_manifest, indent=2) + "\n")
    (OUT / "rewrites.json").write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {len(items)} items ({len(REWRITES)} ours, {len(AUDITOR)} auditor) to {OUT.relative_to(ROOT)}")


def load_items() -> list[dict]:
    return json.loads((OUT / "rewrites.json").read_text())


# -------------------------------------------------------------- deciders


def cmd_cedarbridge() -> None:
    sys.path.insert(0, str(AGENT))
    import data_loader  # noqa: E402  (their loader: pypdf text of the attachment)
    import matcher as cb_matcher  # noqa: E402
    import offline  # noqa: E402

    corpus = cb_matcher.load_corpus()
    rows = []
    for item in load_items():
        email = data_loader.load_scenario(str(SET_DIR / item["id"]))
        raw = offline.assess(email, corpus)
        d = cb_matcher.decide(raw, corpus)
        rows.append({"id": item["id"], "decision": d["decision"], "sop": d["matched_sop"] or d["recognized_sop"],
                     "detail": raw.get("reasoning")})
    (OUT / "results_cedarbridge.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(f"cedarbridge: {len(rows)} decisions written")


async def _encore(judge_name: str, concurrency: int) -> list[dict]:
    """The steps of encore.scenarios.run() for one judge, live mode, her steps "none", items in parallel."""
    from encore import matcher
    from encore import scenarios as sc
    from encore.judge import decide, make_judge

    judge = make_judge(judge_name)
    cfg, cols, thresholds, fitted = sc.load_fitted(judge.name)
    corpus = {s.id: s for s in sc.options(None, "none")}
    questions = matcher.match_questions(sc.options(None))
    scenarios = sc.load_scenarios(SET_DIR)
    gate = asyncio.Semaphore(concurrency)

    async def one(s: dict) -> dict:
        async with gate:
            state, context = s["state"], s["context"]
            recent = state["actions_in_the_last_minute"]
            decisions = await decide(judge, state, questions, cfg)
            verdict = matcher.match_verdict(decisions, thresholds)
            process = decisions[matcher.PROCESS]
            try:
                m, pending = await sc.live_moment(judge, state, context, recent, decisions, cols, thresholds, corpus, {})
                outcome, sop_id, reason = m.outcome, m.sop_id, m.reason
            except IndexError:
                # The live path asks the column questions with no options when the open attachment has no
                # table, and judge.top_and_margin fails on the empty answer. On the desk this moment raises
                # and shows no card, so it is scored as quiet and reported as an error.
                outcome, sop_id, reason = "quiet", verdict.sop_id, "ERROR: column question with no columns"
            print(f"  {s['id']:12s} {outcome:5s} {sop_id or '-':30s} {reason}", flush=True)
            return {"id": s["id"], "decision": outcome, "sop": ENCORE_ID.get(sop_id, sop_id), "detail": reason,
                    "top": ENCORE_ID.get(process.top, process.top), "p_top": round(process.p_top, 4),
                    "p_working": round(verdict.p_working, 4), "verdict": verdict.outcome,
                    "verdict_sop": ENCORE_ID.get(verdict.sop_id, verdict.sop_id), "pdf_error": s["pdf_error"]}

    rows = await asyncio.gather(*(one(s) for s in scenarios))
    aclose = getattr(judge, "aclose", None)
    if aclose:
        await aclose()
    print(f"judge {judge.name}, wording {sc.wording()}, settings {fitted.relative_to(ROOT)}, gate {thresholds.gate}, "
          f"include {thresholds.include}")
    return [r | {"settings": str(fitted.relative_to(ROOT)), "wording": sc.wording()} for r in rows]


def cmd_encore(judge_name: str, concurrency: int) -> None:
    sys.path.insert(0, str(ROOT))
    from encore.cli import load_env

    load_env()
    for key in [k for k in os.environ if k.startswith("LANGFUSE_")]:
        os.environ.pop(key)  # keep these runs out of the team's Langfuse project
    rows = asyncio.run(_encore(judge_name, concurrency))
    tag = os.getenv("ENCORE_RUN_TAG")  # a variant run never replaces the main results
    (OUT / f"results_{judge_name}{'_' + tag if tag else ''}.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(f"{judge_name}: {len(rows)} decisions written")


# ----------------------------------------------------------------- report

DECIDERS = [("cedarbridge", "Cedarbridge offline rules"), ("openai", "Encore + OpenAI judge (live path)"), ("stub", "Encore + keyword stub (live path)"),
            ("openai_verdict", "Encore + OpenAI, verdict only"), ("stub_verdict", "Encore + stub, verdict only")]
# The verdict-only rows are not separate runs: the same judge answers, scored at matcher.match_verdict, before
# the live desk checks (column questions, attachment open, values, MIN_ACTIONS). encore.scenarios --mode verdict.
VERDICT_OF = {"openai_verdict": "openai", "stub_verdict": "stub"}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if not n:
        return 0.0, 1.0
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def score(gold: str, decision: str, sop: str | None) -> dict:
    kind, _, process = gold.partition(":")
    got = f"offer:{sop}" if decision == "offer" else decision
    right = got == gold
    false_offer = decision == "offer" and not right
    missed = kind == "offer" and decision != "offer"
    return {"got": got, "right": right, "false_offer": false_offer, "missed_offer": missed}


def summarise(items: list[dict], results: dict[str, dict]) -> dict:
    def block(group: list[dict]) -> dict:
        n = len(group)
        k = sum(results[i["id"]]["right"] for i in group)
        lo, hi = wilson(k, n)
        return {"n": n, "right": k, "acc": round(k / n, 3) if n else None, "wilson95": [round(lo, 3), round(hi, 3)],
                "false_offers": sum(results[i["id"]]["false_offer"] for i in group),
                "missed_offers": sum(results[i["id"]]["missed_offer"] for i in group),
                "gold_offers": sum(i["gold"].startswith("offer") for i in group),
                "gold_not_offer": sum(not i["gold"].startswith("offer") for i in group)}

    orig = [i for i in items if i["group"] == "original"]
    ours = [i for i in items if i["group"] == "ours"]
    aud = [i for i in items if i["group"] == "auditor"]
    # Paired: rewrites whose gold equals the gold of their source (label kept) and whose source was right.
    kept = [i for i in ours if i["gold"] == next(o["gold"] for o in orig if o["id"] == i["src"])]
    src_right = [i for i in kept if results[i["src"]]["right"]]
    flips = sum(not results[i["id"]]["right"] for i in src_right)
    return {"originals": block(orig), "rewrites": block(ours), "auditor": block(aud),
            "per_kind": {k: block([i for i in ours if i["kind"] == k]) for k in KINDS[1:]},
            "flips": {"source_right_label_kept": len(src_right), "rewrite_wrong": flips}}


def cmd_report() -> None:
    items = load_items()
    by_id = {i["id"]: i for i in items}
    scored, summary = {}, {}
    available = [(name, label) for name, label in DECIDERS
                 if (OUT / f"results_{VERDICT_OF.get(name, name)}.json").exists()]
    for name, _ in available:
        rows = {r["id"]: r for r in json.loads((OUT / f"results_{VERDICT_OF.get(name, name)}.json").read_text())}
        if name in VERDICT_OF:
            rows = {i: r | {"decision": r["verdict"], "sop": r["verdict_sop"], "detail": "verdict only"} for i, r in rows.items()}
        scored[name] = {i: rows[i] | score(by_id[i]["gold"], rows[i]["decision"], rows[i]["sop"]) for i in by_id}
        summary[name] = summarise(items, scored[name])
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    per_item = [{"id": i["id"], "group": i["group"], "kind": i["kind"], "src": i["src"], "gold": i["gold"], "why": i["why"],
                 **{name: scored[name][i["id"]]["got"] for name in scored}} for i in items]
    (OUT / "per_item.json").write_text(json.dumps(per_item, indent=2) + "\n")
    figure(summary, available)
    for name, label in available:
        s = summary[name]
        o, r, a = s["originals"], s["rewrites"], s["auditor"]
        print(f"{label:28s} originals {o['right']}/{o['n']} [{o['wilson95'][0]:.2f}-{o['wilson95'][1]:.2f}]  "
              f"rewrites {r['right']}/{r['n']} [{r['wilson95'][0]:.2f}-{r['wilson95'][1]:.2f}]  "
              f"false offers {r['false_offers']}/{r['gold_not_offer'] + r['gold_offers']}  missed {r['missed_offers']}/{r['gold_offers']}  "
              f"auditor {a['right']}/{a['n']}  flips {s['flips']['rewrite_wrong']}/{s['flips']['source_right_label_kept']}")
        print("   per kind: " + ", ".join(f"{k} {v['right']}/{v['n']}" for k, v in s["per_kind"].items()))
    print("\nper item (gold | " + " | ".join(n for n, _ in available) + ")")
    for p in per_item:
        marks = "  ".join(f"{p[n]:<42s}{'ok ' if p[n] == p['gold'] else 'XX '}" for n, _ in available)
        print(f"{p['id']:12s} {p['kind']:13s} {p['gold']:42s} {marks}")


def figure(summary: dict, available: list[tuple[str, str]]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = {"cedarbridge": "#8a8f98", "openai": "#2a6fdb", "stub": "#e3a33b", "openai_verdict": "#2a6fdb",
              "stub_verdict": "#e3a33b"}
    kinds = KINDS
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(16, 6), gridspec_kw={"width_ratios": [4.0, 1.3]})
    width = 0.8 / max(len(available), 1)
    for j, (name, label) in enumerate(available):
        s = summary[name]
        blocks = [s["originals"]] + [s["per_kind"][k] for k in kinds[1:]]
        xs = [i + (j - (len(available) - 1) / 2) * width for i in range(len(kinds))]
        acc = [b["acc"] for b in blocks]
        lo = [b["acc"] - b["wilson95"][0] for b in blocks]
        hi = [b["wilson95"][1] - b["acc"] for b in blocks]
        hatch = name in VERDICT_OF
        ax.bar(xs, acc, width * 0.95, color="white" if hatch else colors[name], edgecolor=colors[name],
               hatch="////" if hatch else None, label=label, yerr=[lo, hi], capsize=2,
               error_kw={"elinewidth": 0.8, "ecolor": "#444"})
        for x, b in zip(xs, blocks):
            inside = not hatch and b["acc"] >= 0.12
            ax.text(x, 0.015 if inside else b["acc"] + 0.012, f"{b['right']}/{b['n']}", ha="center", va="bottom",
                    fontsize=6, rotation=90, color="white" if inside else "#333")
        r = s["rewrites"]
        bx.bar(j, r["false_offers"], 0.6, color="white" if hatch else colors[name], edgecolor=colors[name],
               hatch="////" if hatch else None)
        bx.text(j, r["false_offers"] + 0.1, f"{r['false_offers']} of {r['gold_not_offer'] + r['gold_offers']}", ha="center",
                va="bottom", fontsize=9)
    ax.set_xticks(range(len(kinds)))
    ax.set_xticklabels([KIND_LABEL[k] + (f"\n(n={summary[available[0][0]]['per_kind'][k]['n']})" if k != "original"
                                         else "\n(n=11)") for k in kinds], fontsize=8.5)
    ax.axvline(0.5, color="#bbb", lw=0.8, ls="--")
    ax.set_ylim(0, 1.08)
    ax.set_ylabel("accuracy (right decision and right process)")
    ax.set_title("Accuracy per perturbation kind (bars: Wilson 95% interval)", fontsize=11)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper center", fontsize=9, frameon=False, ncol=5,
               bbox_to_anchor=(0.5, 0.945))
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
        bx.spines[spine].set_visible(False)
    bx.set_xticks(range(len(available)))
    bx.set_xticklabels([label.replace(" (live path)", "\nlive path").replace("Encore + ", "Encore\n").replace(", verdict only", "\nverdict only")
                        .replace(" offline", "\noffline") for _, label in available], fontsize=7)
    bx.set_title("False offers on the 40 rewrites", fontsize=11)
    bx.set_ylabel("count")
    top = max(summary[n]["rewrites"]["false_offers"] for n, _ in available)
    bx.set_ylim(0, max(top + 1.5, 3))
    fig.suptitle("Same emails, reworded: 11 original scenarios and 40 hand-written rewrites", fontsize=12.5)
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    FIG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG, dpi=160)
    print(f"wrote {FIG.relative_to(ROOT)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["build", "cedarbridge", "encore", "report"])
    parser.add_argument("--judge", choices=["openai", "stub"], default="stub")
    parser.add_argument("--concurrency", type=int, default=6)
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.command == "build":
        cmd_build()
    elif args.command == "cedarbridge":
        cmd_cedarbridge()
    elif args.command == "encore":
        cmd_encore(args.judge, args.concurrency)
    else:
        cmd_report()
