"""Writes the fresh desk cases (split "fresh"): a second, untouched test set.

Usage: uv run python scripts/gen/make_fresh_cases.py [out_dir]   (default desk/data)

Nothing was tuned on these. They use their own carriers, staff, month and wording so that they
are not near copies of the tune and held-out cases: November 2026 statements read on 9 December,
by a different office. Every amount is computed here, so totals add up.
"""

from __future__ import annotations

import json
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from encore.sop import month_of, norm  # noqa: E402

SOPS = {p.stem: json.loads(p.read_text()) for p in (ROOT / "corpus").glob("*.json")}
CUES = {k: v["cues"] for k, v in SOPS.items()}

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "desk/data"
COMPANY = "Harbour Insurance Brokers"
TODAY = "2026-12-09"
MONTH = "2026-11"

CARRIERS = [
    {"name": "Fernhollow Assurance", "code": "FHA", "email": "agency@fernhollow.example", "rate": 11.5},
    {"name": "Kestrel Point Mutual", "code": "KPM", "email": "intermediaries@kestrelpoint.example", "rate": 12.0},
    {"name": "Bramblecote General", "code": "BCG", "email": "brokers@bramblecote.example", "rate": 10.5},
    {"name": "Sablewood Life", "code": "SWL", "email": "finance.team@sablewoodlife.example", "rate": 9.0},
    {"name": "Duncliff Underwriting", "code": "DCU", "email": "ledger@duncliffuw.example", "rate": 13.5},
    {"name": "Merrow Bay Insurance", "code": "MBI", "email": "partners@merrowbay.example", "rate": 12.5},
    {"name": "Hollins Reach Casualty", "code": "HRC", "email": "accounts@hollinsreach.example", "rate": 14.0},
    {"name": "Westmere Life", "code": "WML", "email": "broker.support@westmerelife.example", "rate": 10.0},
    {"name": "Corriemoor Marine", "code": "CMM", "email": "billing@corriemoor.example", "rate": 15.0},
    {"name": "Linnet Vale Indemnity", "code": "LVI", "email": "returns@linnetvale.example", "rate": 8.5},
]
BY_NAME = {c["name"]: c for c in CARRIERS}
STAFF = ["Rosalind Achebe", "Kwame Thorsen", "Lucia Ferreira", "Henrik Dahl", "Amara Singh"]


def d(text: str | float) -> Decimal:
    return Decimal(str(text))


def cents(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def plain(v: Decimal) -> str:
    return f"{cents(v):.2f}"


def grouped(v: Decimal) -> str:
    return f"{cents(v):,.2f}"


def dollars(v: Decimal) -> str:
    return "$" + grouped(v)


def rate_of(carrier: str) -> Decimal:
    return d(BY_NAME[carrier]["rate"])


def commission(carrier: str, premium: Decimal) -> Decimal:
    return cents(premium * rate_of(carrier) / 100)


def sum_of(values) -> Decimal:
    return cents(sum(values, Decimal("0")))


def attachment(filename: str, kind: str, columns: list[str], rows: list[list[str]], title_lines: list[str] | None = None,
               total_line: str = "") -> dict:
    return {"filename": filename, "kind": kind, "title_lines": title_lines or [], "columns": columns, "rows": rows,
            "total_line": total_line}


EMAIL_IDS = iter(range(3101, 3999))


def email(sender: str, subject: str, received: str, type_: str, body: str, files: list[dict] | None = None,
          address: str | None = None, unread: bool = True) -> dict:
    return {"id": f"msg-{next(EMAIL_IDS)}", "from": sender, "from_email": address or BY_NAME[sender]["email"],
            "subject": subject, "received": received, "unread": unread, "body": body, "type": type_,
            "attachments": files or []}


CASES: list[dict] = []


def add(case_id: str, work: dict, sop: str, expected: dict, hard: bool = False, unseen: bool = False,
        misleading: bool = False, ambiguous: bool = False) -> None:
    item = {"email_id": work["id"], "sop": sop, "hard": hard, "expected": expected}
    if unseen:
        item["unseen_header"] = True
    if misleading:
        item["misleading"] = True  # the subject points to another process on purpose
    if ambiguous:
        item["ambiguous"] = True  # two columns could hold one value; asking the person is right
    CASES.append({"case_id": case_id, "work": work, "item": item, "needs": []})


# ----------------------------------------------------- commission statements


def statement_rows(carrier: str, items: list[tuple[str, str, str]]) -> list[dict]:
    return [{"carrier": carrier, "month": MONTH, "policy_no": pol, "agent": agent, "premium": float(cents(d(prem))),
             "commission": float(commission(carrier, d(prem)))} for pol, agent, prem in items]


def recon_expected(carrier: str, rows: list[dict], mapping: dict) -> dict:
    return {"rows": rows, "mapping": mapping, "month": MONTH,
            "csv": f"commissions_{BY_NAME[carrier]['code'].lower()}_{MONTH}.csv",
            "total_commission": float(sum_of(d(r["commission"]) for r in rows)), "reply_to": carrier}


# R1. Plain and clear: the subject says what it is, CSV, headers past runs know.
KPM_ITEMS = [("KP-603114", "Rosalind Achebe", "1980.00"), ("KP-603187", "Henrik Dahl", "2735.40"),
             ("KP-603202", "Amara Singh", "860.00"), ("KP-603259", "Kwame Thorsen", "4120.00"),
             ("KP-603311", "Rosalind Achebe", "1545.75")]
KPM_ROWS = statement_rows("Kestrel Point Mutual", KPM_ITEMS)
KPM_CLASS = ["Household", "Commercial motor", "Household", "Shop and office", "Travel"]
KPM_STATEMENT = email(
    "Kestrel Point Mutual", "Statement of commission, November 2026", "2026-12-03 09:14", "commission_statement",
    "Hi all,\n\nYour November 2026 commission statement is attached as a spreadsheet export. We will pay the total "
    "with the usual mid-month transfer.\n\nThanks,\nGreta Lindholm\nIntermediary Accounts, Kestrel Point Mutual",
    [attachment("kestrel_point_2026-11.csv", "csv", ["Policy #", "Producer", "Class", "Written premium", "Comm."],
                [[r["policy_no"], r["agent"], cls, plain(d(r["premium"])), plain(d(r["commission"]))]
                 for r, cls in zip(KPM_ROWS, KPM_CLASS)])])
add("fresh-recon-kestrel-nov", KPM_STATEMENT, "commission_reconciliation",
    recon_expected("Kestrel Point Mutual", KPM_ROWS,
                   {"policy_no": "Policy #", "agent": "Producer", "premium": "Written premium", "commission": "Comm."}))

# R2. Typos in subject and body; still plainly a statement to a person.
FHA_ITEMS = [("FH/88-2041", "Lucia Ferreira", "3310.00"), ("FH/88-2077", "Kwame Thorsen", "1265.50"),
             ("FH/88-2093", "Amara Singh", "2048.00"), ("FH/88-2120", "Lucia Ferreira", "5402.20"),
             ("FH/88-2156", "Henrik Dahl", "978.00"), ("FH/88-2171", "Rosalind Achebe", "2210.00")]
FHA_ROWS = statement_rows("Fernhollow Assurance", FHA_ITEMS)
FHA_STATEMENT = email(
    "Fernhollow Assurance", "Novemebr comission statment", "2026-12-04 16:52", "commission_statement",
    "Hi there,\n\nAttatched is the comission statment for Novemebr, sorry it is a bit late this time. "
    "Payment goes out on the 15th as allways.\n\nCheers,\nOwen Pryce\nFernhollow Assurance",
    [attachment("FHA_stmt_1126.pdf", "pdf", ["Agent", "Policy No", "Start date", "Premium", "Commission"],
                [[r["agent"], r["policy_no"], f"2026-11-{3 + 4 * i:02d}", grouped(d(r["premium"])),
                  grouped(d(r["commission"]))] for i, r in enumerate(FHA_ROWS)],
                title_lines=["Fernhollow Assurance", "Agency commission statement", "Month: November 2026",
                             "Agency: Harbour Insurance Brokers"],
                total_line="Total commission: " + grouped(sum_of(d(r["commission"]) for r in FHA_ROWS)))])
add("fresh-recon-fernhollow-typo", FHA_STATEMENT, "commission_reconciliation",
    recon_expected("Fernhollow Assurance", FHA_ROWS,
                   {"policy_no": "Policy No", "agent": "Agent", "premium": "Premium", "commission": "Commission"}))

# R3. Vague subject, and the commission column has a header no past run used.
DCU_ITEMS = [("DU-77-4410", "Henrik Dahl", "2640.00"), ("DU-77-4438", "Amara Singh", "1190.00"),
             ("DU-77-4452", "Rosalind Achebe", "3875.60"), ("DU-77-4497", "Kwame Thorsen", "720.00"),
             ("DU-77-4503", "Lucia Ferreira", "4410.00")]
DCU_ROWS = statement_rows("Duncliff Underwriting", DCU_ITEMS)
DCU_STATEMENT = email(
    "Duncliff Underwriting", "Documents attached", "2026-12-05 11:20", "commission_statement",
    "Hello Harbour,\n\nAttached for November.\n\nBest,\nPetra Vasko\nDuncliff Underwriting",
    [attachment("DCU_2026-11_export.csv", "csv", ["Policy no.", "Broker", "Risk", "Premium (USD)", "Payout to agency"],
                [[r["policy_no"], r["agent"], risk, dollars(d(r["premium"])), dollars(d(r["commission"]))]
                 for r, risk in zip(DCU_ROWS, ["Cargo", "Liability", "Cargo", "Engineering", "Property"])]),
     attachment("DCU_cover_note.pdf", "pdf", ["Item", "Detail"],
                [["Period", "November 2026"], ["Lines", "5"], ["Transfer date", "16 December 2026"]],
                title_lines=["Duncliff Underwriting", "Cover note"])])
add("fresh-recon-duncliff-unseen", DCU_STATEMENT, "commission_reconciliation",
    recon_expected("Duncliff Underwriting", DCU_ROWS,
                   {"policy_no": "Policy no.", "agent": "Broker", "premium": "Premium (USD)",
                    "commission": "Payout to agency"}), hard=True, unseen=True)

# R4. The subject says invoice; the attachment is a commission statement.
MBI_ITEMS = [("MB-219904", "Kwame Thorsen", "1720.00"), ("MB-219931", "Lucia Ferreira", "2984.80"),
             ("MB-219960", "Henrik Dahl", "640.00"), ("MB-219987", "Amara Singh", "3355.00"),
             ("MB-220015", "Rosalind Achebe", "1402.40")]
MBI_ROWS = statement_rows("Merrow Bay Insurance", MBI_ITEMS)
MBI_STATEMENT = email(
    "Merrow Bay Insurance", "Your November invoice pack", "2026-12-02 14:05", "commission_statement",
    "Dear Harbour,\n\nAttached is the November invoice pack. Please process it the usual way before the "
    "15th and shout if any line looks wrong.\n\nKind regards,\nIsla Montrose\nMerrow Bay Insurance",
    [attachment("MBI-PK-1126.pdf", "pdf", ["PolicyID", "Producer", "Product", "GWP", "Comm amt"],
                [[r["policy_no"], r["agent"], prod, grouped(d(r["premium"])), grouped(d(r["commission"]))]
                 for r, prod in zip(MBI_ROWS, ["Landlord", "Fleet", "Landlord", "Contractors", "Home"])],
                title_lines=["Merrow Bay Insurance", "Producer commission summary", "Period 2026-11"],
                total_line="Total comm amt: " + grouped(sum_of(d(r["commission"]) for r in MBI_ROWS)))])
add("fresh-recon-merrow-invoice-subject", MBI_STATEMENT, "commission_reconciliation",
    recon_expected("Merrow Bay Insurance", MBI_ROWS,
                   {"policy_no": "PolicyID", "agent": "Producer", "premium": "GWP", "commission": "Comm amt"}),
    hard=True, misleading=True)

# A1. Ambiguous: two commission columns, gross and net of a platform fee. The clerk books the net.
HRC_ITEMS = [("HR-50-118", "Amara Singh", "2200.00"), ("HR-50-131", "Henrik Dahl", "3150.00"),
             ("HR-50-149", "Lucia Ferreira", "1480.00"), ("HR-50-162", "Rosalind Achebe", "2760.00"),
             ("HR-50-177", "Kwame Thorsen", "905.00")]
HRC_FEE = Decimal("0.75")  # platform fee in percent of premium, taken off the gross commission
HRC_ROWS = []
HRC_CELLS = []
for pol, agent, prem in HRC_ITEMS:
    gross = commission("Hollins Reach Casualty", d(prem))
    net = cents(gross - cents(d(prem) * HRC_FEE / 100))
    HRC_ROWS.append({"carrier": "Hollins Reach Casualty", "month": MONTH, "policy_no": pol, "agent": agent,
                     "premium": float(d(prem)), "commission": float(net)})
    HRC_CELLS.append([pol, agent, plain(d(prem)), plain(gross), plain(net)])
HRC_STATEMENT = email(
    "Hollins Reach Casualty", "Commission run 2026-11", "2026-12-04 10:40", "commission_statement",
    "Good morning,\n\nHere is the November commission run for Harbour.\n\nRegards,\nMilo Hargreaves\n"
    "Broker Accounts, Hollins Reach Casualty",
    [attachment("hollins_commission_run_2026-11.csv", "csv",
                ["Policy no.", "Agent", "Premium", "Gross earnings", "Net earnings"], HRC_CELLS)])
add("fresh-ambig-recon-hollins-two-commissions", HRC_STATEMENT, "commission_reconciliation",
    recon_expected("Hollins Reach Casualty", HRC_ROWS,
                   {"policy_no": "Policy no.", "agent": "Agent", "premium": "Premium",
                    "commission": "Net earnings"}), unseen=True, ambiguous=True)

# ---------------------------------------------------------- premium invoices


def invoice_expected(carrier: str, items: list[tuple[str, str]], due: list[str], mapping: dict) -> dict:
    return {"rows": [{"carrier": carrier, "invoice_no": inv, "amount": float(d(amount)), "due_date": dd}
                     for (inv, amount), dd in zip(items, due)],
            "mapping": mapping, "month": MONTH, "reply_to": carrier}


# I1. Clear invoices.
SWL_ITEMS = [("SW-INV-40211", "1840.00"), ("SW-INV-40212", "2675.25"), ("SW-INV-40213", "990.00"),
             ("SW-INV-40214", "3120.50")]
SWL_DUE = ["2026-12-18", "2026-12-18", "2026-12-23", "2026-12-23"]
SWL_INVOICE = email(
    "Sablewood Life", "Premium invoices for November 2026", "2026-12-01 15:33", "premium_invoice",
    "Hello,\n\nPlease find our invoices for the November premiums you collected on our behalf. Two fall due on "
    "18 December and two on 23 December.\n\nMany thanks,\nRuth Abernethy\nFinance Team, Sablewood Life",
    [attachment("sablewood_invoices_2026-11.pdf", "pdf", ["Invoice #", "Policyholder", "Amount due", "Due date"],
                [[inv, holder, grouped(d(a)), dd] for (inv, a), holder, dd in
                 zip(SWL_ITEMS, ["Okonedo Family Trust", "Brennan Joinery", "Halcyon Yoga Studio", "Varga Dental"],
                     SWL_DUE)],
                title_lines=["Sablewood Life", "Premium invoices", "Billing period 2026-11"],
                total_line="Total amount due: " + grouped(sum_of(d(a) for _, a in SWL_ITEMS)))])
add("fresh-invoice-sablewood-nov", SWL_INVOICE, "premium_invoice",
    invoice_expected("Sablewood Life", SWL_ITEMS, SWL_DUE,
                     {"invoice_no": "Invoice #", "amount": "Amount due", "due_date": "Due date"}))

# I2. Vague subject, and the amount column has a header no past run used.
HRC_INV = [("HRC-8841", "2310.00"), ("HRC-8842", "4075.80"), ("HRC-8843", "1560.00"), ("HRC-8844", "2895.00"),
           ("HRC-8845", "1218.40")]
HRC_DUE = ["2026-12-21"] * 3 + ["2026-12-28"] * 2
HRC_INVOICE = email(
    "Hollins Reach Casualty", "Documents attached", "2026-12-07 09:02", "premium_invoice",
    "Hi,\n\nThe November file is attached.\n\nThanks,\nMilo Hargreaves\nHollins Reach Casualty",
    [attachment("HRC_batch_2026-11.csv", "csv", ["Invoice number", "Insured", "Sum owing", "Due"],
                [[inv, ins, plain(d(a)), dd] for (inv, a), ins, dd in
                 zip(HRC_INV, ["Pemberton Cycles", "Arkwright Storage", "Caddick & Sons", "Northgate Florist",
                               "Ilsley Builders"], HRC_DUE)],
                total_line="Total: " + plain(sum_of(d(a) for _, a in HRC_INV)))])
add("fresh-invoice-hollins-vague-unseen", HRC_INVOICE, "premium_invoice",
    invoice_expected("Hollins Reach Casualty", HRC_INV, HRC_DUE,
                     {"invoice_no": "Invoice number", "amount": "Sum owing", "due_date": "Due"}),
    hard=True, unseen=True)

# I3. The subject talks about commission; the attachment is a set of premium invoices.
CMM_INV = [("CM-5520", "6240.00"), ("CM-5521", "3385.50"), ("CM-5522", "1975.00")]
CMM_DUE = ["2026-12-30", "2026-12-30", "2027-01-06"]
CMM_INVOICE = email(
    "Corriemoor Marine", "November commission paperwork", "2026-12-03 17:48", "premium_invoice",
    "Hello,\n\nHere is the November paperwork for your commission run on the hull and cargo book. Any "
    "questions, give me a ring.\n\nRegards,\nFinlay Rourke\nCorriemoor Marine",
    [attachment("corriemoor_1126.pdf", "pdf", ["Invoice no.", "Vessel", "Balance due", "Pay by"],
                [[inv, vessel, dollars(d(a)), dd] for (inv, a), vessel, dd in
                 zip(CMM_INV, ["MV Saltire Dawn", "FV Grey Heron", "SV Wren"], CMM_DUE)],
                title_lines=["Corriemoor Marine", "Hull and cargo premiums collected", "November 2026",
                             "Customer: Harbour Insurance Brokers"],
                total_line="Balance due in total: " + dollars(sum_of(d(a) for _, a in CMM_INV)))])
add("fresh-invoice-corriemoor-commission-subject", CMM_INVOICE, "premium_invoice",
    invoice_expected("Corriemoor Marine", CMM_INV, CMM_DUE,
                     {"invoice_no": "Invoice no.", "amount": "Balance due", "due_date": "Pay by"}),
    hard=True, misleading=True)

# ----------------------------------------------------------------- clawbacks


def clawback_expected(carrier: str, items: list[tuple[str, Decimal]], mapping: dict) -> dict:
    return {"rows": [{"carrier": carrier, "month": MONTH, "policy_no": pol, "amount": float(a)} for pol, a in items],
            "mapping": mapping, "month": MONTH}


# C1. Clear cancellation notice.
WML_CANCEL = [("WL-310772", "Kwame Thorsen", "2026-11-04", "1840.00"), ("WL-310805", "Amara Singh", "2026-11-12", "925.00"),
              ("WL-310839", "Rosalind Achebe", "2026-11-19", "2410.60"), ("WL-310851", "Henrik Dahl", "2026-11-27", "1305.00")]
WML_BACK = [(pol, commission("Westmere Life", d(prem))) for pol, _a, _dt, prem in WML_CANCEL]
WML_NOTICE = email(
    "Westmere Life", "Cancelled policies, November 2026", "2026-12-02 10:11", "cancellation_notice",
    "Dear Harbour team,\n\nFour policies placed through you were cancelled during November 2026. The commission we "
    "paid on them will be deducted from the December payment; the list is attached.\n\nKind regards,\n"
    "Hamish Okoro\nBroker Support, Westmere Life",
    [attachment("westmere_cancelled_2026-11.csv", "csv",
                ["Policy no.", "Agent", "Cancelled", "Premium refunded", "Clawback amount"],
                [[pol, ag, dt, plain(d(prem)), plain(back)] for (pol, ag, dt, prem), (_p, back) in
                 zip(WML_CANCEL, WML_BACK)]),
     attachment("westmere_letter_1126.pdf", "pdf", ["Section", "Text"],
                [["Basis", "Commission is returned in full for policies cancelled in the first year."],
                 ["Deduction", "From the December payment run."]],
                title_lines=["Westmere Life", "Letter to Harbour Insurance Brokers", "2 December 2026"])])
add("fresh-clawback-westmere-nov", WML_NOTICE, "commission_clawback",
    clawback_expected("Westmere Life", WML_BACK, {"policy_no": "Policy no.", "amount": "Clawback amount"}))

# C2. A reply thread whose subject still says "statement"; the new message is about lapsed policies.
BCG_CANCEL = [("BC-71-0093", "3020.00"), ("BC-71-0118", "1475.40"), ("BC-71-0126", "2260.00")]
BCG_BACK = [(pol, commission("Bramblecote General", d(prem))) for pol, prem in BCG_CANCEL]
BCG_THREAD = email(
    "Bramblecote General", "Re: Re: November statement", "2026-12-05 13:37", "cancellation_notice",
    "Hi Lucia,\n\nOne more thing on November: three of the policies on that statement lapsed for non-payment "
    "before the first instalment, so the commission on them comes back to us. I have attached the list with the "
    "amounts we will net off next month.\n\nBest,\nTobias Wrenfield\nBramblecote General\n\n"
    "> From: Lucia Ferreira\n> Thanks Tobias, the November statement is booked on our side.\n>\n"
    "> From: Tobias Wrenfield\n> Hi Lucia, the November statement is attached.",
    [attachment("bramblecote_lapses_2026-11.csv", "csv",
                ["Policy #", "Insured", "Lapsed on", "Commission paid", "Return due"],
                [[pol, ins, dt, plain(back), plain(back)] for (pol, _p), (_q, back), ins, dt in
                 zip(BCG_CANCEL, BCG_BACK, ["Dorrit Bakehouse", "Quayle Optics", "Larkspur Lodge"],
                     ["2026-11-08", "2026-11-14", "2026-11-21"])])])
add("fresh-clawback-bramblecote-thread", BCG_THREAD, "commission_clawback",
    clawback_expected("Bramblecote General", BCG_BACK, {"policy_no": "Policy #", "amount": "Return due"}))

# A2. Ambiguous: a pro-rata and a full clawback column, and nothing says which applies. The clerk logs the pro rata.
KPM_CANCEL = [("KP-602840", "2450.00", Decimal("0.75")), ("KP-602877", "1310.00", Decimal("0.5")),
              ("KP-602915", "3640.00", Decimal("0.25"))]
KPM_BACK, KPM_CELLS = [], []
for pol, prem, share in KPM_CANCEL:
    full = commission("Kestrel Point Mutual", d(prem))
    pro = cents(full * share)
    KPM_BACK.append((pol, pro))
    KPM_CELLS.append([pol, f"2026-11-{10 + len(KPM_CELLS) * 7:02d}", plain(d(prem)), plain(pro), plain(full)])
KPM_NOTICE = email(
    "Kestrel Point Mutual", "Cancellations in November", "2026-12-06 15:20", "cancellation_notice",
    "Hi all,\n\nThree November cancellations are listed in the attached file, with the commission that comes back "
    "to us.\n\nThanks,\nGreta Lindholm\nIntermediary Accounts, Kestrel Point Mutual",
    [attachment("kestrel_cancellations_2026-11.csv", "csv",
                ["Policy no.", "Cancelled on", "Annual premium", "To return (pro rata)", "To return (full)"], KPM_CELLS)])
add("fresh-ambig-clawback-kestrel-two-amounts", KPM_NOTICE, "commission_clawback",
    clawback_expected("Kestrel Point Mutual", KPM_BACK, {"policy_no": "Policy no.", "amount": "To return (pro rata)"}),
    unseen=True, ambiguous=True)

# ------------------------------------------------------------------ disputes


def dispute_expected(carrier: str, items: list[tuple[str, Decimal]], mapping: dict) -> dict:
    return {"rows": [{"carrier": carrier, "month": MONTH, "policy_no": pol, "amount": float(a)} for pol, a in items],
            "mapping": mapping, "month": MONTH}


def dispute_cells(items: list[tuple[str, str, str]]) -> tuple[list[list[str]], list[tuple[str, Decimal]]]:
    cells, rows = [], []
    for pol, ours, theirs in items:
        diff = cents(d(ours) - d(theirs))
        cells.append([pol, plain(d(ours)), plain(d(theirs)), plain(diff)])
        rows.append((pol, diff))
    return cells, rows


# D1. Clear dispute.
SWL_DISP_CELLS, SWL_DISP = dispute_cells([("SW-77120", "248.40", "220.80"), ("SW-77158", "312.00", "273.00"),
                                          ("SW-77203", "96.30", "85.60")])
SWL_DISPUTE = email(
    "Sablewood Life", "Discrepancy in booked commission for November", "2026-12-04 12:26", "dispute_reply",
    "Hello,\n\nOur reconciliation shows that for three November policies the commission you booked is higher than "
    "what we hold. The policies are all still in force; we just disagree on the rate. Could you look into the "
    "attached list?\n\nMany thanks,\nRuth Abernethy\nFinance Team, Sablewood Life",
    [attachment("sablewood_discrepancies_2026-11.csv", "csv", ["Policy No", "Booked by you", "Our figure", "Variance"],
                SWL_DISP_CELLS)])
add("fresh-dispute-sablewood-nov", SWL_DISPUTE, "commission_dispute",
    dispute_expected("Sablewood Life", SWL_DISP, {"policy_no": "Policy No", "amount": "Variance"}))

# D2. The subject says cancellation; the attachment is two figures side by side.
FHA_DISP_CELLS, FHA_DISP = dispute_cells([("FH/88-1904", "410.55", "357.00"), ("FH/88-1932", "188.60", "164.00"),
                                          ("FH/88-1958", "527.85", "459.00"), ("FH/88-1977", "92.00", "80.00")])
FHA_DISPUTE = email(
    "Fernhollow Assurance", "Following up on the cancellation notice", "2026-12-07 14:58", "dispute_reply",
    "Hi there,\n\nAs promised, the file for November is attached.\n\nCheers,\nOwen Pryce\nFernhollow Assurance",
    [attachment("FHA_1126_check.pdf", "pdf", ["Policy #", "Harbour booked", "Fernhollow figure", "Diff."],
                FHA_DISP_CELLS, title_lines=["Fernhollow Assurance", "Commission check", "Month: November 2026"],
                total_line="Total diff.: " + plain(sum_of(a for _, a in FHA_DISP)))])
add("fresh-dispute-fernhollow-cancellation-subject", FHA_DISPUTE, "commission_dispute",
    dispute_expected("Fernhollow Assurance", FHA_DISP, {"policy_no": "Policy #", "amount": "Diff."}),
    hard=True, misleading=True)

# D3. A reply thread, and the difference column has a header no past run used.
MBI_DISP_CELLS, MBI_DISP = dispute_cells([("MB-219610", "275.00", "231.00"), ("MB-219655", "405.50", "340.62"),
                                          ("MB-219702", "150.00", "126.00")])
MBI_THREAD = email(
    "Merrow Bay Insurance", "Re: November figures", "2026-12-08 11:09", "dispute_reply",
    "Hi Henrik,\n\nWe went through your November booking line by line. On the three policies in the attached sheet "
    "your number is above ours, because those risks sit on our 10.5% scale rather than 12.5%. All three remain in "
    "force. Let me know how you want to settle it.\n\nKind regards,\nIsla Montrose\nMerrow Bay Insurance\n\n"
    "> From: Henrik Dahl\n> Hi Isla, can you send me your November figures for the three Westbury risks?",
    [attachment("merrow_nov_compare_2026-11.csv", "csv", ["Policy no.", "Harbour", "Merrow Bay", "Shortfall"],
                MBI_DISP_CELLS)])
add("fresh-dispute-merrow-thread-unseen", MBI_THREAD, "commission_dispute",
    dispute_expected("Merrow Bay Insurance", MBI_DISP, {"policy_no": "Policy no.", "amount": "Shortfall"}),
    unseen=True)

# D4. Reads like a quick question that only needs a reply; the attachment is two figures side by side.
CMM_DISP_CELLS, CMM_DISP = dispute_cells([("CM-4502", "882.00", "735.00"), ("CM-4517", "516.75", "430.62"),
                                          ("CM-4533", "1104.00", "920.00")])
CMM_QUESTION = email(
    "Corriemoor Marine", "Quick question on three November risks", "2026-12-08 15:41", "dispute_reply",
    "Hello,\n\nCould you confirm what you have down for the three hull risks in the attached? Our numbers come out "
    "lower than yours and none of them has been cancelled.\n\nRegards,\nFinlay Rourke\nCorriemoor Marine",
    [attachment("corriemoor_check_2026-11.csv", "csv", ["Policy no.", "Booked by you", "Our figure", "Difference"],
                CMM_DISP_CELLS)])
add("fresh-dispute-corriemoor-question-lookalike", CMM_QUESTION, "commission_dispute",
    dispute_expected("Corriemoor Marine", CMM_DISP, {"policy_no": "Policy no.", "amount": "Difference"}),
    misleading=True)

# ---------------------------------------------------------------- onboarding


def onboarding_expected(name: str, code: str, contact: str, mapping: dict) -> dict:
    return {"rows": [{"name": name, "code": code, "contact_email": contact}], "mapping": mapping, "month": MONTH}


# O1. Clear set-up request.
AGM_ONBOARD = email(
    "Ashgrove Mutual", "Ashgrove Mutual: welcome pack and set-up details", "2026-12-01 09:30", "onboarding",
    "Dear colleagues,\n\nNow that the agency agreement is signed, here are the details you need to set Ashgrove "
    "Mutual up as a new carrier. Our first policies through you should start in January.\n\nWarm regards,\n"
    "Celia Marchetti\nAgency Development, Ashgrove Mutual",
    [attachment("ashgrove_setup_2026-11.pdf", "pdf", ["Registered name", "Carrier ID", "Email", "Agreed rate"],
                [["Ashgrove Mutual", "AGM", "statements@ashgrovemutual.example", "11.0%"]],
                title_lines=["Ashgrove Mutual", "New agency set-up form", "Signed 2026-11-28"])],
    address="agency.dev@ashgrovemutual.example")
add("fresh-onboarding-ashgrove", AGM_ONBOARD, "carrier_onboarding",
    onboarding_expected("Ashgrove Mutual", "AGM", "statements@ashgrovemutual.example",
                        {"name": "Registered name", "code": "Carrier ID", "contact_email": "Email"}))

# O2. Vague subject, and the name column has a header no past run used.
QHI_ONBOARD = email(
    "Quarrington Hill Insurance", "Documents attached", "2026-12-03 13:12", "onboarding",
    "Hello,\n\nAttached as discussed.\n\nRegards,\nDaniel Okwuosa\nQuarrington Hill Insurance",
    [attachment("QHI_form_2026-11.csv", "csv", ["Insurer", "Code", "Accounts email", "Licence no.", "Region"],
                [["Quarrington Hill Insurance", "QHI", "accounts@quarringtonhill.example", "LIC-8820315", "North West"]])],
    address="d.okwuosa@quarringtonhill.example")
add("fresh-onboarding-quarrington-vague-unseen", QHI_ONBOARD, "carrier_onboarding",
    onboarding_expected("Quarrington Hill Insurance", "QHI", "accounts@quarringtonhill.example",
                        {"name": "Insurer", "code": "Code", "contact_email": "Accounts email"}), hard=True, unseen=True)

# O3. The subject says invoicing; the attachment is a new carrier's details sheet.
GSS_ONBOARD = email(
    "Gullstone Specialty", "Our invoicing details", "2026-12-05 16:03", "onboarding",
    "Hello Harbour,\n\nOur invoicing details are attached. Please use them for everything you invoice to us "
    "or pay to us from now on.\n\nBest wishes,\nMarta Szabo\nGullstone Specialty",
    [attachment("gullstone_form_2026-11.pdf", "pdf",
                ["Legal name", "Short code", "Statements email", "Invoicing address"],
                [["Gullstone Specialty", "GSS", "statements@gullstone.example", "4 Quarry Lane, Stourport"]],
                title_lines=["Gullstone Specialty", "Carrier record", "Prepared 2026-11-30"])],
    address="m.szabo@gullstone.example")
add("fresh-onboarding-gullstone-invoicing-subject", GSS_ONBOARD, "carrier_onboarding",
    onboarding_expected("Gullstone Specialty", "GSS", "statements@gullstone.example",
                        {"name": "Legal name", "code": "Short code", "contact_email": "Statements email"}),
    hard=True, misleading=True)

# ------------------------------------------------------- information requests

DCU_QUESTION = email(
    "Duncliff Underwriting", "Remittance address still current?", "2026-12-02 11:47", "information_request",
    "Hello Harbour,\n\nBefore we send the December remittance: can you confirm the remittance address and account we "
    "have on file for you are still the right ones?\n\nBest,\nPetra Vasko\nLedger Team, Duncliff Underwriting")
add("fresh-inforeq-duncliff-remittance", DCU_QUESTION, "information_request", {})

WML_THREAD = email(
    "Westmere Life", "Re: Contact for your account", "2026-12-04 09:51", "information_request",
    "Hi Amara,\n\nThanks for coming back to me. Just to close this off: is Henrik Dahl still the person we should "
    "contact about your account from January, or has that changed? A one-line reply is fine.\n\nKind regards,\n"
    "Hamish Okoro\nBroker Support, Westmere Life\n\n> From: Amara Singh\n> Hi Hamish, happy to help, what do you "
    "need?",
    unread=False)
add("fresh-inforeq-westmere-thread", WML_THREAD, "information_request", {})

SWL_QUESTION = email(
    "Sablewood Life", "Qucik check on you're bank detials", "2026-12-08 10:25", "information_request",
    "Hi,\n\nWe are tidying up our records befor year end. Are the bank detials we hold for Harbour stil correct? "
    "Nothing else needed, just a yes or no.\n\nThx,\nRuth Abernethy\nSablewood Life")
add("fresh-inforeq-sablewood-typo", SWL_QUESTION, "information_request", {})

# -------------------------------------------------------------- no process

NEWS = email(
    "Underwriting Weekly", "Commission caps, invoice fraud and a cancellation surge", "2026-12-08 07:15", "newsletter",
    "Underwriting Weekly\n\n1. Regulator floats a cap on commission for add-on cover.\n2. Fake invoice scams target "
    "broker payables teams before Christmas.\n3. Motor cancellations up 9% on the year.\n4. Diary: broker awards, "
    "21 January.\n\nYou are receiving this because you signed up at underwritingweekly.example. Unsubscribe any time.",
    address="news@underwritingweekly.example")
add("fresh-none-newsletter", NEWS, "none", {})

HR_NOTE = email(
    "Harbour People Team", "Holiday cover for the finance desk", "2026-12-07 12:00", "newsletter",
    "Hi all,\n\nAttached is who covers the desk over the holidays. Please check your days and tell us by Friday "
    "if anything is wrong.\n\nThanks,\nHarbour People Team",
    [attachment("holiday_cover_dec_2026.csv", "csv", ["Name", "Off from", "Back on", "Covered by"],
                [["Lucia Ferreira", "2026-12-22", "2027-01-05", "Henrik Dahl"],
                 ["Kwame Thorsen", "2026-12-24", "2026-12-29", "Amara Singh"],
                 ["Rosalind Achebe", "2026-12-29", "2027-01-02", "Lucia Ferreira"]])],
    address="people@harbourbrokers.example")
add("fresh-none-hr-holiday-cover", HR_NOTE, "none", {})

AUTO = email(
    "Corriemoor Marine", "Automatic reply: Commission statement November 2026", "2026-12-06 18:22", "newsletter",
    "Thank you for your message. I am out of the office until 14 December with limited access to messages. "
    "For anything urgent please call our main line.\n\nFinlay Rourke\nCorriemoor Marine")
add("fresh-none-auto-reply", AUTO, "none", {})

# ------------------------------------------------------------------ detours
# The clerk does not always go straight from the email to its attachment. These cases add a detour: a look
# at another email first, a second attachment opened first, or a trip to Sheets or the ERP before the file.
# Each detour is a list of plain clicks the scripted clerk runs; "before" runs before the email is opened,
# "after_email" between opening the email and opening its attachment.


def name_of(e: dict) -> str:
    return f"{e['from']} \u2014 {e['subject']}"


def peek(e: dict, open_file: bool = False) -> list[list[str]]:
    clicks = [["click", "button", name_of(e)]]
    if open_file:
        clicks.append(["click", "button", f"Open {e['attachments'][0]['filename']}"])
    return clicks + [["click", "button", "Back to inbox"]]


def tools(*names: str) -> list[list[str]]:
    return [["click", "button", n] for n in names] + [["click", "button", "Mail"]]


def second_file(e: dict) -> list[list[str]]:
    return [["click", "button", f"Open {e['attachments'][1]['filename']}"]]


DETOURS = {
    "fresh-recon-kestrel-nov": ({"before": peek(NEWS)}, [NEWS]),
    "fresh-recon-fernhollow-typo": ({"after_email": tools("Sheets", "Commission tracker")}, []),
    "fresh-recon-duncliff-unseen": ({"after_email": second_file(DCU_STATEMENT)}, []),
    "fresh-invoice-sablewood-nov": ({"after_email": tools("ERP", "Payables")}, []),
    "fresh-invoice-hollins-vague-unseen": ({"before": peek(HR_NOTE, open_file=True)}, [HR_NOTE]),
    "fresh-clawback-westmere-nov": ({"after_email": second_file(WML_NOTICE)}, []),
    "fresh-dispute-sablewood-nov": ({"after_email": tools("Sheets", "Disputes log")}, []),
    "fresh-onboarding-ashgrove": ({"before": peek(AUTO), "after_email": tools("ERP", "Carriers")}, [AUTO]),
    "fresh-inforeq-duncliff-remittance": ({"before": peek(NEWS)}, [NEWS]),
}
for c in CASES:
    if c["case_id"] in DETOURS:
        c["item"]["detour"], c["needs"] = DETOURS[c["case_id"]]

# ------------------------------------------------------------- desk state

TRACKER = [
    {"carrier": "Westmere Life", "month": "2026-10", "policy_no": "WL-309914", "agent": "Amara Singh", "premium": 2140.0,
     "commission": 214.0},
    {"carrier": "Westmere Life", "month": "2026-10", "policy_no": "WL-309962", "agent": "Henrik Dahl", "premium": 1385.0,
     "commission": 138.5},
    {"carrier": "Kestrel Point Mutual", "month": "2026-10", "policy_no": "KP-602840", "agent": "Kwame Thorsen",
     "premium": 2450.0, "commission": 294.0},
    {"carrier": "Kestrel Point Mutual", "month": "2026-10", "policy_no": "KP-602877", "agent": "Lucia Ferreira",
     "premium": 1310.0, "commission": 157.2},
    {"carrier": "Sablewood Life", "month": "2026-10", "policy_no": "SW-77120", "agent": "Rosalind Achebe",
     "premium": 2208.0, "commission": 198.72},
    {"carrier": "Sablewood Life", "month": "2026-10", "policy_no": "SW-77158", "agent": "Amara Singh",
     "premium": 2730.0, "commission": 245.7},
    {"carrier": "Bramblecote General", "month": "2026-11", "policy_no": "BC-71-0093", "agent": "Lucia Ferreira",
     "premium": 3020.0, "commission": 317.1},
    {"carrier": "Bramblecote General", "month": "2026-11", "policy_no": "BC-71-0118", "agent": "Kwame Thorsen",
     "premium": 1475.4, "commission": 154.92},
    {"carrier": "Bramblecote General", "month": "2026-11", "policy_no": "BC-71-0126", "agent": "Henrik Dahl",
     "premium": 2260.0, "commission": 237.3},
    {"carrier": "Linnet Vale Indemnity", "month": "2026-10", "policy_no": "LV-2290-11", "agent": "Rosalind Achebe",
     "premium": 2785.0, "commission": 236.73},
    {"carrier": "Merrow Bay Insurance", "month": "2026-10", "policy_no": "MB-219610", "agent": "Henrik Dahl",
     "premium": 2200.0, "commission": 275.0},
]
DISPUTES = [
    {"carrier": "Duncliff Underwriting", "month": "2026-10", "policy_no": "DU-77-4102", "issue": "Policy missing from statement",
     "amount": 118.8},
    {"carrier": "Corriemoor Marine", "month": "2026-10", "policy_no": "CM-4471", "issue": "Commission paid twice",
     "amount": 402.0},
]
PAYABLES = [
    {"carrier": "Sablewood Life", "invoice_no": "SW-INV-39870", "amount": 2210.0, "due_date": "2026-11-20", "status": "Paid"},
    {"carrier": "Corriemoor Marine", "invoice_no": "CM-5391", "amount": 5480.0, "due_date": "2026-11-28", "status": "Paid"},
    {"carrier": "Hollins Reach Casualty", "invoice_no": "HRC-8790", "amount": 1945.0, "due_date": "2026-12-14",
     "status": "Scheduled"},
    {"carrier": "Linnet Vale Indemnity", "invoice_no": "LVI-1180", "amount": 760.0, "due_date": "2026-12-19", "status": "Open"},
]
SCHEDULED = [p for p in PAYABLES if p["status"] == "Scheduled"]


def inbox_name(e: dict) -> str:
    return f"{e['from']} — {e['subject']}"


def inbox_for(i: int) -> list[dict]:
    """The work email and eight others from the fresh set, rotated so each inbox mixes kinds."""
    work = CASES[i]["work"]
    chosen = [work] + CASES[i]["needs"]
    order = CASES[i + 1:] + CASES[:i]
    step = 3  # spread over the list rather than taking neighbours, which share a process
    picks = [order[(k * step) % len(order)] for k in range(len(order))]
    for other in dict((c["case_id"], c) for c in picks).values():
        e = other["work"]
        names = [inbox_name(x).lower() for x in chosen]
        if any(inbox_name(e).lower() in n or n in inbox_name(e).lower() for n in names):
            continue
        chosen.append(e)
        if len(chosen) == 9:
            break
    return sorted(chosen, key=lambda e: e["received"], reverse=True)


def check(case: dict) -> None:
    work = next(e for e in case["emails"] if e["id"] == case["work_item"]["email_id"])
    for e in case["emails"]:
        assert len(inbox_name(e)) <= 80, inbox_name(e)
        for text in [inbox_name(e)] + [a["filename"] for a in e["attachments"]]:
            for word in ("mail", "sheets", "erp"):
                assert word not in text.lower(), (case["case_id"], text)
    item = case["work_item"]
    if item["hard"] and not item.get("misleading"):
        # Subject, body and file names give no cue word of any process: only the attachment's content tells.
        told = " ".join([work["subject"], work["body"]] + [a["filename"] for a in work["attachments"]]).lower()
        hits = [cue for cues in CUES.values() for cue in cues if cue in told]
        assert not hits, (case["case_id"], hits)
    if item.get("unseen_header"):
        a = work["attachments"][0]
        sop = SOPS[item["sop"]]
        for field in sop["row_fields"]:
            header = item["expected"]["mapping"][field["id"]]
            if header in field["seen_as"]:
                continue
            low = header.lower()
            assert not [cue for cues in CUES.values() for cue in cues if cue in low], (case["case_id"], header)
            assert all(norm(header) != norm(h) for f in sop["row_fields"] for h in f["seen_as"]), header
    exp = case["work_item"]["expected"]
    if "month" in exp:
        a = work["attachments"][0]
        seen = month_of(a["title_lines"] + [a["filename"], work["subject"]])
        assert seen == exp["month"], (case["case_id"], seen)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for i, c in enumerate(CASES):
        case = {"case_id": c["case_id"], "company": COMPANY, "today": TODAY, "split": "fresh", "carriers": CARRIERS,
                "emails": inbox_for(i), "tracker_rows": TRACKER, "disputes": DISPUTES, "payables": PAYABLES,
                "scheduled_payments": SCHEDULED, "work_item": c["item"]}
        check(case)
        (OUT / f"{c['case_id']}.json").write_text(json.dumps(case, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{c['case_id']:<48} {c['item']['sop']:<26} {len(case['emails'])} emails")


if __name__ == "__main__":
    main()
