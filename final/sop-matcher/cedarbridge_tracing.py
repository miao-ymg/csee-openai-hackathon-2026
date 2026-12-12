"""Record the Cedarbridge PDF-to-workbook SOP and deterministic Langfuse scores."""
from decimal import Decimal
import os
from time import monotonic
from uuid import uuid4

from dotenv import dotenv_values
from langfuse import Langfuse, propagate_attributes


TRACE_NAME = "fast-forward-cedarbridge-workbook"


class CedarbridgeTracing:
    def __init__(self, client, statement):
        self.client = client
        self.statement = statement

    @classmethod
    def configure(cls, statement, env_file):
        env = dotenv_values(env_file) if env_file else os.environ
        public_key, secret_key = env.get("LANGFUSE_PUBLIC_KEY"), env.get("LANGFUSE_SECRET_KEY")
        if not public_key or not secret_key:
            return None
        client = Langfuse(public_key=public_key, secret_key=secret_key, base_url=env.get("LANGFUSE_BASE_URL"),
                          environment="development", timeout=10)
        return cls(client, statement)

    def offer(self):
        return WorkbookTrace(self.client, self.statement)


class WorkbookTrace:
    def __init__(self, client, statement):
        self.client = client
        self.id = uuid4().hex
        self.started = monotonic()
        sheet = statement.sheet
        self.source = {
            "workspace": "cedarbridge", "source_kind": "pdf",
            "evidence_pages": statement.evidence_pages, "proposed_rows": sheet["rows"],
            "source_total_cents": int(Decimal(sheet["total"].replace(",", "")) * 100),
            "destination": "xlsx",
        }
        self.steps = {}
        self.mark("extract_pdf_rows", evidence_pages=statement.evidence_pages,
                  rows=sheet["rows"], totals_reconciled=True)
        self.mark("offer_preview", branch="pdf_table_matches_total")

    def mark(self, name, **details):
        self.steps[name] = (round((monotonic() - self.started) * 1000), details)

    def publish(self, outcome):
        verification = self.steps.get("verify_erp_and_workbook")
        verified = bool(verification and verification[1]["exact_cells_match"])
        approved = self.steps.get("operator_approval")
        save = self.steps.get("save_statement_workbook")
        output = {
            "outcome": outcome, "branch": "pdf_table_matches_total",
            "verified_after_reopen": verified, "workbook_write_acknowledged": bool(save and save[1]["acknowledged"]),
        }
        if approved:
            output["workbook_range"] = f"A2:E{approved[1]['rows'] + 1}"
        types = {
            "extract_pdf_rows": "retriever", "offer_preview": "guardrail",
            "operator_approval": "span", "check_workbook_revision": "guardrail",
            "apply_csv_to_policy_lines": "tool", "save_statement_workbook": "tool",
            "verify_erp_and_workbook": "evaluator",
        }
        with self.client.start_as_current_observation(
            name=TRACE_NAME, as_type="agent", trace_context={"trace_id": self.id},
            input=self.source, output=output, metadata={"browser_driver": "playwright",
                                                       "elapsed_after_offer_ms": round((monotonic() - self.started) * 1000)},
            level="DEFAULT" if verified else "WARNING",
        ):
            with propagate_attributes(trace_name=TRACE_NAME, tags=["fast-forward", "cedarbridge", "xlsx"]):
                for name, (elapsed, details) in self.steps.items():
                    with self.client.start_as_current_observation(
                        name=name, as_type=types[name], output=details,
                        metadata={"elapsed_after_offer_ms": elapsed},
                    ):
                        pass
        scores = {"source_total_matches": True, "approval_guard": bool(approved) or not save}
        if save:
            scores["saved_workbook_matches"] = verified
        for name, value in scores.items():
            self.client.create_score(trace_id=self.id, name=name, value=float(value), data_type="BOOLEAN",
                                     score_id=f"{self.id}-{name}")
        self.client.flush()
        return self.client.get_trace_url(trace_id=self.id)
