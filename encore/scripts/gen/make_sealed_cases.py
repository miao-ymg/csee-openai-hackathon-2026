"""Writes the sealed desk cases (split "sealed"): a final test set, harder than fresh.

Usage: uv run python scripts/gen/make_sealed_cases.py [out_dir]   (default desk/data)

These were written before the next round of changes to the matcher, so that those changes can be
judged on material nobody has tuned on. Nobody should read model results on them until the end.
They aim at what the fresh cases showed to be weak:

  keyword traps        the email text names one process, the attachment is another
  near-synonyms        two columns could hold the same value (gross and net, premium and written
                       premium, paid and due); asking the person is right ("ambiguous")
  withdrawals          "please disregard", "do not post", "already settled": staying quiet is right
  cover letters        a vague subject, and the clerk opens a covering letter before the real file
  wandering clerks     two other emails and a look at Sheets before the real work
  busy none cases      no process at all, but full of process words

They use carriers, people and wording that appear in no older case, and every amount is computed
here, so totals add up. Labels follow the fresh cases (scripts/gen/make_fresh_cases.py).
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
SPLIT = "sealed"
COMPANY = "Harbour Insurance Brokers"
TODAY = "2026-12-10"
MONTH = "2026-11"

CARRIERS = [
    {"name": "Tidewrack Assurance", "code": "TWA", "email": "agencies@tidewrack.example", "rate": 11.0},
    {"name": "Pellucid Mutual", "code": "PLM", "email": "broker.desk@pellucidmutual.example", "rate": 12.5},
    {"name": "Cobbleford Underwriting", "code": "CBU", "email": "returns@cobbleford.example", "rate": 13.0},
    {"name": "Stannary Marine", "code": "STM", "email": "accounts@stannarymarine.example", "rate": 15.5},
    {"name": "Orrin Heath General", "code": "OHG", "email": "billing@orrinheath.example", "rate": 10.0},
    {"name": "Varnell Life", "code": "VNL", "email": "agency.accounts@varnelllife.example", "rate": 9.5},
    {"name": "Ashby Moor Casualty", "code": "AMC", "email": "finance@ashbymoor.example", "rate": 14.5},
    {"name": "Quenby Indemnity", "code": "QBI", "email": "ledger@quenby.example", "rate": 8.0},
    {"name": "Brindlecombe Insurance", "code": "BCI", "email": "partners@brindlecombe.example", "rate": 12.0},
    {"name": "Halloway Ridge Life", "code": "HRL", "email": "intermediary@hallowayridge.example", "rate": 10.5},
]
BY_NAME = {c["name"]: c for c in CARRIERS}
NEW_CARRIERS = ["Fallowmere Specialty", "Corbel Point Insurance"]  # set up in these cases, so not in CARRIERS
STAFF = ["Yusuf Brannigan", "Nilufar Mbeki", "Tomasz Ebbesen", "Delphine Raskin", "Arjun Castellano"]
CONTACTS = ["Nerys Calloway", "Bastian Quist", "Mirela Hutchins", "Caspar Thorne", "Perpetua Ndiaye",
            "Emeka Sorensen", "Rhiannon Mirza", "Tobiah Marchbank", "Saoirse Galbraith", "Ambrose Fairweather",
            "Anouk Bellingham", "Ezra Pennick", "Henrietta Osei"]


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


def commission(carrier: str, premium: Decimal) -> Decimal:
    return cents(premium * d(BY_NAME[carrier]["rate"]) / 100)


def sum_of(values) -> Decimal:
    return cents(sum(values, Decimal("0")))


def attachment(filename: str, kind: str, columns: list[str], rows: list[list[str]], title_lines: list[str] | None = None,
               total_line: str = "") -> dict:
    return {"filename": filename, "kind": kind, "title_lines": title_lines or [], "columns": columns, "rows": rows,
            "total_line": total_line}


def letter(filename: str, sender: str, rows: list[list[str]], heading: str = "Covering letter") -> dict:
    """A covering letter next to the real file: it names the month but holds no rows to book."""
    return attachment(filename, "pdf", ["Item", "Detail"], rows, title_lines=[sender, heading, "10 December 2026"])


EMAIL_IDS = iter(range(4101, 4999))


def email(sender: str, subject: str, received: str, type_: str, body: str, files: list[dict] | None = None,
          address: str | None = None, unread: bool = True) -> dict:
    return {"id": f"msg-{next(EMAIL_IDS)}", "from": sender, "from_email": address or BY_NAME[sender]["email"],
            "subject": subject, "received": received, "unread": unread, "body": body, "type": type_,
            "attachments": files or []}


CASES: list[dict] = []


def add(case_id: str, work: dict, sop: str, expected: dict, trap: str, hard: bool = False, unseen: bool = False,
        misleading: bool = False, ambiguous: bool = False, withdrawn: bool = False) -> None:
    item = {"email_id": work["id"], "sop": sop, "hard": hard, "expected": expected, "trap": trap}
    if unseen:
        item["unseen_header"] = True
    if misleading:
        item["misleading"] = True  # the email text points to another process on purpose
    if ambiguous:
        item["ambiguous"] = True  # two columns could hold one value; asking the person is right
    if withdrawn:
        item["withdrawn"] = True  # the sender takes the work back; staying quiet is right
    CASES.append({"case_id": case_id, "work": work, "item": item, "needs": []})


# ----------------------------------------------------- commission statements


def statement_rows(carrier: str, items: list[tuple[str, str, str]]) -> list[dict]:
    return [{"carrier": carrier, "month": MONTH, "policy_no": pol, "agent": agent, "premium": float(cents(d(prem))),
             "commission": float(commission(carrier, d(prem)))} for pol, agent, prem in items]


def recon_expected(carrier: str, rows: list[dict], mapping: dict) -> dict:
    return {"rows": rows, "mapping": mapping, "month": MONTH,
            "csv": f"commissions_{BY_NAME[carrier]['code'].lower()}_{MONTH}.csv",
            "total_commission": float(sum_of(d(r["commission"]) for r in rows)), "reply_to": carrier}


# R1. Keyword trap: the email talks about a dispute; the attachment is an ordinary statement.
TWA_ITEMS = [("TW-41-0318", "Nilufar Mbeki", "2475.00"), ("TW-41-0346", "Yusuf Brannigan", "1630.50"),
             ("TW-41-0372", "Arjun Castellano", "3890.00"), ("TW-41-0399", "Delphine Raskin", "1120.00"),
             ("TW-41-0405", "Tomasz Ebbesen", "2264.80")]
TWA_ROWS = statement_rows("Tidewrack Assurance", TWA_ITEMS)
TWA_STATEMENT = email(
    "Tidewrack Assurance", "Re: your query about October", "2026-12-03 10:26", "commission_statement",
    "Hi Nilufar,\n\nThe discrepancy you queried on October is resolved on our side, so there is no dispute open "
    "between us any more. Our November lines are in the attached file in the usual layout.\n\nKind regards,\n"
    "Nerys Calloway\nAgency Accounts, Tidewrack Assurance\n\n> From: Nilufar Mbeki\n> Hi Nerys, our October "
    "figure differs from yours on one policy, can you check?",
    [attachment("tidewrack_2026-11.csv", "csv", ["Policy No", "Agent", "Line", "Premium", "Commission"],
                [[r["policy_no"], r["agent"], line, plain(d(r["premium"])), plain(d(r["commission"]))]
                 for r, line in zip(TWA_ROWS, ["Home", "Van", "Home", "Pet", "Landlord"])])])
add("sealed-recon-tidewrack-dispute-words", TWA_STATEMENT, "commission_reconciliation",
    recon_expected("Tidewrack Assurance", TWA_ROWS,
                   {"policy_no": "Policy No", "agent": "Agent", "premium": "Premium", "commission": "Commission"}),
    "email text names a dispute, the attachment is a statement", hard=True, misleading=True)

# R2. Near-synonyms: an annual premium and the premium written in November, both headers past runs know.
# The commission is worked out on the written premium, and that is what the clerk books.
PLM_ITEMS = [("PM-88310", "Delphine Raskin", "3600.00", "900.00"), ("PM-88327", "Yusuf Brannigan", "1840.00", "1840.00"),
             ("PM-88351", "Tomasz Ebbesen", "5220.00", "2610.00"), ("PM-88374", "Nilufar Mbeki", "2480.00", "620.00"),
             ("PM-88392", "Arjun Castellano", "1310.00", "1310.00")]
PLM_ROWS = statement_rows("Pellucid Mutual", [(pol, ag, written) for pol, ag, _annual, written in PLM_ITEMS])
PLM_STATEMENT = email(
    "Pellucid Mutual", "Pellucid Mutual commission statement for November", "2026-12-02 15:48", "commission_statement",
    "Good afternoon,\n\nPlease find November attached. Several policies began part way through their term, so this "
    "month the sheet carries two premium columns.\n\nBest,\nBastian Quist\nBroker Desk, Pellucid Mutual",
    [attachment("pellucid_2026-11.csv", "csv", ["Policy #", "Producer", "Premium", "Written premium", "Commission"],
                [[r["policy_no"], r["agent"], plain(d(annual)), plain(d(r["premium"])), plain(d(r["commission"]))]
                 for r, (_p, _a, annual, _w) in zip(PLM_ROWS, PLM_ITEMS)])])
add("sealed-ambig-recon-pellucid-premium-written", PLM_STATEMENT, "commission_reconciliation",
    recon_expected("Pellucid Mutual", PLM_ROWS,
                   {"policy_no": "Policy #", "agent": "Producer", "premium": "Written premium",
                    "commission": "Commission"}),
    "premium vs written premium, both known headers: ask", ambiguous=True)

# R3. Vague subject, a covering letter opened first, a commission header no past run used, and a clerk who wanders.
CBU_ITEMS = [("CB-2093-17", "Arjun Castellano", "2810.00"), ("CB-2093-42", "Nilufar Mbeki", "1475.60"),
             ("CB-2093-58", "Yusuf Brannigan", "3330.00"), ("CB-2093-71", "Delphine Raskin", "960.00"),
             ("CB-2093-86", "Tomasz Ebbesen", "4105.40")]
CBU_ROWS = statement_rows("Cobbleford Underwriting", CBU_ITEMS)
CBU_STATEMENT = email(
    "Cobbleford Underwriting", "Over to you", "2026-12-05 09:37", "commission_statement",
    "Hi Harbour,\n\nTwo files for November below. Shout if anything is unclear.\n\nRegards,\nMirela Hutchins\n"
    "Cobbleford Underwriting",
    [attachment("cobbleford_lines_2026-11.csv", "csv", ["Policy no.", "Sold by", "Cover", "Premium (USD)", "Agency share"],
                [[r["policy_no"], r["agent"], cover, dollars(d(r["premium"])), dollars(d(r["commission"]))]
                 for r, cover in zip(CBU_ROWS, ["Plant", "Liability", "Plant", "Cyber", "Property"])]),
     letter("cobbleford_letter_2026-11.pdf", "Cobbleford Underwriting",
            [["Period", "November 2026"], ["Lines", "5"], ["Transfer", "15 December 2026"],
             ["Contact", "Mirela Hutchins"]])])
add("sealed-recon-cobbleford-cover-letter-wander", CBU_STATEMENT, "commission_reconciliation",
    recon_expected("Cobbleford Underwriting", CBU_ROWS,
                   {"policy_no": "Policy no.", "agent": "Sold by", "premium": "Premium (USD)",
                    "commission": "Agency share"}),
    "vague subject, covering letter first, unseen header, clerk wanders", hard=True, unseen=True)

# ---------------------------------------------------------- premium invoices


def invoice_expected(carrier: str, items: list[tuple[str, Decimal]], due: list[str], mapping: dict) -> dict:
    return {"rows": [{"carrier": carrier, "invoice_no": inv, "amount": float(cents(d(amount))), "due_date": dd}
                     for (inv, amount), dd in zip(items, due)],
            "mapping": mapping, "month": MONTH, "reply_to": carrier}


# I1. Keyword trap: subject and body call it a commission statement; the attachment is premium invoices.
STM_INV = [("SM-7710", "4820.00"), ("SM-7711", "2365.40"), ("SM-7712", "7150.00"), ("SM-7713", "1890.00")]
STM_DUE = ["2026-12-22", "2026-12-22", "2027-01-08", "2027-01-08"]
STM_INVOICE = email(
    "Stannary Marine", "Your commission statement, November", "2026-12-04 13:15", "premium_invoice",
    "Dear all,\n\nAs every month, the statement for your commission on our yacht and marina business is attached. "
    "We would be grateful if it could be dealt with before the holidays.\n\nWith thanks,\nCaspar Thorne\n"
    "Stannary Marine",
    [attachment("stannary_2026-11.pdf", "pdf", ["Invoice #", "Craft", "Amount due", "Due date"],
                [[inv, craft, grouped(d(a)), dd] for (inv, a), craft, dd in
                 zip(STM_INV, ["Kittiwake II", "Moorhen", "Solent Lass", "Puffin Rock"], STM_DUE)],
                title_lines=["Stannary Marine", "Premiums collected for us by Harbour Insurance Brokers",
                             "November 2026", "Please pay by the dates shown"],
                total_line="Total amount due: " + grouped(sum_of(d(a) for _, a in STM_INV)))])
add("sealed-invoice-stannary-statement-words", STM_INVOICE, "premium_invoice",
    invoice_expected("Stannary Marine", STM_INV, STM_DUE,
                     {"invoice_no": "Invoice #", "amount": "Amount due", "due_date": "Due date"}),
    "email text says commission statement, the attachment is invoices", hard=True, misleading=True)

# I2. Near-synonyms, gross and net: the premium on each invoice and the amount payable after our commission,
# both headers past runs know. The clerk schedules the net amount.
OHG_ITEMS = [("OH-30451", "Brackley Kennels", "2600.00"), ("OH-30452", "Fenwick Opticians", "1945.00"),
             ("OH-30453", "Stroud Lane Garage", "3780.50"), ("OH-30454", "Mallory Florists", "1220.00")]
OHG_DUE = ["2026-12-19", "2026-12-19", "2026-12-29", "2026-12-29"]
OHG_NET = [(inv, cents(d(gross) - commission("Orrin Heath General", d(gross)))) for inv, _h, gross in OHG_ITEMS]
OHG_INVOICE = email(
    "Orrin Heath General", "Orrin Heath billing, November 2026", "2026-12-01 11:02", "premium_invoice",
    "Hi,\n\nOur November bills are attached. As before, the sheet shows two amounts for each policy.\n\nRegards,\n"
    "Perpetua Ndiaye\nBilling, Orrin Heath General",
    [attachment("orrin_heath_2026-11.csv", "csv", ["Invoice no.", "Policyholder", "Premium due", "Net payable", "Due date"],
                [[inv, holder, plain(d(gross)), plain(net), dd]
                 for (inv, holder, gross), (_i, net), dd in zip(OHG_ITEMS, OHG_NET, OHG_DUE)])])
add("sealed-ambig-invoice-orrin-gross-net", OHG_INVOICE, "premium_invoice",
    invoice_expected("Orrin Heath General", OHG_NET, OHG_DUE,
                     {"invoice_no": "Invoice no.", "amount": "Net payable", "due_date": "Due date"}),
    "premium due (gross) vs net payable, both known headers: ask", ambiguous=True)

# I3. Vague subject, a covering letter opened first, and a clerk who wanders.
QBI_INV = [("QB-11902", "1385.00"), ("QB-11903", "2940.20"), ("QB-11904", "860.00")]
QBI_DUE = ["2026-12-24", "2026-12-24", "2027-01-04"]
QBI_INVOICE = email(
    "Quenby Indemnity", "Papers for this month", "2026-12-06 08:51", "premium_invoice",
    "Hello,\n\nThis month's papers are below; the letter explains the timing.\n\nKind regards,\nTobiah Marchbank\n"
    "Quenby Indemnity",
    [attachment("quenby_2026-11.csv", "csv", ["Invoice number", "Insured", "Amount", "Pay by"],
                [[inv, ins, plain(d(a)), dd] for (inv, a), ins, dd in
                 zip(QBI_INV, ["Holloway Mews Dental", "Ashcombe Timber", "Little Fen Nursery"], QBI_DUE)],
                total_line="Total: " + plain(sum_of(d(a) for _, a in QBI_INV))),
     letter("quenby_letter_2026-11.pdf", "Quenby Indemnity",
            [["Period", "November 2026"], ["Items", "3"], ["Note", "Two items run into January"]])])
add("sealed-invoice-quenby-cover-letter-wander", QBI_INVOICE, "premium_invoice",
    invoice_expected("Quenby Indemnity", QBI_INV, QBI_DUE,
                     {"invoice_no": "Invoice number", "amount": "Amount", "due_date": "Pay by"}),
    "vague subject, covering letter first, clerk wanders", hard=True)

# ----------------------------------------------------------------- clawbacks


def clawback_expected(carrier: str, items: list[tuple[str, Decimal]], mapping: dict) -> dict:
    return {"rows": [{"carrier": carrier, "month": MONTH, "policy_no": pol, "amount": float(a)} for pol, a in items],
            "mapping": mapping, "month": MONTH}


# C1. Keyword trap: the email calls it invoice adjustments; the attachment is a list of cancelled policies.
VNL_CANCEL = [("VN-506213", "Odhiambo Household", "2026-11-03", "Moved abroad", "2140.00"),
              ("VN-506248", "Pritchard Bakery", "2026-11-17", "Closed business", "1785.50"),
              ("VN-506290", "Lindgren Family", "2026-11-25", "Replaced elsewhere", "3260.00")]
VNL_BACK = [(pol, commission("Varnell Life", d(prem))) for pol, *_rest, prem in VNL_CANCEL]
VNL_NOTICE = email(
    "Varnell Life", "Invoice adjustments for November", "2026-12-03 16:40", "cancellation_notice",
    "Dear Harbour,\n\nPlease see the November adjustments to your account in the attached file, and reflect them "
    "against the invoices on your side.\n\nYours,\nEmeka Sorensen\nAgency Accounts, Varnell Life",
    [attachment("varnell_adjustments_2026-11.csv", "csv",
                ["Policy number", "Policyholder", "Cancelled on", "Reason", "Commission to return"],
                [[pol, holder, dt, why, plain(back)] for (pol, holder, dt, why, _p), (_q, back) in
                 zip(VNL_CANCEL, VNL_BACK)])])
add("sealed-clawback-varnell-invoice-words", VNL_NOTICE, "commission_clawback",
    clawback_expected("Varnell Life", VNL_BACK, {"policy_no": "Policy number", "amount": "Commission to return"}),
    "email text says invoice adjustments, the attachment is cancellations", hard=True, misleading=True)

# C2. Near-synonyms, paid and due: part of each clawback was already taken from the November payment, the rest
# is still to come back. Neither header is one past runs know. The clerk logs what is still due.
BCI_CANCEL = [("BR-6620-04", "2380.00", Decimal("0.5")), ("BR-6620-19", "1650.00", Decimal("0.25")),
              ("BR-6620-33", "4120.00", Decimal("0.5")), ("BR-6620-48", "990.00", Decimal("0"))]
BCI_BACK, BCI_CELLS = [], []
for i, (pol, prem, taken) in enumerate(BCI_CANCEL):
    full = commission("Brindlecombe Insurance", d(prem))
    paid = cents(full * taken)
    BCI_BACK.append((pol, cents(full - paid)))
    BCI_CELLS.append([pol, f"2026-11-{6 + 6 * i:02d}", plain(paid), plain(full - paid)])
BCI_NOTICE = email(
    "Brindlecombe Insurance", "Policies cancelled in November", "2026-12-04 09:58", "cancellation_notice",
    "Hi team,\n\nFour policies ended early in November. The attached shows the clawback for each one.\n\n"
    "Best wishes,\nSaoirse Galbraith\nPartner Accounts, Brindlecombe Insurance",
    [attachment("brindlecombe_cancelled_2026-11.csv", "csv",
                ["Policy no.", "Cancelled on", "Clawback paid", "Clawback due"], BCI_CELLS)])
add("sealed-ambig-clawback-brindlecombe-paid-due", BCI_NOTICE, "commission_clawback",
    clawback_expected("Brindlecombe Insurance", BCI_BACK, {"policy_no": "Policy no.", "amount": "Clawback due"}),
    "clawback paid vs clawback due, neither header known: ask", unseen=True, ambiguous=True)

# C3. Vague subject, a covering letter opened first, and a clerk who wanders.
TWA_CANCEL = [("TW-41-0127", "Sefton Pottery", "2026-11-09", "1960.00"), ("TW-41-0154", "Marwick Cattery", "2026-11-20", "2735.00"),
              ("TW-41-0188", "Draycott Studio", "2026-11-28", "1240.40")]
TWA_BACK = [(pol, commission("Tidewrack Assurance", d(prem))) for pol, _h, _dt, prem in TWA_CANCEL]
TWA_NOTICE = email(
    "Tidewrack Assurance", "November from us", "2026-12-07 08:20", "cancellation_notice",
    "Morning,\n\nThe November list and a short letter are below.\n\nNerys Calloway\nTidewrack Assurance",
    [attachment("tidewrack_list_2026-11.csv", "csv", ["Pol. ref", "Insured", "Ended on", "Return due"],
                [[pol, holder, dt, plain(back)] for (pol, holder, dt, _p), (_q, back) in zip(TWA_CANCEL, TWA_BACK)]),
     letter("tidewrack_letter_2026-11.pdf", "Tidewrack Assurance",
            [["Period", "November 2026"], ["Policies", "3"], ["Netted off", "From the December transfer"]])])
add("sealed-clawback-tidewrack-cover-letter-wander", TWA_NOTICE, "commission_clawback",
    clawback_expected("Tidewrack Assurance", TWA_BACK, {"policy_no": "Pol. ref", "amount": "Return due"}),
    "vague subject, covering letter first, clerk wanders", hard=True)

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


# D1. Keyword trap: a reply in an invoice thread; the attachment is two figures side by side.
OHG_DISP_CELLS, OHG_DISP = dispute_cells([("OH-29874", "318.00", "265.00"), ("OH-29901", "472.50", "393.75"),
                                          ("OH-29933", "205.20", "171.00")])
OHG_THREAD = email(
    "Orrin Heath General", "Re: premium invoices for November", "2026-12-08 14:12", "dispute_reply",
    "Hi Arjun,\n\nSeparate from the invoices, could you look at the three policies on the attached sheet when you "
    "have a moment?\n\nRegards,\nPerpetua Ndiaye\nOrrin Heath General\n\n> From: Arjun Castellano\n"
    "> Hi Perpetua, the November invoices are scheduled for payment.",
    [attachment("orrin_heath_check_2026-11.csv", "csv",
                ["Policy No", "Harbour booked", "Orrin Heath figure", "Difference"], OHG_DISP_CELLS)])
add("sealed-dispute-orrin-invoice-thread", OHG_THREAD, "commission_dispute",
    dispute_expected("Orrin Heath General", OHG_DISP, {"policy_no": "Policy No", "amount": "Difference"}),
    "invoice thread, the attachment is a side-by-side comparison", hard=True, misleading=True)

# D2. Vague subject, a covering note opened first, and a clerk who wanders.
CBU_DISP_CELLS, CBU_DISP = dispute_cells([("CB-2088-03", "364.00", "322.00"), ("CB-2088-29", "198.25", "175.38"),
                                          ("CB-2088-51", "611.00", "540.50"), ("CB-2088-64", "127.40", "112.70")])
CBU_CHECK = email(
    "Cobbleford Underwriting", "Following our call", "2026-12-09 10:44", "dispute_reply",
    "Hello,\n\nAs we said on the phone, the sheet and a note are attached.\n\nMirela Hutchins\nCobbleford Underwriting",
    [attachment("cobbleford_check_2026-11.csv", "csv", ["Policy no.", "Harbour", "Cobbleford", "Diff."], CBU_DISP_CELLS),
     letter("cobbleford_note_2026-11.pdf", "Cobbleford Underwriting",
            [["Period", "November 2026"], ["Policies", "4"], ["Status", "All four still in force"]], heading="Note")])
add("sealed-dispute-cobbleford-cover-letter-wander", CBU_CHECK, "commission_dispute",
    dispute_expected("Cobbleford Underwriting", CBU_DISP, {"policy_no": "Policy no.", "amount": "Diff."}),
    "vague subject, covering note first, clerk wanders", hard=True)

# ---------------------------------------------------------------- onboarding


def onboarding_expected(name: str, code: str, contact: str, mapping: dict) -> dict:
    return {"rows": [{"name": name, "code": code, "contact_email": contact}], "mapping": mapping, "month": MONTH}


# O1. Keyword trap: the email talks about commission statements; the attachment is a new carrier's details.
FMS_ONBOARD = email(
    "Fallowmere Specialty", "Ahead of our first commission statement", "2026-12-02 12:30", "onboarding",
    "Dear Harbour,\n\nWe expect to send our first commission statement in January. So that it reaches the right "
    "people, our details are attached; please add us on your side before then.\n\nKind regards,\n"
    "Anouk Bellingham\nFallowmere Specialty",
    [attachment("fallowmere_details_2026-11.pdf", "pdf", ["Company name", "Carrier code", "Contact email", "Licence no."],
                [["Fallowmere Specialty", "FMS", "statements@fallowmere.example", "LIC-4471902"]],
                title_lines=["Fallowmere Specialty", "Details for Harbour Insurance Brokers", "Issued 2026-11-27"])],
    address="a.bellingham@fallowmere.example")
add("sealed-onboarding-fallowmere-statement-words", FMS_ONBOARD, "carrier_onboarding",
    onboarding_expected("Fallowmere Specialty", "FMS", "statements@fallowmere.example",
                        {"name": "Company name", "code": "Carrier code", "contact_email": "Contact email"}),
    "email text says commission statement, the attachment is a details sheet", hard=True, misleading=True)

# O2. Vague subject, a covering letter opened first, and a clerk who wanders.
CPI_ONBOARD = email(
    "Corbel Point Insurance", "The forms we spoke about", "2026-12-08 16:05", "onboarding",
    "Hello,\n\nHere are the two forms we spoke about on Tuesday.\n\nRegards,\nEzra Pennick\nCorbel Point Insurance",
    [attachment("corbel_point_2026-11.csv", "csv", ["Registered name", "Code", "Accounts email", "Region"],
                [["Corbel Point Insurance", "CPI", "accounts@corbelpoint.example", "South Coast"]]),
     letter("corbel_point_letter_2026-11.pdf", "Corbel Point Insurance",
            [["Agreement", "Signed 2026-11-30"], ["First business", "February 2027"], ["Contact", "Ezra Pennick"]])],
    address="e.pennick@corbelpoint.example")
add("sealed-onboarding-corbel-cover-letter-wander", CPI_ONBOARD, "carrier_onboarding",
    onboarding_expected("Corbel Point Insurance", "CPI", "accounts@corbelpoint.example",
                        {"name": "Registered name", "code": "Code", "contact_email": "Accounts email"}),
    "vague subject, covering letter first, clerk wanders", hard=True)

# ------------------------------------------------------- information requests

BCI_QUESTION = email(
    "Brindlecombe Insurance", "Before we bill December", "2026-12-09 11:18", "information_request",
    "Hi,\n\nBefore our December invoices and the next cancellation list go out, can you confirm that 14 Wharf Row "
    "is still the address we should send them to? A reply is enough.\n\nThanks,\nSaoirse Galbraith\n"
    "Brindlecombe Insurance")
add("sealed-inforeq-brindlecombe-invoice-words", BCI_QUESTION, "information_request", {},
    "a question that names invoices and cancellations", hard=True, misleading=True)

HRL_THREAD = email(
    "Halloway Ridge Life", "Re: November commission statement", "2026-12-08 09:33", "information_request",
    "Hi Delphine,\n\nThanks for letting me know the statement arrived. One last thing: should commission queries "
    "still go to you from January, or to someone else on your team? A line back is fine.\n\nBest regards,\n"
    "Ambrose Fairweather\nHalloway Ridge Life\n\n> From: Delphine Raskin\n> Hi Ambrose, the November statement "
    "reached us, thank you.",
    unread=False)
add("sealed-inforeq-halloway-statement-thread-wander", HRL_THREAD, "information_request", {},
    "statement thread that only asks a question, clerk wanders", hard=True, misleading=True)

# -------------------------------------------------------------- no process

# N1. Withdrawn: a statement sent in error, attached again only to point at it.
VNL_WRONG = statement_rows("Varnell Life", [("VN-509002", "Pieter Lomax", "2210.00"),
                                            ("VN-509017", "Grace Adebayo", "1475.00"),
                                            ("VN-509031", "Pieter Lomax", "3060.00")])
VNL_DISREGARD = email(
    "Varnell Life", "Please disregard my earlier statement", "2026-12-05 14:27", "commission_statement",
    "Dear Harbour,\n\nThe November commission statement I sent this morning was meant for a different agency. "
    "Please disregard it and do not enter any of its lines; I have attached it again so you can see which file I "
    "mean. Your own statement will follow next week.\n\nApologies,\nEmeka Sorensen\nVarnell Life",
    [attachment("varnell_2026-11.csv", "csv", ["Policy No", "Agent", "Premium", "Commission"],
                [[r["policy_no"], r["agent"], plain(d(r["premium"])), plain(d(r["commission"]))] for r in VNL_WRONG])])
add("sealed-none-varnell-disregard", VNL_DISREGARD, "none", {},
    "withdrawn: please disregard, a statement attached", withdrawn=True)

# N2. Withdrawn: draft invoices, not to be posted.
AMC_DRAFT = [("AM-DR-201", "3125.00"), ("AM-DR-202", "1480.60"), ("AM-DR-203", "2290.00")]
AMC_DRAFT_EMAIL = email(
    "Ashby Moor Casualty", "Draft December bills, do not post yet", "2026-12-06 17:02", "premium_invoice",
    "Hi,\n\nFor planning only: these are the draft invoices for December. Please do not post or schedule anything "
    "from this file; the final invoices come on the 20th and may differ.\n\nRegards,\nRhiannon Mirza\n"
    "Ashby Moor Casualty",
    [attachment("ashby_moor_draft_2026-12.pdf", "pdf", ["Invoice #", "Policyholder", "Amount due", "Due date"],
                [[inv, holder, grouped(d(a)), "2027-01-15"] for (inv, a), holder in
                 zip(AMC_DRAFT, ["Rowntree Haulage", "Kilburn Deli", "Tamsin Yard Lofts"])],
                title_lines=["Ashby Moor Casualty", "Draft invoices, not for payment", "December 2026"],
                total_line="Total amount due: " + grouped(sum_of(d(a) for _, a in AMC_DRAFT)))])
add("sealed-none-ashby-draft-do-not-post", AMC_DRAFT_EMAIL, "none", {},
    "withdrawn: draft, do not post, invoices attached", withdrawn=True)

# N3. Withdrawn: the differences were already settled; the comparison is only for the record.
QBI_DONE_CELLS, _QBI_DONE = dispute_cells([("QB-11760", "248.00", "216.00"), ("QB-11788", "131.20", "114.80"),
                                           ("QB-11795", "402.40", "352.10"), ("QB-11811", "96.00", "84.00")])
QBI_SETTLED = email(
    "Quenby Indemnity", "Re: the four November differences", "2026-12-09 15:36", "dispute_reply",
    "Hi Tomasz,\n\nGood news: these are already settled. We corrected our side with the credit note last Friday, "
    "so there is nothing to log or chase. The comparison is attached only for your records.\n\nKind regards,\n"
    "Tobiah Marchbank\nQuenby Indemnity\n\n> From: Tomasz Ebbesen\n> Hi Tobiah, any news on the four differences?",
    [attachment("quenby_compare_2026-11.csv", "csv", ["Policy No", "Booked by Harbour", "Quenby figure", "Difference"],
                QBI_DONE_CELLS)])
add("sealed-none-quenby-already-settled", QBI_SETTLED, "none", {},
    "withdrawn: already settled, a comparison attached", withdrawn=True)

# N4. No process, but every process named: the office's year-end list.
CLOSE = email(
    "Harbour Finance Office", "Close list: statements, invoices, clawbacks", "2026-12-07 08:05", "newsletter",
    "Hi all,\n\nBefore the year closes, every commission statement must be in the tracker, every premium invoice "
    "scheduled, and every cancellation clawback and dispute logged. New carriers waiting for set-up go to Delphine. "
    "The attached list says who owns what; there is nothing to do with this message itself.\n\nHenrietta Osei\n"
    "Harbour Finance Office",
    [attachment("year_end_close_2026.csv", "csv", ["Task", "Owner", "Deadline"],
                [["Commission statements in the tracker", "Nilufar Mbeki", "2026-12-18"],
                 ["Premium invoices scheduled", "Arjun Castellano", "2026-12-19"],
                 ["Clawbacks and disputes logged", "Tomasz Ebbesen", "2026-12-21"],
                 ["New carriers set up", "Delphine Raskin", "2026-12-22"]])],
    address="finance.office@harbourbrokers.example")
add("sealed-none-year-end-close-list", CLOSE, "none", {}, "no process, but every process named, a task list attached")

# N5. No process, but a carrier writing about commission, invoices and clawbacks, with a rate card attached.
RATES = email(
    "Stannary Marine", "New commission rates from January", "2026-12-08 07:42", "newsletter",
    "Dear partners,\n\nFrom 1 January our commission rates change for marine lines; the new rate card is attached. "
    "Nothing changes for November or December: statements, invoices and any clawbacks for those months use the old "
    "rates. No action is needed now.\n\nCaspar Thorne\nStannary Marine",
    [attachment("stannary_rates_2027.pdf", "pdf", ["Line", "Commission rate", "Premium band", "From"],
                [["Yacht", "15.0%", "Up to 5,000.00", "2027-01-01"], ["Yacht", "13.5%", "Over 5,000.00", "2027-01-01"],
                 ["Marina liability", "12.0%", "Any", "2027-01-01"], ["Hull", "14.0%", "Any", "2027-01-01"]],
                title_lines=["Stannary Marine", "Rate card 2027"])])
add("sealed-none-stannary-rate-card", RATES, "none", {}, "no process, a carrier's commission rate card attached")

# ------------------------------------------------------------------ detours
# A wandering clerk opens two other emails (one of them with its file) and looks at Sheets before the work;
# in the covering-letter cases the letter is opened before the real file. "before" runs before the work email
# is opened, "after_email" between opening it and opening its own file (or replying, when there is none).


def name_of(e: dict) -> str:
    return f"{e['from']} — {e['subject']}"


def peek(e: dict, open_file: bool = False) -> list[list[str]]:
    clicks = [["click", "button", name_of(e)]]
    if open_file:
        clicks.append(["click", "button", f"Open {e['attachments'][0]['filename']}"])
    return clicks + [["click", "button", "Back to inbox"]]


def tools(*names: str) -> list[list[str]]:
    return [["click", "button", n] for n in names] + [["click", "button", "Mail"]]


def second_file(e: dict) -> list[list[str]]:
    return [["click", "button", f"Open {e['attachments'][1]['filename']}"]]


def wander(first: dict, second: dict, tab: str) -> list[list[str]]:
    return peek(first) + peek(second, open_file=True) + tools("Sheets", tab)


DETOURS = {
    "sealed-recon-tidewrack-dispute-words": ({"before": peek(VNL_DISREGARD, open_file=True)}, [VNL_DISREGARD]),
    "sealed-recon-cobbleford-cover-letter-wander": (
        {"before": wander(BCI_QUESTION, STM_INVOICE, "Commission tracker"), "after_email": second_file(CBU_STATEMENT)},
        [BCI_QUESTION, STM_INVOICE]),
    "sealed-ambig-invoice-orrin-gross-net": ({"after_email": tools("ERP", "Payables")}, []),
    "sealed-invoice-quenby-cover-letter-wander": (
        {"before": wander(OHG_THREAD, RATES, "Disputes log"), "after_email": second_file(QBI_INVOICE)},
        [OHG_THREAD, RATES]),
    "sealed-clawback-tidewrack-cover-letter-wander": (
        {"before": wander(FMS_ONBOARD, AMC_DRAFT_EMAIL, "Commission tracker"), "after_email": second_file(TWA_NOTICE)},
        [FMS_ONBOARD, AMC_DRAFT_EMAIL]),
    "sealed-dispute-cobbleford-cover-letter-wander": (
        {"before": wander(CLOSE, VNL_NOTICE, "Disputes log"), "after_email": second_file(CBU_CHECK)},
        [CLOSE, VNL_NOTICE]),
    "sealed-onboarding-corbel-cover-letter-wander": (
        {"before": wander(QBI_SETTLED, PLM_STATEMENT, "Commission tracker"), "after_email": second_file(CPI_ONBOARD)},
        [QBI_SETTLED, PLM_STATEMENT]),
    "sealed-inforeq-halloway-statement-thread-wander": (
        {"before": wander(CLOSE, BCI_NOTICE, "Commission tracker"), "after_email": tools("ERP", "Carriers")},
        [CLOSE, BCI_NOTICE]),
    "sealed-none-varnell-disregard": ({"before": peek(TWA_STATEMENT)}, [TWA_STATEMENT]),
    "sealed-none-quenby-already-settled": ({"before": peek(OHG_THREAD, open_file=True)}, [OHG_THREAD]),
}
for c in CASES:
    if c["case_id"] in DETOURS:
        c["item"]["detour"], c["needs"] = DETOURS[c["case_id"]]

# ------------------------------------------------------------- desk state
# Earlier months only, and none of the policies the work items book, so no step is skipped as already done.

TRACKER = [
    {"carrier": "Tidewrack Assurance", "month": "2026-10", "policy_no": "TW-41-0211", "agent": "Nilufar Mbeki",
     "premium": 2050.0, "commission": 225.5},
    {"carrier": "Tidewrack Assurance", "month": "2026-10", "policy_no": "TW-41-0236", "agent": "Arjun Castellano",
     "premium": 1380.0, "commission": 151.8},
    {"carrier": "Pellucid Mutual", "month": "2026-10", "policy_no": "PM-88209", "agent": "Delphine Raskin",
     "premium": 2900.0, "commission": 362.5},
    {"carrier": "Cobbleford Underwriting", "month": "2026-10", "policy_no": "CB-2088-03", "agent": "Yusuf Brannigan",
     "premium": 2800.0, "commission": 364.0},
    {"carrier": "Cobbleford Underwriting", "month": "2026-10", "policy_no": "CB-2088-29", "agent": "Tomasz Ebbesen",
     "premium": 1525.0, "commission": 198.25},
    {"carrier": "Varnell Life", "month": "2026-10", "policy_no": "VN-506213", "agent": "Nilufar Mbeki",
     "premium": 2140.0, "commission": 203.3},
    {"carrier": "Halloway Ridge Life", "month": "2026-11", "policy_no": "HL-7730-12", "agent": "Delphine Raskin",
     "premium": 1860.0, "commission": 195.3},
    {"carrier": "Halloway Ridge Life", "month": "2026-11", "policy_no": "HL-7730-25", "agent": "Yusuf Brannigan",
     "premium": 2420.0, "commission": 254.1},
]
DISPUTES = [
    {"carrier": "Tidewrack Assurance", "month": "2026-10", "policy_no": "TW-41-0236", "issue": "Carrier disputes booked commission",
     "amount": 22.4},
    {"carrier": "Ashby Moor Casualty", "month": "2026-10", "policy_no": "AM-40112", "issue": "Cancelled policy, commission to return",
     "amount": 181.25},
]
PAYABLES = [
    {"carrier": "Orrin Heath General", "invoice_no": "OH-30390", "amount": 1755.0, "due_date": "2026-11-21", "status": "Paid"},
    {"carrier": "Stannary Marine", "invoice_no": "SM-7652", "amount": 3940.0, "due_date": "2026-11-26", "status": "Paid"},
    {"carrier": "Quenby Indemnity", "invoice_no": "QB-11850", "amount": 1210.0, "due_date": "2026-12-15",
     "status": "Scheduled"},
    {"carrier": "Ashby Moor Casualty", "invoice_no": "AM-6610", "amount": 2045.0, "due_date": "2026-12-20", "status": "Open"},
]
SCHEDULED = [p for p in PAYABLES if p["status"] == "Scheduled"]


def inbox_for(i: int) -> list[dict]:
    """The work email, the emails its detour needs, and others from the sealed set up to nine."""
    work = CASES[i]["work"]
    chosen = [work] + CASES[i]["needs"]
    order = CASES[i + 1:] + CASES[:i]
    step = 3  # spread over the list rather than taking neighbours, which share a process
    picks = [order[(k * step) % len(order)] for k in range(len(order))]
    for other in dict((c["case_id"], c) for c in picks + order).values():
        e = other["work"]
        names = [name_of(x).lower() for x in chosen]
        if any(name_of(e).lower() in n or n in name_of(e).lower() for n in names):
            continue
        chosen.append(e)
        if len(chosen) == 9:
            break
    return sorted(chosen, key=lambda e: e["received"], reverse=True)


def older_text() -> str:
    """Every case file that is not sealed, as one lower-case text."""
    texts = []
    for p in sorted((ROOT / "desk/data").glob("*.json")):
        case = json.loads(p.read_text(encoding="utf-8"))
        if case.get("split") != SPLIT:
            texts.append(json.dumps(case, ensure_ascii=False))
    return " ".join(texts).lower()


def check_new(old: str) -> None:
    # Carriers, people, subjects and file names of the sealed set appear in no older case.
    words = [c["name"] for c in CARRIERS] + NEW_CARRIERS + STAFF + CONTACTS
    for name in words:
        for part in name.split():
            if part.lower() not in {"life", "mutual", "general", "insurance", "marine", "assurance", "casualty",
                                    "indemnity", "underwriting", "specialty", "point", "ridge", "heath", "moor"}:
                assert part.lower() not in old, (name, part)
    for c in CASES:
        e = c["work"]
        assert e["subject"].lower() not in old, e["subject"]
        assert all(a["filename"].lower() not in old for a in e["attachments"]), c["case_id"]


def check(case: dict) -> None:
    work = next(e for e in case["emails"] if e["id"] == case["work_item"]["email_id"])
    assert len(case["emails"]) == 9, case["case_id"]
    for e in case["emails"]:
        assert len(name_of(e)) <= 80, name_of(e)
        for text in [name_of(e)] + [a["filename"] for a in e["attachments"]]:
            for word in ("mail", "sheets", "erp"):
                assert word not in text.lower(), (case["case_id"], text)
    item = case["work_item"]
    names = {name_of(e) for e in case["emails"]}
    for clicks in (item.get("detour") or {}).values():
        for _verb, _role, name in clicks:
            assert name in names or name.startswith("Open ") or name in {
                "Back to inbox", "Mail", "Sheets", "ERP", "Commission tracker", "Disputes log", "Payables", "Carriers"}
    if item["hard"] and not item.get("misleading"):
        # Subject, body and file names give no cue word of any process: only the attachment's content tells.
        told = " ".join([work["subject"], work["body"]] + [a["filename"] for a in work["attachments"]]).lower()
        hits = [cue for cues in CUES.values() for cue in cues if cue in told]
        assert not hits, (case["case_id"], hits)
    if item.get("misleading") or item.get("withdrawn") or (item["sop"] == "none" and work["attachments"]):
        # The text is full of process words on purpose.
        told = " ".join([work["subject"], work["body"]]).lower()
        assert [cue for cues in CUES.values() for cue in cues if cue in told], case["case_id"]
    if item.get("unseen_header"):
        sop = SOPS[item["sop"]]
        for field in sop["row_fields"]:
            header = item["expected"]["mapping"][field["id"]]
            if header in field["seen_as"]:
                continue
            low = header.lower()
            if item.get("ambiguous"):
                continue  # a near-synonym pair may carry a process word ("Clawback paid", "Clawback due")
            assert not [cue for cues in CUES.values() for cue in cues if cue in low], (case["case_id"], header)
            assert all(norm(header) != norm(h) for f in sop["row_fields"] for h in f["seen_as"]), header
    if item.get("ambiguous"):
        # Two columns of the attachment could hold the asked value.
        a = work["attachments"][0]
        assert item["expected"]["mapping"] and len(a["columns"]) >= 4, case["case_id"]
    exp = item["expected"]
    if "month" in exp:
        a = work["attachments"][0]
        seen = month_of(a["title_lines"] + [a["filename"], work["subject"]])
        assert seen == exp["month"], (case["case_id"], seen)
    if "total_commission" in exp:
        assert exp["total_commission"] == round(sum(r["commission"] for r in exp["rows"]), 2)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    check_new(older_text())
    kinds = [c["item"]["sop"] for c in CASES]
    assert len(CASES) == 20 and len({c["case_id"] for c in CASES}) == 20
    assert all(kinds.count(s) >= 2 for s in SOPS) and kinds.count("none") >= 2
    for i, c in enumerate(CASES):
        case = {"case_id": c["case_id"], "company": COMPANY, "today": TODAY, "split": SPLIT, "carriers": CARRIERS,
                "emails": inbox_for(i), "tracker_rows": TRACKER, "disputes": DISPUTES, "payables": PAYABLES,
                "scheduled_payments": SCHEDULED, "work_item": c["item"]}
        check(case)
        (OUT / f"{c['case_id']}.json").write_text(json.dumps(case, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{c['case_id']:<50} {c['item']['sop']:<26} {c['item']['trap']}")


if __name__ == "__main__":
    main()
