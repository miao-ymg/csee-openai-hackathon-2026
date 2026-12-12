"""Seed the local ERP from the synthetic inbox and keep shared record revisions."""
from copy import deepcopy
from datetime import datetime, timezone
from threading import Lock

from commission import read_statement, rows_csv, statement_csv
from matcher import decide
from offline import COMMISSION, INVOICE, REFUND, assess

MODULES = {
    "reconciliation": "/finance/reconciliation",
    "payables": "/finance/payables",
    "refunds": "/service/refunds",
}
STATEMENTS = {
    "scenario_01": ("LM-2026-11-184", "Liberty Mutual Partners", "2026-11"),
    "scenario_04": ("PP-113026-CB", "Progressive Partners", "2026-11"),
    "scenario_05": ("STM-2026-11", "Smalltown Mutual", "2026-11"),
    "scenario_06": ("HI-2026-10", "Heritage Insurance", "2026-10"),
    "scenario_07": ("NG-2026-11", "NovaGuard Insurance", "2026-11"),
    "scenario_11": ("HI-2026-11", "Heritage Insurance", "2026-11"),
}
SOP_MODULES = {COMMISSION: "reconciliation", INVOICE: "payables", REFUND: "refunds"}


class StaleRecord(ValueError):
    """The revision changed before the save was committed."""


class Workspace:
    def __init__(self, cases: dict, corpus: list[dict], live=None):
        self.emails = {}
        self.records = {}
        self.lock = Lock()
        self.live = live
        self.document_files = {}
        self.refund_handoff = None
        for case, email in cases.items():
            decision = decide(assess(email, corpus), corpus)
            record = self.seed_record(case, email)
            if record:
                self.records[record["id"]] = record
            self.emails[case] = {
                **email, "id": case, "record": record["id"] if record else None,
                "decision": decision["decision"], "reasoning": decision["reasoning"],
                "confidence": decision["confidence"],
                "clarification_question": decision["clarification_question"],
                "candidate_modules": [SOP_MODULES[candidate["sop_id"]] for candidate in decision["candidates"]],
            }
        for email in self.emails.values():
            if email["decision"] == "ask":
                email["related_records"] = self.related_records(email)

        if live:
            revision, sheet = live.snapshot()
            self.emails[live.email["id"]] = live.email
            self.records[live.record_id] = {
                "source": live.email["id"], "id": live.record_id, "module": "reconciliation",
                "party": live.party, "period": live.period, "sheet": sheet,
                "issue": None, "revision": int(bool(sheet["rows"])), "workbook_revision": revision,
                "status": "Saved" if sheet["rows"] else "Draft", "activity": [],
            }

    def related_records(self, email):
        text = email["body"] + "\n" + (email["attachment_summary"] or "")
        return [
            record["id"] for record in self.records.values()
            if record["id"] != email["record"] and record["module"] in email["candidate_modules"]
            and record["id"] in text and record.get("reference") and record["reference"] in text
        ]

    def refresh_workbook(self):
        if self.live is None:
            return
        record = self.records[self.live.record_id]
        revision, sheet = self.live.snapshot()
        if revision != record["workbook_revision"]:
            record.update(
                sheet=sheet, revision=record["revision"] + 1, workbook_revision=revision,
                status="Saved" if sheet["rows"] else "Draft",
            )

    def seed_record(self, case, email):
        shared = {"source": case}
        if case in STATEMENTS:
            record_id, party, period = STATEMENTS[case]
            try:
                sheet = read_statement(statement_csv(email))
                issue = None
            except ValueError as error:
                sheet = {"entries": [], "rows": 0, "total": "0.00", "missing": 0}
                issue = str(error)
            return {
                **shared, "id": record_id, "module": "reconciliation", "party": party, "period": period,
                "sheet": sheet, "issue": issue, "revision": 0,
                "status": "Needs review" if sheet["missing"] or issue else "Draft",
                "activity": [],
            }
        if case == "scenario_02":
            return {
                **shared, "id": "INV-88213", "module": "payables", "party": "Northstar Supplies",
                "reference": "PO-55210", "amount": "2,495.36", "status": "Pending review",
                "description": "Office and facilities supplies", "due": "January 3, 2027",
            }
        if case == "scenario_03":
            return {
                **shared, "id": "RF-58291", "module": "refunds", "party": "Melissa Hart",
                "reference": "58291", "amount": "86.39", "status": "New",
                "description": "Blender arrived with a cracked pitcher and the base will not start.",
            }
        return None

    def snapshot(self):
        with self.lock:
            self.refresh_workbook()
            return deepcopy({"emails": list(self.emails.values()), "records": list(self.records.values())})

    def message(self, case):
        with self.lock:
            email = self.emails.get(case)
            if email is None:
                return None, []
            ids = [email["record"], *email.get("related_records", []),
                   *(document["record"] for document in email.get("documents", []))]
            records = [self.records[record_id] for record_id in ids if record_id in self.records]
            if self.live and self.live.record_id in ids:
                self.refresh_workbook()
                records = [{**records[0], "proposed_sheet": self.live.sheet}]
            return deepcopy((email, records))

    def save_statement(self, record_id, payload):
        revision = payload.get("revision")
        rows = payload.get("rows")
        actor = payload.get("actor")
        if type(revision) is not int or actor not in ("Assistant", "Operator") or not isinstance(rows, list) or not all(
            isinstance(row, list) and all(isinstance(value, str) for value in row) for row in rows
        ):
            raise ValueError("The submitted statement is invalid.")
        sheet = read_statement(rows_csv(rows))
        with self.lock:
            record = self.records.get(record_id)
            if not record or record["module"] != "reconciliation":
                raise ValueError("Commission statement not found.")
            if "workbook_revision" in record:
                self.refresh_workbook()
            if record["revision"] != revision:
                raise StaleRecord("This statement changed. Reload before saving.")
            if "workbook_revision" in record:
                from commission_workbook import WorkbookConflict
                from live_statement import canonical_rows

                sheet["entries"] = canonical_rows(sheet["entries"])
                try:
                    record["workbook_revision"] = self.live.save(record["workbook_revision"], sheet["entries"])
                except WorkbookConflict as error:
                    raise StaleRecord(str(error)) from error
            record.update(
                sheet=sheet, issue=None, revision=revision + 1,
                status="Needs review" if sheet["missing"] else "Saved",
            )
            record["activity"].append({
                "actor": actor, "at": datetime.now(timezone.utc).isoformat(),
                "rows": sheet["rows"], "total": sheet["total"], "revision": record["revision"],
            })
            return deepcopy(record)
