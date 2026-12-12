"""A deterministic matcher for the local demo and regression replay."""
import re

COMMISSION = "insurance_commission_reconciliation"
INVOICE = "vendor_invoice_processing"
REFUND = "customer_refund_request"

POLICY_ROW = re.compile(
    r"^\s*(?:\d+\s+)?([A-Z]{2,}-[A-Z0-9-]*\d)\s+(?:\|\s*)?[^\n]+?\d[\d,]*\.\d{2}\s*$",
    re.MULTILINE,
)
PURCHASE_ORDER = re.compile(r"\bPO[-\s]\d+\b", re.IGNORECASE)
ORDER = re.compile(r"\border(?:\s+(?:number|no\.?))?[\s#-]+(\d+)\b", re.IGNORECASE)


def assess(email: dict, corpus: list[dict]) -> dict:
    """Return candidate evidence using only the visible email and attachment."""
    subject = email["subject"]
    text = "\n".join((subject, email["body"], email.get("attachment_summary") or ""))
    signals = {}

    policy_rows = list(dict.fromkeys(POLICY_ROW.findall(text)))
    if policy_rows and re.search(r"\bcom+issions?\b", text, re.IGNORECASE):
        signals[COMMISSION] = f"Commission figures include {len(policy_rows)} policy rows, starting with {policy_rows[0]}."
    po = PURCHASE_ORDER.search(text)
    if po and re.search(r"\binvoice\b", text, re.IGNORECASE):
        signals[INVOICE] = f"Invoice refers to purchase order {po.group(0)}."
    order = ORDER.search(text)
    if order and re.search(r"\brefund\b", "\n".join((subject, email["body"])), re.IGNORECASE):
        signals[REFUND] = f"The email requests a refund for order #{order.group(1)}."

    candidates = [sop for sop in corpus if sop["id"] in signals]
    if candidates:
        top = candidates[0]
        alternative = {"sop_id": candidates[1]["id"], "confidence": 85} if len(candidates) > 1 else None
        return {
            "matched_sop": top["id"],
            "confidence": 85,
            "alternative": alternative,
            "reasoning": " ".join(signals[sop["id"]] for sop in candidates),
            "plan": [f"Review “{subject}” from {email['from']}.", *top["steps"][1:]],
        }

    if re.search(r"\bpolicy renewal\b", text, re.IGNORECASE) and re.search(
        r"\bpremium\b", text, re.IGNORECASE
    ):
        return {
            "matched_sop": None,
            "reasoning": "The notice lists a renewal premium without commission figures.",
            "clarification_question": "This looks like a policy renewal. Did you intend to reconcile a separate commission statement?",
        }
    return {"matched_sop": None, "reasoning": "The email lacks the business evidence required by the known SOPs."}
