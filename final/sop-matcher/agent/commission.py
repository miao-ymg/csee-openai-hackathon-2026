"""Extract and validate the statement rows used by the local ERP demo."""
import csv
from decimal import Decimal
from io import StringIO
import re

from offline import POLICY_ROW

COLUMNS = ("policy_id", "policyholder", "premium_usd", "rate_percent", "commission_usd")
POLICY_ID = r"[A-Z]{2,}-[A-Z0-9-]*\d[A-Z]*"
MONEY = r"\$?\d[\d,]*\.\d{2}"
PDF_ROW = re.compile(
    rf"(?:\d+\s+)?({POLICY_ID})\s+(.+?)\s+({MONEY})\s+(\d+(?:\.\d+)?)%\s+({MONEY})"
)
INLINE_ROW = re.compile(rf"({POLICY_ID})\s*\|\s*([^|]+?)\s*\|\s*({MONEY})")


def statement_csv(email: dict) -> str:
    """Parse policy-level figures from an attachment or the email's inline table."""
    rows = []
    for line in (email.get("attachment_summary") or email["body"]).splitlines():
        line = line.strip()
        if full_row := PDF_ROW.fullmatch(line):
            policy, holder, premium, rate, commission = full_row.groups()
        elif inline_row := INLINE_ROW.fullmatch(line):
            policy, holder, commission = inline_row.groups()
            premium, rate = "", ""
        elif POLICY_ROW.fullmatch(line):
            raise ValueError("A policy row needs manual review.")
        else:
            continue
        rows.append((policy, holder, premium.replace("$", "").replace(",", ""), rate,
                     commission.replace("$", "").replace(",", "")))

    statement = rows_csv(rows)
    statement_summary(statement)
    return statement


def rows_csv(rows: list) -> str:
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(rows)
    return output.getvalue().rstrip("\n")


def read_statement(statement: str) -> dict:
    reader = csv.reader(StringIO(statement, newline=""), strict=True)
    total = Decimal("0.00")
    policies = set()
    rows = []
    try:
        if tuple(next(reader, ())) != COLUMNS:
            raise ValueError("Keep the five CSV column headers in their original order.")
        for row in reader:
            if len(row) != len(COLUMNS):
                raise ValueError("Each policy row must have five columns.")
            policy, holder, premium, rate, commission = (value.strip() for value in row)
            if not re.fullmatch(POLICY_ID, policy) or not holder.strip() or policy in policies:
                raise ValueError("Each row needs a unique policy ID and a policyholder.")
            if not re.fullmatch(r"\d+\.\d{2}", commission):
                raise ValueError("Commission amounts require two decimal places.")
            if premium and not re.fullmatch(r"\d+\.\d{2}", premium):
                raise ValueError("Premium amounts require two decimal places.")
            if rate and (not re.fullmatch(r"\d+(?:\.\d+)?", rate) or Decimal(rate) > 100):
                raise ValueError("Commission rates must be between 0 and 100.")
            total += Decimal(commission)
            policies.add(policy)
            rows.append([policy, holder, premium, rate, commission])
    except csv.Error as error:
        raise ValueError("Check the CSV quoting and separators.") from error
    if not policies:
        raise ValueError("No complete policy rows were found.")
    return {
        "entries": rows, "rows": len(policies), "total": f"{total:,.2f}",
        "missing": sum(not row[2] or not row[3] for row in rows),
    }


def statement_summary(statement: str) -> dict:
    result = read_statement(statement)
    return {key: result[key] for key in ("rows", "total")}


def verify_pdf_statement(text: str) -> dict:
    if not re.search(r"^\s*policy(?:\s+(?:id|number|no\.?))?\b.*\bcommission\b", text, re.I | re.M):
        raise ValueError("The PDF needs a text-based policy table with a commission column.")
    sheet = read_statement(statement_csv({"attachment_summary": text, "body": ""}))
    total = re.search(
        rf"^(?:(?:grand\s+)?total(?:\s+commissions?)?|commission\s+total)"
        rf"\s*:?\s+({MONEY})\s*(?:USD)?$", text, re.I | re.M,
    )
    if not total or Decimal(total[1].replace("$", "").replace(",", "")) != Decimal(sheet["total"].replace(",", "")):
        raise ValueError("Extracted policy commissions must match the PDF's stated total.")
    return sheet
