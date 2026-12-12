"""Persist approved commission rows in an independently readable Excel workbook."""
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import Lock

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill


SHEET = "Commission ledger"
HEADERS = ("Policy number", "Policyholder", "Premium", "Rate", "Commission")
ROW_LIMIT = 8
MONEY_PATTERN = re.compile(r"\$(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}")
RATE_PATTERN = re.compile(r"\d+(?:\.\d+)?%")
MONEY_FORMAT = '$#,##0.00'


class WorkbookConflict(ValueError):
    """The sandbox workbook changed after the proposal was prepared."""


def parse_row(row):
    if not any(row):
        return [None] * 5
    policy, holder, premium, rate, commission = row
    if not policy.strip() or not holder.strip() or not MONEY_PATTERN.fullmatch(commission):
        raise ValueError("A policy, policyholder, and commission are required for every row.")
    if premium and not MONEY_PATTERN.fullmatch(premium):
        raise ValueError("Premium must be a USD amount.")
    if rate and not RATE_PATTERN.fullmatch(rate):
        raise ValueError("Rate must be a percentage.")
    percent = Decimal(rate[:-1]) if rate else None
    if percent is not None and percent > 100:
        raise ValueError("Rate must be at most 100 percent.")

    def money(value):
        if not value:
            return None
        amount = Decimal(value[1:].replace(",", ""))
        if len(amount.as_tuple().digits) > 15:
            raise ValueError("The amount exceeds Excel's numeric precision.")
        return amount

    return [policy, holder, money(premium), percent / 100 if percent is not None else None, money(commission)]


def display_row(row):
    policy, holder, premium, rate, commission = row

    def money(value):
        return f"${Decimal(str(value)):,.2f}" if value is not None else ""

    percent = f"{(Decimal(str(rate)) * 100).normalize():f}%" if rate is not None else ""
    return [str(policy) if policy is not None else "", str(holder) if holder is not None else "",
            money(premium), percent, money(commission)]


def ledger(book):
    sheet = book[SHEET] if SHEET in book.sheetnames else book.active
    if tuple(cell.value for cell in sheet[1][:5]) != HEADERS:
        raise ValueError("The sandbox workbook must have the five commission headers in row 1.")
    return sheet


class CommissionWorkbook:
    def __init__(self, path):
        self.path = Path(path)
        self.lock = Lock()
        if self.path.suffix.lower() != ".xlsx":
            raise ValueError("The sandbox workbook must be an .xlsx file.")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            book = Workbook()
            sheet = book.active
            sheet.title = SHEET
            sheet.append(HEADERS)
            sheet.freeze_panes = "C2"
            for cell in sheet[1]:
                cell.font = Font(name="Arial", bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="333653")
                cell.alignment = Alignment(vertical="center")
            sheet.row_dimensions[1].height = 23
            for column, width in zip("ABCDE", (20, 26, 17, 12, 17)):
                sheet.column_dimensions[column].width = width
            self.replace(book)
            book.close()
        self.snapshot()

    def replace(self, book, revision=None):
        with NamedTemporaryFile(prefix=".commission-", suffix=".xlsx", dir=self.path.parent, delete=False) as file:
            temp = Path(file.name)
        try:
            book.save(temp)
            if revision is not None and sha256(self.path.read_bytes()).hexdigest() != revision:
                raise WorkbookConflict("The workbook changed while the rows were being saved.")
            os.replace(temp, self.path)
        finally:
            temp.unlink(missing_ok=True)

    def snapshot(self):
        with self.lock:
            return self.read_snapshot()

    def read_snapshot(self):
        data = self.path.read_bytes()
        book = load_workbook(BytesIO(data), read_only=True)
        try:
            rows = ledger(book).iter_rows(min_row=2, max_row=ROW_LIMIT + 1, max_col=5, values_only=True)
            result = [display_row(row) for row in rows]
            result.extend([[""] * 5 for _ in range(ROW_LIMIT - len(result))])
            return {"revision": sha256(data).hexdigest(), "rows": result}
        finally:
            book.close()

    def save(self, revision, rows):
        if not isinstance(revision, str) or not re.fullmatch(r"[a-f0-9]{64}", revision):
            raise ValueError("A workbook revision is required.")
        if not isinstance(rows, list) or len(rows) != ROW_LIMIT or any(
            not isinstance(row, list) or len(row) != 5
            or any(not isinstance(value, str) or len(value) > 256 for value in row) for row in rows
        ):
            raise ValueError("The approved rows do not match the workbook's layout.")
        typed_rows = [parse_row(row) for row in rows]
        policies = [row[0] for row in typed_rows if row[0] is not None]
        if not policies or len(set(policies)) != len(policies):
            raise ValueError("The workbook needs at least one row and unique policy numbers.")
        with self.lock:
            data = self.path.read_bytes()
            if sha256(data).hexdigest() != revision:
                raise WorkbookConflict("The workbook changed after the proposal was prepared.")
            book = load_workbook(BytesIO(data))
            try:
                sheet = ledger(book)
                if any(value is not None for row in sheet.iter_rows(
                    min_row=2, max_row=ROW_LIMIT + 1, max_col=5, values_only=True
                ) for value in row):
                    raise WorkbookConflict("The proposed range already contains values.")
                for index, values in enumerate(typed_rows, start=2):
                    for column, value in enumerate(values, start=1):
                        cell = sheet.cell(index, column)
                        cell.value = value
                        if column <= 2 and value is not None:
                            cell.data_type = "s"
                        if column >= 3:
                            cell.number_format = "0.00%" if column == 4 else MONEY_FORMAT
                self.replace(book, revision)
            finally:
                book.close()
            return self.read_snapshot()
