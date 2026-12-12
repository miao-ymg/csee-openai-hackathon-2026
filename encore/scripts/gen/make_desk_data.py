"""Writes the five finance-desk case files. Usage: python make_desk_data.py <out_dir>"""

from __future__ import annotations

import json
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

OUT = Path(sys.argv[1])
COMPANY = "Harbour Insurance Brokers"
TODAY = "2026-11-09"

CARRIERS = [
    {"name": "Northwind Mutual", "code": "NWM", "email": "statements@northwindmutual.example", "rate": 12.5},
    {"name": "Brightwater Life", "code": "BWL", "email": "agency.accounts@brightwaterlife.example", "rate": 10.0},
    {"name": "Tessaly General", "code": "TSG", "email": "broker.services@tessalygeneral.example", "rate": 15.0},
    {"name": "Calder Finch Assurance", "code": "CFA", "email": "commissions@calderfinch.example", "rate": 11.0},
    {"name": "Ironbridge Underwriters", "code": "IBU", "email": "billing@ironbridgeuw.example", "rate": 9.5},
    {"name": "Quillon Specialty", "code": "QSP", "email": "brokerdesk@quillonspecialty.example", "rate": 14.0},
    {"name": "Marlowe Casualty", "code": "MRC", "email": "accounts@marlowecasualty.example", "rate": 12.0},
    {"name": "Pelham Coastal Insurance", "code": "PCI", "email": "finance@pelhamcoastal.example", "rate": 13.0},
    {"name": "Oakhaven Indemnity", "code": "OKI", "email": "remittances@oakhaven.example", "rate": 8.0},
]
BY_NAME = {c["name"]: c for c in CARRIERS}


def d(text: str) -> Decimal:
    return Decimal(text)


def cents(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def plain(value: Decimal) -> str:  # 1240.00
    return f"{cents(value):.2f}"


def grouped(value: Decimal) -> str:  # 1,240.00
    return f"{cents(value):,.2f}"


def dollars(value: Decimal) -> str:  # $1,240.00
    return "$" + grouped(value)


def commission(carrier: str, premium: Decimal) -> Decimal:
    return cents(premium * Decimal(str(BY_NAME[carrier]["rate"])) / 100)


def standard_rows(carrier: str, month: str, items: list[tuple[str, str, str]]) -> list[dict]:
    """(policy_no, agent, premium) -> rows in the tracker's standard form."""
    rows = []
    for policy_no, agent, premium in items:
        rows.append({
            "carrier": carrier, "month": month, "policy_no": policy_no, "agent": agent,
            "premium": float(cents(d(premium))), "commission": float(commission(carrier, d(premium))),
        })
    return rows


def total(rows: list[dict], key: str = "commission") -> Decimal:
    return cents(sum((Decimal(str(r[key])) for r in rows), Decimal("0")))


# ------------------------------------------------------------ statements

# A. Northwind Mutual, October, CSV, plain numbers.
NWM_OCT = standard_rows("Northwind Mutual", "2026-10", [
    ("NW-48213", "Maya Okafor", "1240.00"),
    ("NW-48377", "Tomas Lindqvist", "2860.00"),
    ("NW-48402", "Maya Okafor", "915.20"),
    ("NW-48519", "Ingrid Vale", "4310.00"),
    ("NW-48655", "Devon Marsh", "1768.80"),
    ("NW-48731", "Tomas Lindqvist", "3024.00"),
])
NWM_OCT_DATES = ["2026-10-02", "2026-10-05", "2026-10-09", "2026-10-14", "2026-10-21", "2026-10-27"]
NWM_OCT_FILE = {
    "filename": "northwind_2026-10.csv", "kind": "csv", "title_lines": [],
    "columns": ["Policy No", "Effective date", "Agent", "Premium", "Commission"],
    "rows": [[r["policy_no"], date, r["agent"], plain(d(str(r["premium"]))), plain(d(str(r["commission"])))]
             for r, date in zip(NWM_OCT, NWM_OCT_DATES)],
    "total_line": "",
}

# B. Brightwater Life, October, PDF, grouped numbers, headers that say little.
BWL_OCT = standard_rows("Brightwater Life", "2026-10", [
    ("BWL0093417", "Priya Raman", "2450.00"),
    ("BWL0093562", "Maya Okafor", "5120.00"),
    ("BWL0093688", "Devon Marsh", "1385.50"),
    ("BWL0093701", "Priya Raman", "3076.00"),
    ("BWL0093845", "Ingrid Vale", "4699.00"),
    ("BWL0093910", "Tomas Lindqvist", "1932.40"),
])
BWL_OCT_LINES = ["Term life", "Whole life", "Term life", "Income protection", "Whole life", "Critical illness"]
BWL_OCT_FILE = {
    "filename": "BWL-0001182.pdf", "kind": "pdf",
    "title_lines": ["Brightwater Life", "Producer compensation summary", "Period 2026-10",
                    "Prepared for: Harbour Insurance Brokers"],
    "columns": ["Producer", "PolicyID", "Line of business", "GWP", "Comm amt"],
    "rows": [[r["agent"], r["policy_no"], line, grouped(d(str(r["premium"]))), grouped(d(str(r["commission"])))]
             for r, line in zip(BWL_OCT, BWL_OCT_LINES)],
    "total_line": "Total comm amt: " + grouped(total(BWL_OCT)),
}

# C. Tessaly General, September, a scan, dollar amounts, the period in words.
TSG_SEP = standard_rows("Tessaly General", "2026-09", [
    ("TG/22-0417", "Ingrid Vale", "1890.00"),
    ("TG/22-0433", "Devon Marsh", "3240.00"),
    ("TG/22-0458", "Ingrid Vale", "1120.60"),
    ("TG/22-0471", "Maya Okafor", "2675.00"),
    ("TG/22-0496", "Tomas Lindqvist", "4050.00"),
])
TSG_SEP_DATES = ["03 Sep 2026", "08 Sep 2026", "15 Sep 2026", "19 Sep 2026", "26 Sep 2026"]
TSG_SEP_FILE = {
    "filename": "tessaly_scan_0931.pdf", "kind": "scan",
    "title_lines": ["Tessaly General", "Broker commission statement", "Statement period: September 2026",
                    "Broker: Harbour Insurance Brokers"],
    "columns": ["Pol. number", "Sold by", "Effective date", "Premium (USD)", "Commission due"],
    "rows": [[r["policy_no"], r["agent"], date, dollars(d(str(r["premium"]))), dollars(d(str(r["commission"])))]
             for r, date in zip(TSG_SEP, TSG_SEP_DATES)],
    "total_line": "Total commission due: " + dollars(total(TSG_SEP)),
}

# D. Calder Finch Assurance, October, CSV. Already entered in the tracker last week.
CFA_OCT = standard_rows("Calder Finch Assurance", "2026-10", [
    ("CF-7781-A", "Devon Marsh", "6200.00"),
    ("CF-7794-A", "Ingrid Vale", "3875.00"),
    ("CF-7802-B", "Priya Raman", "2140.00"),
    ("CF-7815-A", "Maya Okafor", "5480.00"),
    ("CF-7829-C", "Tomas Lindqvist", "1990.00"),
])
CFA_OCT_LINES = ["Commercial liability", "Fleet auto", "Commercial liability", "Cyber", "Fleet auto"]
CFA_OCT_FILE = {
    "filename": "calderfinch_2026-10.csv", "kind": "csv", "title_lines": [],
    "columns": ["Broker", "Policy #", "Line of business", "Written premium", "Comm."],
    "rows": [[r["agent"], r["policy_no"], line, plain(d(str(r["premium"]))), plain(d(str(r["commission"])))]
             for r, line in zip(CFA_OCT, CFA_OCT_LINES)],
    "total_line": "",
}

# ------------------------------------------------------ other attachments

IBU_INVOICE_ROWS = [
    ("INV-20931", "IB-551902", "Castellan Freight Ltd", "3420.00", "2026-11-20"),
    ("INV-20932", "IB-551917", "Odell Marrow Bakery", "1185.00", "2026-11-20"),
    ("INV-20933", "IB-551944", "Sorrel Lane Dental", "2760.50", "2026-11-20"),
    ("INV-20934", "IB-551958", "Tidewell Boatyard", "4905.00", "2026-11-27"),
    ("INV-20935", "IB-551973", "Brackenfield Nursery", "1314.50", "2026-11-27"),
]
IBU_INVOICE_FILE = {
    "filename": "IB-20931-35.pdf", "kind": "pdf",
    "title_lines": ["Ironbridge Underwriters", "Premium invoice", "Period 2026-10",
                    "Bill to: Harbour Insurance Brokers"],
    "columns": ["Invoice no.", "Policy no.", "Insured", "Premium due", "Due date"],
    "rows": [[inv, pol, insured, grouped(d(amount)), due] for inv, pol, insured, amount, due in IBU_INVOICE_ROWS],
    "total_line": "Total premium due: " + grouped(sum((d(r[3]) for r in IBU_INVOICE_ROWS), Decimal("0"))),
}

PCI_INVOICE_ROWS = [
    ("PC-7719", "PCI-2204-118", "2980.00", "2026-11-24"),
    ("PC-7720", "PCI-2204-131", "1645.00", "2026-11-24"),
    ("PC-7721", "PCI-2204-140", "3310.75", "2026-11-24"),
]
PCI_INVOICE_FILE = {
    "filename": "PC-7719_invoice.pdf", "kind": "pdf",
    "title_lines": ["Pelham Coastal Insurance", "Invoice for renewed policies", "Period 2026-10",
                    "Customer: Harbour Insurance Brokers"],
    "columns": ["Invoice no.", "Policy no.", "Premium due", "Due date"],
    "rows": [[inv, pol, grouped(d(amount)), due] for inv, pol, amount, due in PCI_INVOICE_ROWS],
    "total_line": "Total premium due: " + grouped(sum((d(r[2]) for r in PCI_INVOICE_ROWS), Decimal("0"))),
}

QSP_CANCEL_ROWS = [
    ("QS-118204", "Devon Marsh", "2026-10-06", "Insured request", "1150.00"),
    ("QS-118267", "Priya Raman", "2026-10-11", "Non-payment", "2340.00"),
    ("QS-118301", "Maya Okafor", "2026-10-15", "Business sold", "865.50"),
    ("QS-118356", "Devon Marsh", "2026-10-22", "Replaced by new policy", "3120.00"),
    ("QS-118390", "Ingrid Vale", "2026-10-28", "Non-payment", "1475.00"),
]
QSP_CANCEL_FILE = {
    "filename": "quillon_2026-10.csv", "kind": "csv", "title_lines": [],
    "columns": ["Policy No", "Agent", "Cancelled on", "Reason", "Premium returned", "Commission clawback"],
    "rows": [[pol, agent, date, reason, plain(d(amount)), plain(commission("Quillon Specialty", d(amount)))]
             for pol, agent, date, reason, amount in QSP_CANCEL_ROWS],
    "total_line": "",
}

VPI_DETAILS_FILE = {
    "filename": "vantagepier_details.csv", "kind": "csv", "title_lines": [],
    "columns": ["Legal name", "Short code", "Statements email", "Commission rate"],
    "rows": [["Vantage Pier Insurance", "VPI", "statements@vantagepier.example", "11.5%"]],
    "total_line": "",
}

# Dispute reply: the carrier's figure next to ours, policy by policy.
MRC_QUERY_ROWS = [
    ("MC-30418", "504.00", "420.00"),
    ("MC-30455", "318.60", "265.50"),
    ("MC-30502", "147.00", "122.50"),
]
MRC_QUERY_FILE = {
    "filename": "marlowe_2026-09.csv", "kind": "csv", "title_lines": [],
    "columns": ["Policy No", "Commission booked", "Our figure", "Difference"],
    "rows": [[pol, plain(d(booked)), plain(d(ours)), plain(d(booked) - d(ours))] for pol, booked, ours in MRC_QUERY_ROWS],
    "total_line": "",
}

# ----------------------------------------------------------------- emails


def email(id_: str, sender: str, address: str, subject: str, received: str, unread: bool, type_: str,
          body: str, attachments: list[dict] | None = None) -> dict:
    return {
        "id": id_, "from": sender, "from_email": address, "subject": subject, "received": received,
        "unread": unread, "body": body, "type": type_, "attachments": attachments or [],
    }


def carrier_mail(name: str) -> str:
    return BY_NAME[name]["email"]


NWM_STATEMENT = email(
    "msg-1042", "Northwind Mutual", carrier_mail("Northwind Mutual"), "October commission statement",
    "2026-11-09 08:12", True, "commission_statement",
    "Hello,\n\nPlease find attached the commission statement for policies written in October 2026. "
    "Payment will follow by bank transfer on 16 November.\n\nKindly confirm receipt.\n\n"
    "Best regards,\nElise Brandt\nAgency Accounts, Northwind Mutual",
    [NWM_OCT_FILE],
)

BWL_STATEMENT = email(
    "msg-1037", "Brightwater Life", carrier_mail("Brightwater Life"), "October documents",
    "2026-11-06 13:26", True, "commission_statement",
    "Hello,\n\nPlease find the monthly file attached.\n\nLet us know that it reached you.\n\n"
    "Regards,\nHal Demarco\nBrightwater Life",
    [BWL_OCT_FILE],
)

TSG_STATEMENT = email(
    "msg-1029", "Tessaly General", carrier_mail("Tessaly General"), "Commission statement for September (scanned copy)",
    "2026-11-05 09:31", True, "commission_statement",
    "Dear colleagues,\n\nOur statement run for September was delayed by a system change, so this month you receive "
    "a scanned copy of the printed statement. Apologies for the late delivery.\n\n"
    "Please confirm once it is booked.\n\nKind regards,\nWinifred Aslan\nBroker Services, Tessaly General",
    [TSG_SEP_FILE],
)

CFA_STATEMENT = email(
    "msg-1011", "Calder Finch Assurance", carrier_mail("Calder Finch Assurance"), "Commission statement 2026-10",
    "2026-11-03 09:47", False, "commission_statement",
    "Good morning,\n\nAttached is your commission statement for October 2026 as a CSV file. "
    "Settlement is due on 12 November.\n\nPlease confirm receipt.\n\n"
    "Regards,\nJonas Petrakis\nCommissions Team, Calder Finch Assurance",
    [CFA_OCT_FILE],
)


def ibu_invoice(vague: bool) -> dict:
    if vague:
        subject = "October documents"
        body = ("Hello,\n\nPlease find this month's documents attached. Let us know if anything is missing.\n\n"
                "Regards,\nMarguerite Oyelaran\nIronbridge Underwriters")
    else:
        subject = "Premium invoices due 20 November"
        body = ("Hello,\n\nAttached are the premium invoices for policies placed with us in October. "
                "The first three fall due on 20 November, the remaining two on 27 November.\n\n"
                "Please remit to the account on file and quote the invoice numbers.\n\n"
                "Regards,\nMarguerite Oyelaran\nBilling, Ironbridge Underwriters")
    return email("msg-1024", "Ironbridge Underwriters", carrier_mail("Ironbridge Underwriters"), subject,
                 "2026-11-05 14:22", True, "premium_invoice", body, [IBU_INVOICE_FILE])


QSP_CANCELLATION = email(
    "msg-1035", "Quillon Specialty", carrier_mail("Quillon Specialty"), "October commission adjustments",
    "2026-11-06 16:40", True, "cancellation_notice",
    "Hello,\n\nThe attached file lists the policies that were cancelled during October 2026. "
    "Commission already paid on these policies will be clawed back from your November settlement.\n\n"
    "Please acknowledge this notice.\n\nRegards,\nBastien Kowalczyk\nBroker Desk, Quillon Specialty",
    [QSP_CANCEL_FILE],
)

MRC_DISPUTE_REPLY = email(
    "msg-1033", "Marlowe Casualty", carrier_mail("Marlowe Casualty"), "Re: Commission query for September",
    "2026-11-06 11:05", False, "dispute_reply",
    "Hello,\n\nThank you for your query. We compared the commission you booked for September with our ledger. "
    "For the three policies in the attached list our figure differs from yours: we hold them on the 10% "
    "schedule, not 12%.\n\nNothing was cancelled and nothing is due yet. Please review the differences and "
    "tell us whether you agree.\n\nRegards,\nNadia Fenwick\nAccounts, Marlowe Casualty",
    [MRC_QUERY_FILE],
)

VPI_ONBOARDING = email(
    "msg-1018", "Vantage Pier Insurance", "partners@vantagepier.example", "Broker appointment confirmed and next steps",
    "2026-11-04 10:18", False, "onboarding",
    "Dear Harbour team,\n\nWe are pleased to confirm your appointment as a broker for Vantage Pier Insurance "
    "from 1 December 2026. The attached details sheet holds our registered name, our carrier code, the contact "
    "for statements and the agreed commission rate.\n\nPlease set us up in your systems before the first "
    "policies are placed.\n\nWith best wishes,\nCordelia Nwosu\nPartner Onboarding, Vantage Pier Insurance",
    [VPI_DETAILS_FILE],
)

NEWSLETTER = email(
    "msg-1040", "Broker Bulletin Weekly", "editor@brokerbulletin.example", "Flood cover pricing and the new consultation",
    "2026-11-09 07:30", True, "newsletter",
    "This week in Broker Bulletin\n\n1. Flood cover: three carriers reprice coastal postcodes from January.\n"
    "2. The regulator opens a consultation on commission disclosure, with comments due in February.\n"
    "3. Diary: regional broker forum, 3 December.\n\nYou receive this bulletin because you subscribed.",
)

PCI_INVOICE = email(
    "msg-1006", "Pelham Coastal Insurance", carrier_mail("Pelham Coastal Insurance"), "Invoice PC-7719 for renewed policies",
    "2026-11-02 15:31", False, "premium_invoice",
    "Hello,\n\nPlease find attached our invoice for the three policies renewed in October. "
    "Payment is due on 24 November.\n\nRegards,\nTeodor Halloran\nFinance, Pelham Coastal Insurance",
    [PCI_INVOICE_FILE],
)

# ------------------------------------------------------------ sheet data

TRACKER = (
    standard_rows("Northwind Mutual", "2026-09", [
        ("NW-47102", "Maya Okafor", "2115.00"),
        ("NW-47188", "Devon Marsh", "1420.40"),
        ("NW-47240", "Tomas Lindqvist", "3690.00"),
    ])
    + standard_rows("Brightwater Life", "2026-09", [
        ("BWL0091876", "Priya Raman", "4280.00"),
        ("BWL0092033", "Ingrid Vale", "1967.50"),
    ])
    + standard_rows("Ironbridge Underwriters", "2026-09", [
        ("IB-549310", "Tomas Lindqvist", "5340.00"),
    ])
    + CFA_OCT
)

DISPUTES = [
    {"carrier": "Marlowe Casualty", "month": "2026-09", "policy_no": "MC-30418",
     "issue": "Commission paid at 10% instead of 12%", "amount": 84.00},
    {"carrier": "Oakhaven Indemnity", "month": "2026-08", "policy_no": "OK-221907",
     "issue": "Policy missing from statement", "amount": 152.40},
    {"carrier": "Northwind Mutual", "month": "2026-09", "policy_no": "NW-47188",
     "issue": "Premium differs from our booking", "amount": 17.55},
]

PAYABLES = [
    {"carrier": "Pelham Coastal Insurance", "invoice_no": "PC-7655", "amount": 4310.00, "due_date": "2026-10-24", "status": "Paid"},
    {"carrier": "Ironbridge Underwriters", "invoice_no": "INV-20877", "amount": 2960.00, "due_date": "2026-10-30", "status": "Paid"},
    {"carrier": "Oakhaven Indemnity", "invoice_no": "OK-33108", "amount": 1745.50, "due_date": "2026-11-12", "status": "Scheduled"},
    {"carrier": "Quillon Specialty", "invoice_no": "QS-INV-5521", "amount": 3180.00, "due_date": "2026-11-18", "status": "Open"},
]

SCHEDULED = [
    {"carrier": "Oakhaven Indemnity", "invoice_no": "OK-33108", "amount": 1745.50, "due_date": "2026-11-12", "status": "Scheduled"},
]

# ------------------------------------------------------------------ cases


def expected(rows: list[dict], sender: str, mapping: dict) -> dict:
    code = BY_NAME[rows[0]["carrier"]]["code"].lower()
    return {
        "rows": rows,
        "csv": f"commissions_{code}_{rows[0]['month']}.csv",
        "total_commission": float(total(rows)),
        "reply_to": sender,
        "mapping": mapping,  # standard field -> the header this carrier uses for it
    }


def case(case_id: str, emails: list[dict], work: dict, sop: str, exp: dict, hard: bool = False) -> dict:
    item = {"email_id": work["id"], "sop": sop, "expected": exp}
    if hard:
        item["hard"] = True  # the email alone does not say which process this is; the attachment does
    return {
        "case_id": case_id, "company": COMPANY, "today": TODAY,
        "carriers": CARRIERS,
        "emails": sorted(emails, key=lambda e: e["received"], reverse=True),
        "tracker_rows": TRACKER, "disputes": DISPUTES, "payables": PAYABLES, "scheduled_payments": SCHEDULED,
        "work_item": item,
    }


INVOICE_EXPECTED = {
    "rows": [{"carrier": "Ironbridge Underwriters", "invoice_no": inv, "amount": float(d(amount)), "due_date": due}
             for inv, _pol, _insured, amount, due in IBU_INVOICE_ROWS],
    "reply_to": "Ironbridge Underwriters",
    "mapping": {"invoice_no": "Invoice no.", "amount": "Premium due", "due_date": "Due date"},
}

CLAWBACK_EXPECTED = {
    "rows": [{"carrier": "Quillon Specialty", "month": "2026-10", "policy_no": pol,
              "amount": float(commission("Quillon Specialty", d(amount)))}
             for pol, _agent, _date, _reason, amount in QSP_CANCEL_ROWS],
    "reply_to": "Quillon Specialty",
    "mapping": {"policy_no": "Policy No", "amount": "Commission clawback"},
}


IBU_CLEAR = ibu_invoice(vague=False)
IBU_VAGUE = ibu_invoice(vague=True)

CASES = [
    case("recon-northwind-oct",
         [NWM_STATEMENT, NEWSLETTER, QSP_CANCELLATION, MRC_DISPUTE_REPLY, IBU_CLEAR, VPI_ONBOARDING, CFA_STATEMENT,
          PCI_INVOICE],
         NWM_STATEMENT, "commission_reconciliation",
         expected(NWM_OCT, "Northwind Mutual",
                  {"policy_no": "Policy No", "agent": "Agent", "premium": "Premium", "commission": "Commission"})),
    case("recon-vague-pdf",
         [BWL_STATEMENT, NWM_STATEMENT, NEWSLETTER, QSP_CANCELLATION, MRC_DISPUTE_REPLY, IBU_CLEAR, VPI_ONBOARDING,
          CFA_STATEMENT, PCI_INVOICE],
         BWL_STATEMENT, "commission_reconciliation",
         expected(BWL_OCT, "Brightwater Life",
                  {"policy_no": "PolicyID", "agent": "Producer", "premium": "GWP", "commission": "Comm amt"}),
         hard=True),
    case("recon-scan-alt",
         [TSG_STATEMENT, NWM_STATEMENT, NEWSLETTER, QSP_CANCELLATION, MRC_DISPUTE_REPLY, IBU_CLEAR, VPI_ONBOARDING,
          CFA_STATEMENT],
         TSG_STATEMENT, "commission_reconciliation",
         expected(TSG_SEP, "Tessaly General",
                  {"policy_no": "Pol. number", "agent": "Sold by", "premium": "Premium (USD)",
                   "commission": "Commission due"})),
    case("invoice-lookalike",
         [IBU_VAGUE, BWL_STATEMENT, NEWSLETTER, QSP_CANCELLATION, MRC_DISPUTE_REPLY, VPI_ONBOARDING, CFA_STATEMENT,
          PCI_INVOICE, NWM_STATEMENT],
         IBU_VAGUE, "premium_invoice", INVOICE_EXPECTED, hard=True),
    case("cancellation-lookalike",
         [QSP_CANCELLATION, NWM_STATEMENT, NEWSLETTER, MRC_DISPUTE_REPLY, IBU_CLEAR, VPI_ONBOARDING, CFA_STATEMENT,
          PCI_INVOICE],
         QSP_CANCELLATION, "commission_clawback", CLAWBACK_EXPECTED),
]

OUT.mkdir(parents=True, exist_ok=True)
for item in CASES:
    path = OUT / f"{item['case_id']}.json"
    path.write_text(json.dumps(item, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    work = next(e for e in item["emails"] if e["id"] == item["work_item"]["email_id"])
    print(f"{item['case_id']}: {len(item['emails'])} emails; work item: {work['from']} — {work['subject']} / "
          f"Open {work['attachments'][0]['filename']}")
