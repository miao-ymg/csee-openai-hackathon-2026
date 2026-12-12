"""Writes the 16 labelled desk cases into desk/data/. Run with the project folder as argument.

Work items are written by hand below; the other emails of each inbox are built from templates
with a random generator seeded by the case id, so every inbox is different but reproducible.
"""
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ROOT))
from encore import sop as S  # noqa: E402

OUT = ROOT / "desk" / "data"
TODAY = "2026-11-09"
EXISTING = {"recon-northwind-oct", "recon-vague-pdf", "recon-scan-alt", "invoice-lookalike", "cancellation-lookalike"}
TYPES = {"commission_statement", "premium_invoice", "cancellation_notice", "dispute_reply", "onboarding",
         "newsletter", "information_request"}


def carrier(name, code, email, rate, contact, dept, pol):
    return {"name": name, "code": code, "email": email, "rate": rate, "contact": contact, "dept": dept, "pol": pol}


BASE = [
    carrier("Northwind Mutual", "NWM", "statements@northwindmutual.example", 12.5, "Elise Brandt", "Agency Accounts",
            lambda r: f"NW-{r.randint(48800, 49990)}"),
    carrier("Brightwater Life", "BWL", "agency.accounts@brightwaterlife.example", 10.0, "Hal Demarco",
            "Agency Accounts", lambda r: f"BWL00{r.randint(94000, 95990)}"),
    carrier("Tessaly General", "TSG", "broker.services@tessalygeneral.example", 15.0, "Winifred Aslan",
            "Broker Services", lambda r: f"TG/22-{r.randint(510, 990):04d}"),
    carrier("Calder Finch Assurance", "CFA", "commissions@calderfinch.example", 11.0, "Jonas Petrakis",
            "Commissions Team", lambda r: f"CF-{r.randint(7840, 7990)}-{r.choice('ABC')}"),
    carrier("Ironbridge Underwriters", "IBU", "billing@ironbridgeuw.example", 9.5, "Marguerite Oyelaran", "Billing",
            lambda r: f"IB-{r.randint(552000, 553990)}"),
    carrier("Quillon Specialty", "QSP", "brokerdesk@quillonspecialty.example", 14.0, "Bastien Kowalczyk",
            "Broker Desk", lambda r: f"QS-{r.randint(118400, 118990)}"),
    carrier("Marlowe Casualty", "MRC", "accounts@marlowecasualty.example", 12.0, "Nadia Fenwick", "Accounts",
            lambda r: f"MC-{r.randint(30500, 30990)}"),
    carrier("Pelham Coastal Insurance", "PCI", "finance@pelhamcoastal.example", 13.0, "Teodor Halloran", "Finance",
            lambda r: f"PCI-2204-{r.randint(150, 990)}"),
    carrier("Oakhaven Indemnity", "OKI", "remittances@oakhaven.example", 8.0, "Rosalind Achterberg", "Remittances",
            lambda r: f"OK-{r.randint(222000, 222990)}"),
]
EXTRA = [
    carrier("Saltmarsh Life", "SML", "accounts@saltmarshlife.example", 10.5, "Ottilie Brandvold", "Accounts",
            lambda r: f"SL-{r.randint(90600, 90990)}"),
    carrier("Greyfriars General", "GFG", "broker.accounts@greyfriarsgeneral.example", 12.0, "Caspian Oyelowo",
            "Broker Accounts", lambda r: f"GF-{r.randint(204600, 204990)}"),
    carrier("Aldgate Marine", "ALM", "ledger@aldgatemarine.example", 13.5, "Isolde Marchetti", "Ledger",
            lambda r: f"AM-{r.randint(7800, 7990)}-{r.choice('CH')}"),
]
# Carriers that are not set up yet: they only appear as senders of onboarding emails.
NEWCOMERS = [
    {"name": "Vantage Pier Insurance", "code": "VPI", "email": "partners@vantagepier.example",
     "contact": "Cordelia Nwosu", "dept": "Partner Onboarding", "rate": "11.5%"},
    {"name": "Wexcombe Mutual", "code": "WXM", "email": "appointments@wexcombemutual.example",
     "contact": "Anselm Trevithick", "dept": "Broker Appointments", "rate": "12.0%"},
    {"name": "Harlow Reach Assurance", "code": "HRA", "email": "newbrokers@harlowreach.example",
     "contact": "Philippa Adeyemi-Stone", "dept": "Distribution", "rate": "10.0%"},
]
AGENTS = ["Maya Okafor", "Tomas Lindqvist", "Ingrid Vale", "Devon Marsh", "Priya Raman"]
INSUREDS = ["Harrow Vale Cycles", "Pennant Row Books", "Linden Quay Cafe", "Starling Yard Joinery",
            "Coppergate Optics", "Millrace Brewing Co", "Ashdown Court Vets", "Fenwater Marina",
            "Greenlaw Print Works", "Tollgate Motors", "Whinfell Dairy", "Larchmont Studios",
            "Castellan Freight Ltd", "Sorrel Lane Dental", "Brackenfield Nursery", "Tidewell Boatyard"]
LINES = ["Commercial liability", "Fleet auto", "Cyber", "Marine cargo", "Professional liability", "Property",
         "Term life", "Income protection"]
REASONS = ["Insured request", "Non-payment", "Business sold", "Replaced by new policy"]
VAGUE_SUBJECTS = ["October documents", "Documents for your attention", "File attached"]
VAGUE_BODIES = [
    "Hello,\n\nPlease find the file attached.\n\nKind regards,\n{contact}\n{name}",
    "Hello,\n\nPlease find this month's file attached. Let us know that it reached you.\n\nRegards,\n{contact}\n{name}",
    "Good morning,\n\nPlease see the attached document.\n\nRegards,\n{contact}\n{name}",
]


def fmt(x, style):
    text = f"{x:.2f}" if style == "plain" else f"{x:,.2f}"
    return "$" + text if style == "dollar" else text


def slug(c):
    return c["name"].split()[0].lower()


def sign(c):
    return f"{c['contact']}\n{c['dept']}, {c['name']}"


def attachment(filename, kind, title_lines, columns, rows, total_line=""):
    return {"filename": filename, "kind": kind, "title_lines": title_lines, "columns": columns, "rows": rows,
            "total_line": total_line}


def email(c, subject, body, type_, attachments=()):
    return {"from": c["name"], "from_email": c["email"], "subject": subject, "body": body, "type": type_,
            "attachments": list(attachments)}


def amounts(r, n, low=800, high=6400):
    return [round(float(r.randint(low, high) + r.choice([0, 0, 0, 0.5, 0.2, 0.75, 0.4])), 2) for _ in range(n)]


def days(r, n, month=10):
    return sorted(r.sample(range(1, 29), n))


def table(layout, records, c, r, total_of=None):
    """An attachment from a layout (columns as (header, record key)) and a list of record dicts."""
    style = layout["style"]
    rows = [[fmt(rec[key], style) if isinstance(rec[key], float) else str(rec[key]) for _, key in layout["cols"]]
            for rec in records]
    names = {"name": c["name"], "code": c["code"], "slug": slug(c), "n": r.randint(1100, 9800)}
    total = ""
    if layout.get("total") and total_of:
        total = layout["total"].format(total=fmt(round(sum(rec[total_of] for rec in records), 2), style))
    return attachment(layout["file"].format(**names), layout["kind"],
                      [line.format(**names) for line in layout.get("title") or []],
                      [header for header, _ in layout["cols"]], rows, total)


# ------------------------------------------------------------- other emails

STATEMENT_LAYOUTS = [
    {"kind": "csv", "style": "plain", "file": "{slug}_2026-10.csv",
     "cols": [("Policy No", "pol"), ("Effective date", "iso"), ("Agent", "agent"), ("Premium", "prem"),
              ("Commission", "comm")]},
    {"kind": "pdf", "style": "comma", "file": "{code}-000{n}.pdf", "total": "Total comm amt: {total}",
     "title": ["{name}", "Producer compensation summary", "Period 2026-10",
               "Prepared for: Harbour Insurance Brokers"],
     "cols": [("Producer", "agent"), ("PolicyID", "pol"), ("Line of business", "line"), ("GWP", "prem"),
              ("Comm amt", "comm")]},
    {"kind": "scan", "style": "dollar", "file": "{slug}_scan_{n}.pdf", "total": "Total commission due: {total}",
     "title": ["{name}", "Broker commission statement", "Statement period: October 2026",
               "Broker: Harbour Insurance Brokers"],
     "cols": [("Pol. number", "pol"), ("Sold by", "agent"), ("Effective date", "dmy"), ("Premium (USD)", "prem"),
              ("Commission due", "comm")]},
    {"kind": "csv", "style": "plain", "file": "{slug}_2026-10.csv",
     "cols": [("Broker", "agent"), ("Policy #", "pol"), ("Line of business", "line"), ("Written premium", "prem"),
              ("Comm.", "comm")]},
]
STATEMENT_TEXTS = [
    ("October commission statement",
     "Hello,\n\nPlease find attached the commission statement for policies written in October 2026. Payment will follow by bank transfer on 16 November.\n\nKindly confirm receipt.\n\nBest regards,\n{sign}"),
    ("Commission statement 2026-10",
     "Good morning,\n\nAttached is your commission statement for October 2026. Settlement is due on 12 November.\n\nPlease confirm receipt.\n\nRegards,\n{sign}"),
    ("Your commission for October",
     "Hello,\n\nThe attached statement lists the policies your agents placed with us in October 2026 and the commission we owe you on each.\n\nPlease confirm once it is booked.\n\nKind regards,\n{sign}"),
]


def statement(c, r, layout, vague=None, text=0):
    n = r.randint(5, 7)
    records = [{"pol": c["pol"](r), "agent": r.choice(AGENTS), "line": r.choice(LINES), "prem": prem,
                "comm": round(prem * c["rate"] / 100, 2), "iso": f"2026-10-{day:02d}", "dmy": f"{day:02d} Oct 2026"}
               for prem, day in zip(amounts(r, n), days(r, n))]
    subject, body = STATEMENT_TEXTS[text % len(STATEMENT_TEXTS)]
    if vague:
        subject, body = vague, r.choice(VAGUE_BODIES)
    return email(c, subject, body.format(sign=sign(c), **c), "commission_statement",
                 [table(STATEMENT_LAYOUTS[layout], records, c, r, "comm")])


INVOICE_LAYOUTS = [
    {"kind": "pdf", "style": "comma", "file": "{code}-INV-{n}.pdf", "total": "Total premium due: {total}",
     "title": ["{name}", "Premium invoice", "Period 2026-10", "Bill to: Harbour Insurance Brokers"],
     "cols": [("Invoice no.", "inv"), ("Policy no.", "pol"), ("Insured", "insured"), ("Premium due", "amount"),
              ("Due date", "due")]},
    {"kind": "csv", "style": "plain", "file": "{slug}_invoices_2026-10.csv",
     "cols": [("Invoice #", "inv"), ("Insured", "insured"), ("Amount due", "amount"), ("Due", "due")]},
]
INVOICE_TEXTS = [
    ("Premium invoices due 20 November",
     "Hello,\n\nAttached are the premium invoices for policies placed with us in October. Please remit to the account on file and quote the invoice numbers.\n\nRegards,\n{sign}"),
    ("Invoices for October premiums",
     "Hello,\n\nPlease find attached our invoices for the premiums you collected for us in October. Each one is payable by its due date.\n\nRegards,\n{sign}"),
]


def invoice(c, r, layout, vague=None, text=0):
    n = r.randint(3, 5)
    first = r.randint(20100, 79000)
    due = r.choice(["2026-11-20", "2026-11-24", "2026-11-27"])
    records = [{"inv": f"INV-{first + i}", "pol": c["pol"](r), "insured": insured, "amount": amount, "due": due}
               for i, (amount, insured) in enumerate(zip(amounts(r, n, 900, 5200), r.sample(INSUREDS, n)))]
    subject, body = INVOICE_TEXTS[text % len(INVOICE_TEXTS)]
    if vague:
        subject, body = vague, r.choice(VAGUE_BODIES)
    return email(c, subject, body.format(sign=sign(c), **c), "premium_invoice",
                 [table(INVOICE_LAYOUTS[layout], records, c, r, "amount")])


CANCELLATION_LAYOUTS = [
    {"kind": "csv", "style": "plain", "file": "{slug}_2026-10.csv",
     "cols": [("Policy No", "pol"), ("Agent", "agent"), ("Cancelled on", "iso"), ("Reason", "reason"),
              ("Premium returned", "prem"), ("Commission clawback", "comm")]},
    {"kind": "pdf", "style": "dollar", "file": "{code}-CN-{n}.pdf", "total": "Total clawback: {total}",
     "title": ["{name}", "Cancellation notice", "October 2026", "Broker: Harbour Insurance Brokers"],
     "cols": [("Policy number", "pol"), ("Insured", "insured"), ("Cancellation date", "dmy"),
              ("Clawback amount", "comm")]},
]
CANCELLATION_TEXTS = [
    ("October commission adjustments",
     "Hello,\n\nThe attached file lists the policies that were cancelled during October 2026. Commission already paid on these policies will be clawed back from your November settlement.\n\nPlease acknowledge this notice.\n\nRegards,\n{sign}"),
    ("Cancelled policies in October",
     "Hello,\n\nSome of the policies you placed with us were cancelled in October 2026. The attached notice shows the commission that has to be returned on each.\n\nPlease confirm the amounts.\n\nRegards,\n{sign}"),
]


def cancellation(c, r, layout, vague=None, text=0):
    n = r.randint(3, 5)
    records = [{"pol": c["pol"](r), "agent": r.choice(AGENTS), "insured": insured, "reason": r.choice(REASONS),
                "prem": prem, "comm": round(prem * c["rate"] / 100, 2), "iso": f"2026-10-{day:02d}",
                "dmy": f"{day:02d} Oct 2026"}
               for prem, day, insured in zip(amounts(r, n, 700, 3400), days(r, n), r.sample(INSUREDS, n))]
    subject, body = CANCELLATION_TEXTS[text % len(CANCELLATION_TEXTS)]
    if vague:
        subject, body = vague, r.choice(VAGUE_BODIES)
    return email(c, subject, body.format(sign=sign(c), **c), "cancellation_notice",
                 [table(CANCELLATION_LAYOUTS[layout], records, c, r, "comm")])


DISPUTE_LAYOUTS = [
    {"kind": "csv", "style": "plain", "file": "{slug}_query_2026-10.csv",
     "cols": [("Policy No", "pol"), ("Booked by Harbour", "ours"), ("Per carrier", "theirs"),
              ("Difference", "diff")]},
    {"kind": "pdf", "style": "comma", "file": "{code}-Q-{n}.pdf", "total": "Total variance: {total}",
     "title": ["{name}", "Commission figures under query", "Statement month: October 2026"],
     "cols": [("Policy #", "pol"), ("Your figure", "ours"), ("Our figure", "theirs"), ("Variance", "diff")]},
]
DISPUTE_TEXTS = [
    ("Query on October commission figures",
     "Hello,\n\nWe compared your booking confirmation for October 2026 with our ledger. For the policies in the attached list our commission figure differs from the one you booked.\n\nPlease review the differences and tell us your position.\n\nRegards,\n{sign}"),
    ("Commission figures: differences found",
     "Hello,\n\nOur month-end check found differences between the commission you booked for October 2026 and our own figures. The attached list shows both figures for each policy.\n\nPlease come back to us once you have looked into it.\n\nRegards,\n{sign}"),
]


def dispute(c, r, layout, vague=None, text=0):
    n = r.randint(2, 4)
    records = []
    for prem in amounts(r, n, 1200, 5200):
        ours = round(prem * c["rate"] / 100, 2)
        theirs = round(prem * (c["rate"] - 1) / 100, 2)
        records.append({"pol": c["pol"](r), "ours": ours, "theirs": theirs, "diff": round(ours - theirs, 2)})
    subject, body = DISPUTE_TEXTS[text % len(DISPUTE_TEXTS)]
    if vague:
        subject, body = vague, r.choice(VAGUE_BODIES)
    return email(c, subject, body.format(sign=sign(c), **c), "dispute_reply",
                 [table(DISPUTE_LAYOUTS[layout], records, c, r, "diff")])


def dispute_answer(c, r):
    """The carrier answers a dispute we raised: nothing to do but read it."""
    policy, amount = c["pol"](r), fmt(r.choice([42.0, 61.5, 84.0, 117.3]), "plain")
    body = (f"Hello,\n\nThank you for raising this. We have reviewed policy {policy} and agree that commission for "
            f"September was calculated at the wrong rate. The shortfall of {amount} will be added to your November "
            f"statement.\n\nNo further action is needed on your side.\n\nRegards,\n{sign(c)}")
    return email(c, f"Re: Commission query on policy {policy}", body, "dispute_reply")


ONBOARDING_TEXTS = [
    ("Broker appointment confirmed and next steps",
     "Dear Harbour team,\n\nWe are pleased to confirm your appointment as a broker for {name} from 1 December 2026. The attached sheet holds our carrier code, the agreed commission rate and the contact for statements.\n\nPlease set us up in your systems before the first policies are placed.\n\nWith best wishes,\n{sign}"),
    ("Our carrier details for your records",
     "Dear Harbour team,\n\nFollowing the signed agreement, please find our carrier details attached so that you can add {name} to your systems.\n\nLet us know once this is done.\n\nWith best wishes,\n{sign}"),
]


def onboarding(c, r, vague=None, text=0):
    sheet = attachment(f"{slug(c)}_carrier_details.pdf" if not vague else f"{c['code']}-form-{r.randint(11, 98)}.pdf",
                       "pdf", [c["name"], "Carrier details sheet", "Appointment effective December 2026"],
                       ["Carrier name", "Carrier code", "Contact email", "Commission rate"],
                       [[c["name"], c["code"], "statements@" + c["email"].split("@")[1], c["rate"]]])
    subject, body = ONBOARDING_TEXTS[text % len(ONBOARDING_TEXTS)]
    if vague:
        subject, body = vague, r.choice(VAGUE_BODIES)
    return email(c, subject, body.format(sign=sign(c), **c), "onboarding", [sheet])


NEWSLETTERS = [
    ({"name": "Broker Bulletin Weekly", "email": "editor@brokerbulletin.example"},
     "Flood cover pricing and the new consultation",
     "This week in Broker Bulletin\n\n1. Flood cover: three carriers reprice coastal postcodes from January.\n2. The regulator opens a consultation on commission disclosure, with comments due in February.\n3. Diary: regional broker forum, 3 December.\n\nYou receive this bulletin because you subscribed."),
    ({"name": "Regional Brokers Forum", "email": "events@regionalbrokersforum.example"},
     "Programme for the December forum",
     "Regional Brokers Forum, 3 December\n\nThe programme is now final: a morning on cyber cover for small firms, an afternoon panel on commission disclosure, and a closing reception.\n\nRegistration closes on 20 November. No reply is needed."),
    ({"name": "Insurance Ledger Digest", "email": "digest@insuranceledger.example"},
     "Five things in broker finance this week",
     "Insurance Ledger Digest\n\n1. Two carriers move to monthly settlement.\n2. A reader survey on reconciliation tools.\n3. Why clawback clauses are getting longer.\n4. Year-end close: a checklist.\n5. People moves.\n\nYou can unsubscribe at any time."),
]
INFO_TEXTS = [
    ("Are your bank details unchanged?",
     "Hello,\n\nBefore we release the next commission payment we are checking the records of all brokers. Could you confirm that the bank details we hold for Harbour Insurance Brokers are unchanged since the last payment?\n\nA short reply is enough.\n\nRegards,\n{sign}"),
    ("Please confirm your address for statements",
     "Hello,\n\nWe are updating our broker records. Could you confirm that statements should still be sent to this finance desk address?\n\nThank you,\n{sign}"),
    ("One question for our broker file",
     "Hello,\n\nOur compliance team asks every broker once a year: is the contact person we hold for Harbour Insurance Brokers finance still the right one? A reply to this message is all we need.\n\nRegards,\n{sign}"),
]


def newsletter(r, index):
    sender, subject, body = NEWSLETTERS[index % len(NEWSLETTERS)]
    return email(sender, subject, body, "newsletter")


def out_of_office(c, r):
    body = (f"Thank you for your message.\n\nI am out of the office until Monday 16 November and will answer after "
            f"my return. For urgent matters please write to {c['email']}.\n\n{c['contact']}\n{c['name']}")
    return email(c, "Automatic reply: booking confirmation", body, "newsletter")


def info_request(c, r, index):
    subject, body = INFO_TEXTS[index % len(INFO_TEXTS)]
    return email(c, subject, body.format(sign=sign(c), **c), "information_request")


# ------------------------------------------------------------ the work items

def by_name(name):
    return next(c for c in BASE + EXTRA if c["name"] == name)


def work_items():
    items = []

    def add(case_id, sop, split, hard, mail, mapping=None, month=None, unseen=False, extra=None, booked=None):
        items.append({"case_id": case_id, "sop": sop, "split": split, "hard": hard, "email": mail,
                      "mapping": mapping, "month": month, "unseen": unseen, "extra": extra, "booked": booked or []})

    # ---- premium invoices
    c = by_name("Marlowe Casualty")
    add("invoice-marlowe-oct", "premium_invoice", "heldout", False, email(
        c, "Premium invoices for October 2026",
        "Hello,\n\nAttached are our invoices for the premiums you collected on our behalf in October 2026: four invoices, each payable by the due date shown.\n\nPlease schedule them and confirm.\n\nRegards,\n" + sign(c),
        "premium_invoice", [attachment(
            "marlowe_premium_invoices_2026-10.csv", "csv", [],
            ["Invoice no.", "Policy no.", "Insured", "Amount due", "Due date"],
            [["MC-INV-4410", "MC-31207", "Harrow Vale Cycles", "2140.00", "2026-11-20"],
             ["MC-INV-4411", "MC-31219", "Pennant Row Books", "985.50", "2026-11-20"],
             ["MC-INV-4412", "MC-31244", "Linden Quay Cafe", "3310.00", "2026-11-27"],
             ["MC-INV-4413", "MC-31260", "Starling Yard Joinery", "1725.25", "2026-11-27"]])]),
        {"invoice_no": "Invoice no.", "amount": "Amount due", "due_date": "Due date"}, "2026-10")

    c = by_name("Oakhaven Indemnity")
    add("invoice-oakhaven-hard", "premium_invoice", "tune", True, email(
        c, "October documents",
        "Hello,\n\nPlease find the file attached.\n\nKind regards,\n" + c["contact"] + "\n" + c["name"],
        "premium_invoice", [attachment(
            "OK-ACC-88213.pdf", "pdf",
            ["Oakhaven Indemnity", "Account summary for Harbour Insurance Brokers",
             "Premiums collected on our behalf, October 2026"],
            ["Pay by", "Inv. no.", "Client", "Gross premium", "Less commission", "Total payable"],
            [["2026-11-21", "OK-33240", "Coppergate Optics", "$2,850.00", "$228.00", "$2,622.00"],
             ["2026-11-21", "OK-33241", "Millrace Brewing Co", "$4,120.00", "$329.60", "$3,790.40"],
             ["2026-11-28", "OK-33242", "Ashdown Court Vets", "$1,365.00", "$109.20", "$1,255.80"]],
            "Total payable: $7,668.20")]),
        {"invoice_no": "Inv. no.", "amount": "Total payable", "due_date": "Pay by"}, "2026-10", unseen=True)

    # ---- cancelled policies, commission to return
    c = by_name("Tessaly General")
    add("clawback-tessaly-oct", "commission_clawback", "heldout", False, email(
        c, "Cancellation notice for October 2026",
        "Dear colleagues,\n\nThe attached notice lists three policies that were cancelled in October 2026. The commission we paid you on them has to be returned and will be netted against your next settlement.\n\nPlease confirm the amounts.\n\nKind regards,\n" + sign(c),
        "cancellation_notice", [attachment(
            "tessaly_cancellations_oct.pdf", "pdf",
            ["Tessaly General", "Notice of cancelled policies", "October 2026", "Broker: Harbour Insurance Brokers"],
            ["Policy No", "Insured", "Cancelled on", "Commission paid", "Commission to return"],
            [["TG/22-0388", "Fenwater Marina", "07 Oct 2026", "$412.50", "$412.50"],
             ["TG/22-0402", "Greenlaw Print Works", "16 Oct 2026", "$276.00", "$184.00"],
             ["TG/22-0419", "Tollgate Motors", "24 Oct 2026", "$590.25", "$295.13"]],
            "Total commission to return: $891.63")]),
        {"policy_no": "Policy No", "amount": "Commission to return"}, "2026-10")

    c = by_name("Saltmarsh Life")
    add("clawback-saltmarsh-hard", "commission_clawback", "tune", True, email(
        c, "October documents",
        "Hello,\n\nPlease find this month's file attached.\n\nRegards,\n" + c["contact"] + "\n" + c["name"],
        "cancellation_notice", [attachment(
            "SML_scan_20411.pdf", "scan",
            ["Saltmarsh Life", "Policies ended before term", "Processed in October 2026",
             "Broker: Harbour Insurance Brokers"],
            ["Policy #", "Agent", "Premium refunded", "Commission clawback"],
            [["SL-90412", "Priya Raman", "1,480.00", "155.40"],
             ["SL-90455", "Devon Marsh", "2,215.00", "232.58"],
             ["SL-90471", "Maya Okafor", "940.00", "98.70"],
             ["SL-90502", "Ingrid Vale", "3,060.00", "321.30"]],
            "Total commission clawback: 807.98")]),
        {"policy_no": "Policy #", "amount": "Commission clawback"}, "2026-10")

    # ---- the carrier disputes what we booked
    c = by_name("Greyfriars General")
    add("dispute-greyfriars-oct", "commission_dispute", "tune", False, email(
        c, "Query on your October 2026 commission booking",
        "Hello,\n\nWe have compared your booking confirmation for October 2026 with our ledger. For the three policies in the attached file our commission figure is lower than the one you booked.\n\nPlease review the differences and let us know your position.\n\nRegards,\n" + sign(c),
        "dispute_reply", [attachment(
            "greyfriars_commission_query_2026-10.csv", "csv", [],
            ["Policy No", "Agent", "Booked by Harbour", "Per Greyfriars", "Difference"],
            [["GF-204418", "Tomas Lindqvist", "384.00", "352.00", "32.00"],
             ["GF-204460", "Maya Okafor", "516.00", "473.00", "43.00"],
             ["GF-204497", "Devon Marsh", "228.60", "209.55", "19.05"]])]),
        {"policy_no": "Policy No", "amount": "Difference"}, "2026-10",
        booked=[("2026-10", "GF-204418", "Tomas Lindqvist", 3200.0, 384.0),
                ("2026-10", "GF-204460", "Maya Okafor", 4300.0, 516.0),
                ("2026-10", "GF-204497", "Devon Marsh", 1905.0, 228.6)])

    c = by_name("Aldgate Marine")
    add("dispute-aldgate-hard", "commission_dispute", "tune", True, email(
        c, "October documents",
        "Hello,\n\nPlease find the file attached. Let us know that it reached you.\n\nRegards,\n" + c["contact"] + "\n" + c["name"],
        "dispute_reply", [attachment(
            "ALM-REV-0457.pdf", "pdf",
            ["Aldgate Marine", "Commission review", "Statement month: October 2026",
             "Items where our ledger differs from your booking"],
            ["Policy #", "Agent", "Commission you booked", "Commission per our ledger", "Difference"],
            [["AM-7710-C", "Ingrid Vale", "1,012.50", "937.50", "75.00"],
             ["AM-7732-H", "Priya Raman", "648.00", "600.00", "48.00"],
             ["AM-7749-C", "Tomas Lindqvist", "432.00", "400.00", "32.00"],
             ["AM-7761-H", "Devon Marsh", "877.50", "812.50", "65.00"]],
            "Total difference: 220.00")]),
        {"policy_no": "Policy #", "amount": "Difference"}, "2026-10",
        booked=[("2026-10", "AM-7710-C", "Ingrid Vale", 7500.0, 1012.5),
                ("2026-10", "AM-7732-H", "Priya Raman", 4800.0, 648.0),
                ("2026-10", "AM-7749-C", "Tomas Lindqvist", 3200.0, 432.0),
                ("2026-10", "AM-7761-H", "Devon Marsh", 6500.0, 877.5)])

    c = by_name("Calder Finch Assurance")
    add("dispute-calderfinch-hard", "commission_dispute", "heldout", True, email(
        c, "Documents for your attention",
        "Good morning,\n\nPlease see the attached document.\n\nRegards,\n" + c["contact"] + "\n" + c["name"],
        "dispute_reply", [attachment(
            "CF_scan_3318.pdf", "scan",
            ["Calder Finch Assurance", "Commission figures under query", "Statement month: September 2026",
             "Broker: Harbour Insurance Brokers"],
            ["PolicyID", "Your figure", "Our figure", "Overstated by"],
            [["CF-7655-A", "$451.00", "$410.00", "$41.00"],
             ["CF-7671-B", "$308.00", "$280.00", "$28.00"],
             ["CF-7690-A", "$1,023.00", "$930.00", "$93.00"]],
            "Total overstated: $162.00")]),
        {"policy_no": "PolicyID", "amount": "Overstated by"}, "2026-09", unseen=True,
        booked=[("2026-09", "CF-7655-A", "Devon Marsh", 4100.0, 451.0),
                ("2026-09", "CF-7671-B", "Priya Raman", 2800.0, 308.0),
                ("2026-09", "CF-7690-A", "Maya Okafor", 9300.0, 1023.0)])

    # ---- new carriers
    c = {"name": "Lanternfield Insurance", "email": "partners@lanternfield.example", "contact": "Marisol Etxeberria",
         "dept": "Partner Onboarding"}
    add("onboarding-lanternfield", "carrier_onboarding", "heldout", False, email(
        c, "New carrier set-up: our details",
        "Dear Harbour team,\n\nThank you for agreeing to place business with us. The attached details sheet holds our registered name, our carrier code and the contact address for statements.\n\nPlease set us up in your systems and confirm once done.\n\nWith best wishes,\n" + sign(c),
        "onboarding", [attachment(
            "lanternfield_carrier_details.pdf", "pdf",
            ["Lanternfield Insurance", "Carrier details sheet", "Appointment effective November 2026"],
            ["Carrier name", "Carrier code", "Contact email", "Commission rate", "Settlement terms"],
            [["Lanternfield Insurance", "LFI", "statements@lanternfield.example", "12.0%", "30 days"]])]),
        {"name": "Carrier name", "code": "Carrier code", "contact_email": "Contact email"}, "2026-11")

    c = {"name": "Thornbury Marine Underwriters", "email": "broker.setup@thornburymarine.example",
         "contact": "Augustin Delacroix-Hume", "dept": "Broker Setup"}
    add("onboarding-thornbury-hard", "carrier_onboarding", "tune", True, email(
        c, "Documents for your attention",
        "Hello,\n\nPlease find the file attached.\n\nKind regards,\n" + c["contact"] + "\n" + c["name"],
        "onboarding", [attachment(
            "thornbury_2026-11.csv", "csv", [],
            ["Code", "Legal name", "Licence no.", "Accounts email", "Remit to"],
            [["TMU", "Thornbury Marine Underwriters", "LIC-4471902", "accounts@thornburymarine.example",
              "Thornbury Marine Underwriters, client account"]])]),
        {"name": "Legal name", "code": "Code", "contact_email": "Accounts email"}, "2026-11")

    c = {"name": "Ravenscar Casualty", "email": "appointments@ravenscarcasualty.example",
         "contact": "Leopold Ansbacher", "dept": "Appointments"}
    add("onboarding-ravenscar-hard", "carrier_onboarding", "tune", True, email(
        c, "File attached",
        "Hello,\n\nAs discussed, the file is attached.\n\nRegards,\n" + c["contact"] + "\n" + c["name"],
        "onboarding", [attachment(
            "RVC_form_B12.pdf", "scan",
            ["Ravenscar Casualty", "Broker appointment form B12", "Start of appointment: November 2026"],
            ["Company name", "Short code", "Statements email", "Licensed in"],
            [["Ravenscar Casualty", "RVC", "statements@ravenscarcasualty.example", "DE, MD, NJ"]])]),
        {"name": "Company name", "code": "Short code", "contact_email": "Statements email"}, "2026-11")

    # ---- questions that only need an answer
    c = by_name("Pelham Coastal Insurance")
    add("inforeq-pelham-bank", "information_request", "tune", False, email(
        c, "Are your bank details unchanged?",
        "Hello,\n\nBefore we release the October commission payment we are checking the records of all brokers. Could you confirm that the bank details we hold for Harbour Insurance Brokers are unchanged since the last payment?\n\nA short reply is enough.\n\nRegards,\n" + sign(c),
        "information_request"))

    c = by_name("Northwind Mutual")
    add("inforeq-northwind-address", "information_request", "heldout", False, email(
        c, "Quick question before the statement run",
        "Hello,\n\nWe are about to send the October commission statements. Could you confirm that this finance desk address is still the right one for statements, and that the remittance details you gave us last year still apply?\n\nThank you,\n" + sign(c),
        "information_request"))

    c = by_name("Ironbridge Underwriters")
    add("inforeq-ironbridge-check", "information_request", "tune", False, email(
        c, "Annual broker record check",
        "Hello,\n\nFor our annual broker review we need one confirmation from you: are the registered address and the tax number we hold for Harbour Insurance Brokers still valid? No forms or invoices are needed, a reply to this message is enough.\n\nRegards,\n" + sign(c),
        "information_request"))

    # ---- nothing to do but read and archive
    c = by_name("Brightwater Life")
    add("none-newsletter", "none", "tune", False, email(
        c, "Broker update: November edition",
        "Brightwater broker update\n\n1. Our new income protection product opens for quotes on 1 December.\n2. The broker portal is offline for maintenance on Saturday 14 November.\n3. Reminder: year-end statements are sent in the second week of January.\n\nYou receive this update as an appointed broker. No action is needed.",
        "newsletter"))

    c = by_name("Greyfriars General")
    add("none-notice-hard", "none", "heldout", True, email(
        c, "File attached",
        "Hello,\n\nPlease find the file attached.\n\nRegards,\n" + c["contact"] + "\n" + c["name"],
        "newsletter", [attachment(
            "GFG_notice_77.pdf", "pdf",
            ["Greyfriars General", "Office closure dates at year end", "For information only"],
            ["Office", "Closed from", "Reopens", "Urgent contact"],
            [["Broker Accounts", "24 Dec", "4 Jan", "duty.accounts@greyfriarsgeneral.example"],
             ["Claims", "25 Dec", "29 Dec", "claims.duty@greyfriarsgeneral.example"],
             ["Underwriting", "24 Dec", "4 Jan", "none"]])]))

    # ---- one more commission statement, with a column header no past run has seen
    c = by_name("Quillon Specialty")
    add("recon-quillon-unseen", "commission_reconciliation", "heldout", True, email(
        c, "October documents",
        "Hello,\n\nPlease find the monthly file attached.\n\nRegards,\n" + c["contact"] + "\n" + c["name"],
        "commission_statement", [attachment(
            "QSP_export_2026-10.csv", "csv", [],
            ["Sold by", "Pol. number", "Line of business", "GWP", "Earned comm."],
            [["Devon Marsh", "QS-119012", "Marine cargo", "2,400.00", "336.00"],
             ["Priya Raman", "QS-119047", "Professional liability", "1,875.00", "262.50"],
             ["Maya Okafor", "QS-119063", "Marine cargo", "3,260.00", "456.40"],
             ["Ingrid Vale", "QS-119088", "Cyber", "1,120.50", "156.87"],
             ["Tomas Lindqvist", "QS-119104", "Professional liability", "4,050.00", "567.00"]])]),
        {"policy_no": "Pol. number", "agent": "Sold by", "premium": "GWP", "commission": "Earned comm."}, "2026-10",
        unseen=True)
    return items


# ---------------------------------------------------------------- the inbox

def other_emails(item, carriers, r):
    """Seven to nine other emails so that every type is in the inbox and nothing singles out the work item."""
    work = item["email"]
    senders = [c for c in carriers if c["name"] != work["from"]]
    r.shuffle(senders)
    newcomers = [c for c in NEWCOMERS if c["name"] != work["from"]]
    r.shuffle(newcomers)
    take = iter(senders)
    # Vague subjects also appear on other emails; a hard work item shares its subject with one of them.
    vague = [work["subject"]] if item["hard"] else []
    vague += r.sample([s for s in VAGUE_SUBJECTS if s not in vague], 2 - len(vague))
    layouts = r.sample(range(len(STATEMENT_LAYOUTS)), 2)
    slots = {
        "commission_statement": lambda v: statement(next(take), r, layouts[0], v, r.randint(0, 2)),
        "premium_invoice": lambda v: invoice(next(take), r, r.randint(0, 1), v, r.randint(0, 1)),
        "cancellation_notice": lambda v: cancellation(next(take), r, r.randint(0, 1), v, r.randint(0, 1)),
        "dispute_reply": lambda v: (dispute(next(take), r, r.randint(0, 1), v, r.randint(0, 1))
                                    if v or r.random() < 0.5 else dispute_answer(next(take), r)),
        "onboarding": lambda v: onboarding(newcomers[0], r, None, r.randint(0, 1)),
        "newsletter": lambda v: newsletter(r, r.randint(0, 2)),
        "information_request": lambda v: info_request(next(take), r, r.randint(0, 2)),
    }
    kinds = [k for k in slots if k != work["type"]]
    # Which other emails get a vague subject: two with an attachment, of a kind other than the work item's.
    can_be_vague = [k for k in kinds if k in ("premium_invoice", "cancellation_notice", "dispute_reply")]
    vague_kinds = dict(zip(r.sample(can_be_vague, min(2, len(can_be_vague))), vague))
    out = [slots[k](vague_kinds.get(k)) for k in kinds]
    # Always a second commission statement from another carrier, in another layout.
    out.append(statement(next(take), r, layouts[1], None, r.randint(0, 2)))
    if work["type"] == "commission_statement":
        out.append(statement(next(take), r, layouts[0], None, r.randint(0, 2)))
    extra = r.choice(["none", "office", "same", "same"])
    if extra == "office" and work["type"] != "newsletter":
        out.append(out_of_office(next(take), r))
    elif extra == "same" and work["type"] in ("premium_invoice", "cancellation_notice", "dispute_reply"):
        out.append(slots[work["type"]](None))  # another email of the work item's own kind
    subjects = set()
    for mail in out:  # two commission statements may draw the same subject line
        while (mail["from"], mail["subject"]) in subjects or mail["subject"] in {m["subject"] for m in out if m is not mail and m["type"] == mail["type"] == "commission_statement"}:
            mail["subject"] = "Commission statement, October 2026"
            break
        subjects.add((mail["from"], mail["subject"]))
    return out


def stamp(emails, work, r):
    """Give every email a time and an id; the work item is recent and unread."""
    slots = [(day, hour, minute) for day in (2, 3, 4, 5, 6, 9) for hour in range(8, 18) for minute in (4, 17, 31, 46, 52)
             if (day, hour) < (9, 9)]
    times = sorted(r.sample(slots, len(emails) - 1))
    recent = [t for t in slots if t[0] >= 5 and t not in times]
    work_time = r.choice(recent)
    others = [m for m in emails if m is not work]
    r.shuffle(others)
    for mail, t in zip(others, times):
        mail["received"] = f"2026-11-{t[0]:02d} {t[1]:02d}:{t[2]:02d}"
        mail["unread"] = t[0] >= 6 and r.random() < 0.75
    work["received"] = f"2026-11-{work_time[0]:02d} {work_time[1]:02d}:{work_time[2]:02d}"
    work["unread"] = True
    ordered = sorted(emails, key=lambda m: m["received"])
    if sum(m["unread"] for m in ordered) < 3:  # unread must not single out the work item
        for mail in ordered[-3:]:
            mail["unread"] = True
    number = 2000 + r.randint(1, 40)
    for mail in ordered:
        number += r.randint(1, 6)
        mail["id"] = f"msg-{number}"
    ordered.reverse()  # newest first, as the inbox shows them
    keys = ["id", "from", "from_email", "subject", "received", "unread", "body", "type", "attachments"]
    return [{k: m[k] for k in keys} for m in ordered]


def ledger(item, carriers, r):
    """What is already in the sheets and the ERP: last month's work, nothing of the work item."""
    work = item["email"]
    pool = [c for c in carriers if c["name"] != work["from"]]
    booked_rows = [{"carrier": work["from"], "month": month, "policy_no": policy, "agent": agent, "premium": premium,
                    "commission": commission} for month, policy, agent, premium, commission in item["booked"]]
    tracker = []
    for c in r.sample(pool, 3):
        for premium in amounts(r, 3):
            tracker.append({"carrier": c["name"], "month": "2026-09", "policy_no": c["pol"](r),
                            "agent": r.choice(AGENTS), "premium": premium,
                            "commission": round(premium * c["rate"] / 100, 2)})
    tracker += booked_rows
    while len(tracker) < 10:
        c = r.choice(pool)
        premium = amounts(r, 1)[0]
        tracker.append({"carrier": c["name"], "month": "2026-09", "policy_no": c["pol"](r), "agent": r.choice(AGENTS),
                        "premium": premium, "commission": round(premium * c["rate"] / 100, 2)})
    issues = ["Commission paid at 10% instead of 12%", "Policy missing from statement",
              "Premium differs from our booking", "Commission paid twice"]
    disputes = [{"carrier": c["name"], "month": r.choice(["2026-08", "2026-09"]), "policy_no": c["pol"](r),
                 "issue": issue, "amount": round(float(r.randint(15, 190) + r.choice([0, 0.4, 0.55])), 2)}
                for c, issue in zip(r.sample(pool, 3), r.sample(issues, 3))]
    payables = []
    for c, (due, status) in zip(r.sample(pool, 4), [("2026-10-24", "Paid"), ("2026-10-30", "Paid"),
                                                    ("2026-11-12", "Scheduled"), ("2026-11-18", "Open")]):
        payables.append({"carrier": c["name"], "invoice_no": f"INV-{r.randint(10100, 19900)}",
                         "amount": amounts(r, 1, 1500, 4800)[0], "due_date": due, "status": status})
    scheduled = [dict(p) for p in payables if p["status"] == "Scheduled"]
    return tracker, disputes, payables, scheduled


def expected_of(item, sop):
    """The labels: the rows as the clerk should type them, read off the attachment by the hand-written mapping."""
    if not item["mapping"]:
        return {}
    work = item["email"]
    sheet = work["attachments"][0]
    rows = []
    for cells in sheet["rows"]:
        row = {}
        if sop.id == "commission_reconciliation":
            row = {"carrier": work["from"], "month": item["month"]}
        for field in sop.row_fields:
            cell = cells[sheet["columns"].index(item["mapping"][field.id])]
            row[field.id] = round(S.money(cell), 2) if field.kind == "money" else cell.strip()
        rows.append(row)
    expected = {"rows": rows, "mapping": item["mapping"], "month": item["month"]}
    if sop.id == "commission_reconciliation":
        code = by_name(work["from"])["code"].lower()
        expected |= {"csv": f"commissions_{code}_{item['month']}.csv",
                     "total_commission": round(sum(r["commission"] for r in rows), 2), "reply_to": work["from"]}
    return expected


def check(case, item, sop):
    """The rules the desk's own cases follow, plus the ones the labels need."""
    emails = case["emails"]
    assert 8 <= len(emails) <= 10, len(emails)
    names = [f"{m['from']} — {m['subject']}" for m in emails]
    assert len(set(names)) == len(names), names
    assert len({m["id"] for m in emails}) == len(emails)
    for mail, name in zip(emails, names):
        assert mail["type"] in TYPES
        assert name.count(" — ") == 1 and len(name) <= 80, name
        assert not re.search(r"mail|sheets|erp", name, re.IGNORECASE), name
        assert [other for other in names if name.lower() in other.lower()] == [name], name
        for sheet in mail["attachments"]:
            assert all(len(row) == len(sheet["columns"]) for row in sheet["rows"]), sheet["filename"]
            assert not re.search(r"mail|sheets|erp", sheet["filename"], re.IGNORECASE), sheet["filename"]
            assert all(isinstance(cell, str) for row in sheet["rows"] for cell in row)
    assert TYPES <= {m["type"] for m in emails}, sorted(TYPES - {m["type"] for m in emails})
    statements = [m for m in emails if m["type"] == "commission_statement"]
    assert len({m["from"] for m in statements}) >= 2
    assert len({tuple(m["attachments"][0]["columns"]) for m in statements}) == len(statements)
    assert 1 < sum(m["unread"] for m in emails) < len(emails)
    assert 8 <= len(case["carriers"]) <= 10 and all(re.fullmatch(r"[A-Z]{3}", c["code"]) for c in case["carriers"])
    assert 10 <= len(case["tracker_rows"]) <= 14, len(case["tracker_rows"])
    work = item["email"]
    expected = case["work_item"]["expected"]
    if not expected:
        return
    sheet = work["attachments"][0]
    assert S.month_of(sheet["title_lines"] + [sheet["filename"], work["subject"]]) == expected["month"]
    amount = next((f.id for f in reversed(sop.row_fields) if f.kind == "money"), None)
    total = S.total_in(sheet["total_line"])
    if total is not None:
        assert abs(sum(row[amount] for row in expected["rows"]) - total) < 0.005, (case["case_id"], total)
    seen = {f.id: {S.norm(k) for k in f.seen_as} for f in sop.row_fields}
    unseen = [f for f, header in expected["mapping"].items() if S.norm(header) not in seen[f]]
    assert bool(unseen) == item["unseen"], (case["case_id"], unseen)
    # Nothing of the work item is entered yet.
    rows = expected["rows"]
    assert not {(work["from"], row.get("policy_no")) for row in rows} & {(d["carrier"], d["policy_no"]) for d in case["disputes"]}
    assert not {(work["from"], row.get("invoice_no")) for row in rows} & {(p["carrier"], p["invoice_no"]) for p in case["scheduled_payments"]}
    if sop.id == "commission_reconciliation":
        assert not {(row["carrier"], row["month"], row["policy_no"]) for row in rows} & {(t["carrier"], t["month"], t["policy_no"]) for t in case["tracker_rows"]}
    if sop.id == "carrier_onboarding":
        assert all(row["name"] not in {c["name"] for c in case["carriers"]} and row["code"] not in {c["code"] for c in case["carriers"]} for row in rows)


def main():
    sops = {s.id: s for s in S.corpus()}
    summary = []
    for item in work_items():
        assert item["case_id"] not in EXISTING
        r = random.Random(item["case_id"])
        sop = sops.get(item["sop"])
        work = item["email"]
        # The ERP knows ten carriers: the nine everyone has, and one more (the sender when it is one of ours).
        own = next((c for c in EXTRA if c["name"] == work["from"]), None) or r.choice(EXTRA)
        carriers = BASE + [own]
        emails = stamp(other_emails(item, carriers, r) + [work], work, r)
        tracker, disputes, payables, scheduled = ledger(item, carriers, r)
        label = {"email_id": work["id"], "sop": item["sop"], "hard": item["hard"]}
        if item["unseen"]:
            label["unseen_header"] = True
        label["expected"] = expected_of(item, sop) if sop else {}
        case = {
            "case_id": item["case_id"], "company": "Harbour Insurance Brokers", "today": TODAY,
            "split": item["split"],
            "carriers": [{k: c[k] for k in ("name", "code", "email", "rate")} for c in carriers],
            "emails": emails, "tracker_rows": tracker, "disputes": disputes, "payables": payables,
            "scheduled_payments": scheduled, "work_item": label,
        }
        check(case, item, sop)
        (OUT / f"{item['case_id']}.json").write_text(json.dumps(case, indent=2, ensure_ascii=False) + "\n",
                                                     encoding="utf-8")
        kind = work["attachments"][0]["kind"] if work["attachments"] else "-"
        summary.append((item["case_id"], item["sop"], item["split"], item["hard"], item["unseen"], kind, len(emails)))
    for line in summary:
        print(" | ".join(str(x) for x in line))


main()
