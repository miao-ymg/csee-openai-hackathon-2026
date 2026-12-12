"""Load a commission PDF into the Cedarbridge workflow and reconcile it to Excel."""
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re

from pypdf import PdfReader

from commission import MONEY, read_statement, rows_csv, statement_csv
from commission_workbook import CommissionWorkbook, ROW_LIMIT


LIVE_CASE = "live_statement"
EMPTY_SHEET = {"entries": [], "rows": 0, "total": "0.00", "missing": 0}
TOTAL_LINE = re.compile(rf"^(?:grand\s+)?total(?:\s+commissions?)?\s*:?\s+({MONEY})\s*(?:USD)?$", re.I | re.M)
PERIOD = re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December) +\d{4}\b", re.I)


def canonical_rows(rows):
    return [
        [policy, holder, premium.replace("$", "").replace(",", ""),
         f"{Decimal(rate.removesuffix('%')).normalize():f}" if rate else "",
         commission.replace("$", "").replace(",", "")]
        for policy, holder, premium, rate, commission in rows if any((policy, holder, premium, rate, commission))
    ]


def verified_pdf_rows(text):
    if not re.search(r"^\s*policy(?:\s+(?:id|number|no\.?))?\b.*\bcommission\b", text, re.I | re.M):
        raise ValueError("The PDF needs a text-based policy table with a commission column.")
    sheet = read_statement(statement_csv({"attachment_summary": text, "body": ""}))
    total = TOTAL_LINE.search(text)
    if not total or Decimal(total[1].replace("$", "").replace(",", "")) != Decimal(sheet["total"].replace(",", "")):
        raise ValueError("Extracted policy commissions must match the PDF's stated total.")
    if sheet["rows"] > ROW_LIMIT:
        raise ValueError(f"The sandbox workbook supports up to {ROW_LIMIT} policy rows.")
    sheet["entries"] = canonical_rows(sheet["entries"])
    return sheet


class LiveStatement:
    def __init__(self, pdf, workbook):
        self.pdf = Path(pdf).read_bytes()
        reader = PdfReader(BytesIO(self.pdf))
        pages = [page.extract_text(extraction_mode="layout") for page in reader.pages]
        source_text = "\n".join(pages)
        self.sheet = verified_pdf_rows(source_text)
        self.evidence_pages = [index for index, page in enumerate(pages, 1)
                               if any(row[0] in page for row in self.sheet["entries"])]
        self.record_id = "CB-" + sha256(self.pdf).hexdigest()[:10].upper()
        period = PERIOD.search(source_text)
        self.period = datetime.strptime(period[0], "%B %Y").strftime("%Y-%m") if period else ""
        self.party = next(line.strip() for line in source_text.splitlines() if line.strip())
        self.workbook = CommissionWorkbook(workbook)
        self.email = {
            "id": LIVE_CASE, "subject": f"Commission statement from {self.party}",
            "from": "Local commission PDF", "to": "commissions@cedarbridge-services.com",
            "date": datetime.now(timezone.utc).isoformat(),
            "body": "Commission statement supplied for reconciliation.",
            "attachment_summary": source_text, "attachment_filename": Path(pdf).name,
            "record": self.record_id, "decision": "offer",
            "reasoning": "Policy-level commission rows reconcile to the PDF total.",
            "clarification_question": None,
        }

    def snapshot(self):
        saved = self.workbook.snapshot()
        rows = canonical_rows(saved["rows"])
        return saved["revision"], read_statement(rows_csv(rows)) if rows else EMPTY_SHEET.copy()

    def save(self, revision, rows):
        def money(value):
            return f"${Decimal(value):,.2f}" if value else ""

        formatted = [[policy, holder, money(premium), f"{rate}%" if rate else "", money(commission)]
                     for policy, holder, premium, rate, commission in rows]
        formatted.extend([[""] * 5 for _ in range(ROW_LIMIT - len(formatted))])
        return self.workbook.save(revision, formatted)["revision"]
