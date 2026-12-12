"""Seed the local ERP from the synthetic inbox and keep shared record revisions."""
from copy import deepcopy
from datetime import datetime, timezone
from threading import Lock

from commission import read_statement, rows_csv, statement_csv
from matcher import decide
from offline import assess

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
}


class StaleRecord(ValueError):
    """The revision changed before the save was committed."""


class Workspace:
    def __init__(self, cases: dict, corpus: list[dict]):
        self.emails = {}
        self.records = {}
        self.lock = Lock()
        for case, email in cases.items():
            decision = decide(assess(email, corpus), corpus)
            record = self.seed_record(case, email)
            if record:
                self.records[record["id"]] = record
            self.emails[case] = {
                **email, "id": case, "record": record["id"] if record else None,
                "decision": decision["decision"], "reasoning": decision["reasoning"],
                "clarification_question": decision["clarification_question"],
                "confidence": decision["confidence"],
            }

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
            return deepcopy({"emails": list(self.emails.values()), "records": list(self.records.values())})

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
            if record["revision"] != revision:
                raise StaleRecord("This statement changed. Reload before saving.")
            record.update(
                sheet=sheet, issue=None, revision=revision + 1,
                status="Needs review" if sheet["missing"] else "Saved",
            )
            record["activity"].append({
                "actor": actor, "at": datetime.now(timezone.utc).isoformat(),
                "rows": sheet["rows"], "total": sheet["total"], "revision": record["revision"],
            })
            return deepcopy(record)
