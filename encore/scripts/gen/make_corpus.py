"""Writes the five look-alike process files into corpus/. Run from the project folder."""
import json
import sys
from pathlib import Path

CORPUS = Path(sys.argv[1])
SIGN = "Kind regards, Harbour Insurance Brokers, finance desk"


def open_email():
    return {"id": "open_email", "say": "Open the email from {carrier}", "at": ["Mail"], "seen": "mail.email",
            "do": [["click", "button", "{email_name}"]]}


def open_attachment(what):
    return {"id": "open_attachment", "say": "Open the " + what + " {attachment}", "at": ["Mail"],
            "seen": "mail.attachment", "do": [["click", "button", "Open {attachment}"]]}


def reply(say):
    return {"id": "reply", "say": say, "at": ["Mail"], "outward": True, "expect_status": "Reply sent to {carrier}",
            "do": [["click", "button", "Reply"], ["fill", "Reply", "{reply_text}"], ["click", "button", "Send"]]}


def archive():
    return {"id": "archive", "say": "Archive the email", "at": ["Mail"], "expect_status": "Archived",
            "do": [["click", "button", "Archive"]]}


def field(id, label, kind, seen_as):
    return {"id": id, "label": label, "kind": kind, "seen_as": seen_as}


def log_step(id, say, issue):
    return {
        "id": id, "say": say, "at": ["Sheets", "Disputes log"], "each": True,
        "skip_if_listed": ["Disputes log", "{carrier}", "{month}", "{policy_no}", issue],
        "expect_status": "Dispute logged",
        "do": [["fill", "Dispute carrier", "{carrier}"], ["fill", "Dispute month", "{month}"],
               ["fill", "Dispute policy no.", "{policy_no}"], ["fill", "Issue", issue],
               ["fill", "Disputed amount", "{amount}"], ["click", "button", "Log dispute"]],
    }


SOPS = [
    {
        "id": "premium_invoice",
        "title": "Schedule payment of a carrier's premium invoices",
        "when": "A carrier bills us for premiums we collected from clients on its behalf: the attachment is a list of invoices, each with an invoice number, the amount we owe the carrier and a due date. The money goes from us to the carrier. It is not a statement of commission we earned, and no policy was cancelled or questioned. Each invoice is scheduled for payment in the ERP under Payables and the carrier gets a confirmation.",
        "cues": ["invoice", "invoices", "premium due", "amount due", "due date", "payable", "pay by", "remit", "bill to"],
        "desk": "finance",
        "runs": 21,
        "row_fields": [
            field("invoice_no", "invoice number", "text",
                  {"Invoice no.": 12, "Invoice #": 9, "Invoice number": 6, "Inv. no.": 5, "Reference": 3}),
            field("amount", "amount due", "money",
                  {"Amount due": 13, "Premium due": 8, "Amount": 6, "Balance due": 4, "Net payable": 3}),
            field("due_date", "due date", "date",
                  {"Due date": 14, "Due": 7, "Payment due": 5, "Pay by": 4}),
        ],
        "reply": "Hello, thank you for your premium invoices. We have scheduled {n} invoices for payment on their due dates, {total} in total. " + SIGN,
        "steps": [
            open_email(),
            open_attachment("invoice list"),
            {
                "id": "schedule_payments", "say": "ERP payables: schedule {left} of {n} invoices",
                "at": ["ERP", "Payables"], "each": True, "outward": True,
                "skip_if_listed": ["Scheduled payments", "{carrier}", "{invoice_no}"],
                "expect_status": "Payment scheduled",
                "do": [["fill", "Payable carrier", "{carrier}"], ["fill", "Invoice no.", "{invoice_no}"],
                       ["fill", "Amount", "{amount}"], ["fill", "Due date", "{due_date}"],
                       ["click", "button", "Schedule payment"]],
            },
            reply("Reply to {carrier} with the scheduled total"),
            archive(),
        ],
    },
    {
        "id": "commission_clawback",
        "title": "Log commission to return on cancelled policies",
        "when": "A carrier sends a cancellation notice: policies we sold were cancelled or ended early, so commission the carrier already paid us has to go back. The attachment lists the cancelled policies, usually with a cancellation date or reason, and one amount per policy to return. The carrier does not question what we booked and gives no second figure to compare: the policy simply ended. Each policy is logged in the Disputes log as 'Cancelled policy, commission to return' and the carrier gets a confirmation.",
        "cues": ["cancellation", "cancelled", "canceled", "clawback", "clawed back", "lapsed", "commission to return",
                 "return of commission", "ended before term"],
        "desk": "finance",
        "runs": 9,
        "row_fields": [
            field("policy_no", "policy number", "text",
                  {"Policy No": 8, "Policy #": 6, "Policy no.": 5, "Policy number": 4, "Pol. ref": 3}),
            field("amount", "commission to return", "money",
                  {"Commission to return": 7, "Commission clawback": 6, "Clawback": 5, "Clawback amount": 4,
                   "Return due": 3}),
        ],
        "reply": "Hello, we have received your cancellation notice for {month_name}. We have logged {n} cancelled policies and will return commission of {total} with the next settlement. " + SIGN,
        "steps": [
            open_email(),
            open_attachment("cancellation notice"),
            log_step("log_clawbacks", "Disputes log: log {left} of {n} cancelled policies",
                     "Cancelled policy, commission to return"),
            reply("Reply to {carrier} with the commission to return"),
            archive(),
        ],
    },
    {
        "id": "commission_dispute",
        "title": "Log a carrier's dispute of booked commission",
        "when": "A carrier disagrees with commission figures we booked for policies that are still in force. The attachment puts two figures side by side for each policy, the commission we booked and the carrier's own figure, and gives the difference. Nothing was cancelled and nothing has to be paid yet: the two sides hold different numbers for the same policy. Each policy is logged in the Disputes log as 'Carrier disputes booked commission' with the difference as the amount, and the carrier is told the items are under review.",
        "cues": ["dispute", "query", "discrepancy", "difference", "variance", "differs", "your figure", "our figure",
                 "booked", "our ledger"],
        "desk": "finance",
        "runs": 7,
        "row_fields": [
            field("policy_no", "policy number", "text",
                  {"Policy No": 6, "Policy #": 5, "Policy no.": 4, "PolicyID": 3}),
            field("amount", "difference", "money",
                  {"Difference": 7, "Variance": 5, "Diff.": 4, "Amount in dispute": 3, "Disputed amount": 3}),
        ],
        "reply": "Hello, we have received your query on the {month_name} commission figures. We have logged {n} policies with a total difference of {total} for review and will come back to you with our findings. " + SIGN,
        "steps": [
            open_email(),
            open_attachment("list of disputed policies"),
            log_step("log_disputes", "Disputes log: log {left} of {n} disputed policies",
                     "Carrier disputes booked commission"),
            reply("Reply to {carrier} that the items are under review"),
            archive(),
        ],
    },
    {
        "id": "carrier_onboarding",
        "title": "Set up a new carrier",
        "when": "A carrier we have not worked with before sends its details sheet so that we can set it up: a single row with its registered name, its short carrier code and the contact email for statements, often with extras such as a licence number or the agreed commission rate. There are no policies, invoices or amounts to book. The carrier is added in the ERP under Carriers and gets a welcome reply.",
        "cues": ["new carrier", "appointment", "onboarding", "set up", "set-up", "details sheet", "carrier code",
                 "legal name", "welcome"],
        "desk": "finance",
        "runs": 4,
        "row_fields": [
            field("name", "carrier name", "text",
                  {"Carrier name": 4, "Legal name": 3, "Company name": 3, "Registered name": 3}),
            field("code", "carrier code", "text",
                  {"Carrier code": 4, "Code": 3, "Short code": 3, "Carrier ID": 3}),
            field("contact_email", "contact email", "text",
                  {"Contact email": 4, "Statements email": 3, "Accounts email": 3, "Email": 3}),
        ],
        "reply": "Hello, welcome to Harbour Insurance Brokers. {carrier} is now set up in our system, and statements and invoices can be sent to this address. " + SIGN,
        "steps": [
            open_email(),
            open_attachment("details sheet"),
            {
                "id": "add_carrier", "say": "ERP carriers: add the new carrier",
                "at": ["ERP", "Carriers"], "each": True, "outward": True,
                "skip_if_listed": ["Carriers", "{name}"],
                "expect_status": "Carrier added",
                "do": [["fill", "Carrier name", "{name}"], ["fill", "Carrier code", "{code}"],
                       ["fill", "Contact email", "{contact_email}"], ["click", "button", "Add carrier"]],
            },
            reply("Reply to {carrier} that the set-up is done"),
            archive(),
        ],
    },
    {
        "id": "information_request",
        "title": "Answer a carrier's question",
        "when": "A carrier asks a short question that only needs a written answer, for example whether our bank details, remittance address or contact person are unchanged. The email has no attachment and nothing is entered in Sheets or the ERP: the clerk replies with the answer and archives the email.",
        "cues": ["could you confirm", "can you confirm", "please confirm", "question", "unchanged", "still valid",
                 "bank details", "a reply is enough"],
        "desk": "finance",
        "runs": 12,
        "needs_attachment": False,
        "row_fields": [],
        "reply": "Hello, thank you for your message. We confirm that the details you hold for Harbour Insurance Brokers are unchanged and still valid. " + SIGN,
        "steps": [
            open_email(),
            reply("Reply to {carrier} with the answer"),
            archive(),
        ],
    },
]

# Keys in the same order as the reference file.
ORDER = ["id", "title", "when", "cues", "desk", "runs", "needs_attachment", "row_fields", "reply", "steps"]
STEP_ORDER = ["id", "say", "at", "each", "seen", "outward", "skip_if_listed", "learn", "expect_status", "do"]
for sop in SOPS:
    sop["steps"] = [{k: s[k] for k in STEP_ORDER if k in s} for s in sop["steps"]]
    out = {k: sop[k] for k in ORDER if k in sop}
    (CORPUS / (sop["id"] + ".json")).write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print("wrote", sop["id"])
