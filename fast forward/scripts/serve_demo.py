#!/usr/bin/env python3
"""Serve Fast Forward and send WB:544 observations from the browser to Langfuse."""

import argparse
from functools import lru_cache, partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
from pathlib import Path
import re
import select
import subprocess
from threading import Lock


ROOT = Path(__file__).resolve().parents[1]
SAM_SITE = ROOT.parent / "webapp-mockup"
COMMISSION_DATA = ROOT.parent / "data/synthetic_data"
RESEARCH = ROOT / "dataset_research/fast_forward_wonderbread"
GRAPH = json.loads((RESEARCH / "sop_tree.json").read_text())
REPLAY = json.loads((RESEARCH / "replay_cases.json").read_text())
NODES = {node["id"]: node for node in GRAPH["nodes"]}
FIXTURE_QUOTES = {review["review_id"]: review["excerpt"] for review in REPLAY["fixture"]["review_excerpts"]}
CASE_IDS = {case["id"] for case in REPLAY["cases"]}
TRACE_NAME = "wb544-fast-forward"
TRACE_PATH = "/api/wb544/traces"
COMPANION_PATH = "/api/wb544/companion"
SAM_COMPANION_PATH = COMPANION_PATH + "/sam"
COMMISSION_COMPANION_PATH = "/api/commission/companion"
COMMISSION_SOURCE_PATH = re.compile(r"/api/commission/source/(05|06|08)/(email|document|pdf)")
COMPANION_SURFACES = {
    COMPANION_PATH: "catalog",
    SAM_COMPANION_PATH: "sam",
    COMMISSION_COMPANION_PATH: "commission",
}
OUTPUT = ROOT / ".langfuse/wb544-traces.jsonl"
HEX_ID = re.compile(r"[0-9a-f]{32}")
SHA256 = re.compile(r"[0-9a-f]{64}")
OBSERVATION_TYPES = {
    "resolve_target": "guardrail",
    "load_reviews": "retriever",
    "prepare_preview": "guardrail",
    "revalidate": "guardrail",
    "apply_ui": "tool",
    "verify_saved": "evaluator",
}


def build_trace(body):
    """Keep only the SOP data and public source excerpts needed for evaluation."""
    trace_id = body["id"]
    if not HEX_ID.fullmatch(trace_id) or body["workflow"] != GRAPH["workflow_id"] or body["sop_version"] != GRAPH["version"]:
        raise ValueError("Invalid trace ID or workflow")
    current = GRAPH["entry"]
    transitions = []
    elapsed = 0
    for step in body["transitions"]:
        edge = next((edge for edge in NODES[current].get("edges", ()) if edge["when"] == step["decision"]), None)
        if not edge or step["node"] != current or step["next"] != edge["to"]:
            raise ValueError("Invalid SOP transition")
        if type(step["elapsed_ms"]) is not int or step["elapsed_ms"] < elapsed:
            raise ValueError("Invalid SOP timestamp")
        elapsed = step["elapsed_ms"]
        transitions.append({key: step[key] for key in ("node", "decision", "next", "elapsed_ms")})
        current = edge["to"]
    if current != body["terminal"] or NODES[current].get("edges"):
        raise ValueError("Trace must end at a terminal SOP node")

    product = {key: body["listing"][key] for key in ("product_id", "sku", "scope")}
    if any(not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,60}", value) for value in product.values()):
        raise ValueError("Invalid listing identifiers")
    sources = []
    for quote in body["quotes"]:
        reference = FIXTURE_QUOTES.get(quote["id"])
        matched = reference == quote["text"] and reference is not None
        sources.append({
            "review_id": quote["id"] if reference else "unknown",
            "sku": GRAPH["target"]["sku"],
            "scope": GRAPH["target"]["store_scope"],
            "excerpt": reference if matched else None,
            "matches_source": matched and quote["sku"] == GRAPH["target"]["sku"] and quote["scope"] == GRAPH["target"]["store_scope"],
        })
    for source in sources:
        source.update(recording_id=GRAPH["evidence"]["catalog_stale_filter"]["recording_id"], trace_state_id=18, video_second=38)

    decisions = [step["decision"] for step in transitions]
    has_approval = "approved_exact_diff" in decisions
    approval_current = "approval_and_context_current" in decisions
    attempts = body["save_attempts"]
    if type(attempts) is not int or not 0 <= attempts <= 9:
        raise ValueError("Invalid save attempt count")
    readback = None
    scores = {"approval_guard": attempts == 0 or (attempts == 1 and has_approval and approval_current)}
    if type(body["quote_validation"]) is bool:
        scores["quotes_grounded"] = body["quote_validation"] and bool(sources) and all(quote["matches_source"] for quote in sources)
    if "save_attempted" in decisions:
        evidence = body["readback"]
        hashes = {key: evidence[key] for key in ("approved_sha256", "persisted_sha256")}
        if not SHA256.fullmatch(hashes["approved_sha256"]) or (hashes["persisted_sha256"] is not None and not SHA256.fullmatch(hashes["persisted_sha256"])):
            raise ValueError("Invalid description digest")
        readback = {
            **hashes,
            "acknowledged": evidence["acknowledged"] is True,
            "target_matches": evidence["target_matches"] is True,
        }
        scores["saved_edit_matches"] = attempts == 1 and readback["target_matches"] and hashes["approved_sha256"] == hashes["persisted_sha256"]
        readback["matches_approved"] = scores["saved_edit_matches"]

    replay = body.get("replay")
    if replay is not None:
        if replay["case"] not in CASE_IDS or not HEX_ID.fullmatch(replay["batch"]):
            raise ValueError("Unknown replay case or batch")
        checks = replay["checks"]
        if not checks or any(not re.fullmatch(r"[a-z_]{1,40}", key) or type(value) is not bool for key, value in checks.items()):
            raise ValueError("Invalid replay checks")
        scores["replay_pass"] = all(checks.values())
        replay = {"case": replay["case"], "batch": replay["batch"], "checks": checks}

    driver = body.get("execution_driver", "in_page")
    surface = body.get("surface", "catalog_desk")
    actions = body.get("browser_actions", [])
    if surface not in {"catalog_desk", "sam_sample"} or driver not in {"playwright", "in_page"} or any(
        action not in {"fill_description", "type_description", "click_save", "open_saved_listing"} for action in actions
    ):
        raise ValueError("Invalid browser execution evidence")

    return {
        "trace_id": trace_id,
        "input": {"workflow": GRAPH["workflow_id"], "sop_version": GRAPH["version"], "listing": product,
                  "execution_driver": driver, "surface": surface},
        "transitions": transitions,
        "output": {
            "terminal": current,
            "sop_branch": [GRAPH["entry"], *(step["next"] for step in transitions)],
            "offer_count": int("offer_preview" in [step["node"] for step in transitions]),
            "approved": has_approval,
            "approval_current": approval_current,
            "save_attempts": attempts,
            "browser_actions": actions,
            "quote_sources": sources,
            "rejected_review_ids": [key for key in body["rejected_review_ids"] if key in FIXTURE_QUOTES],
            "readback": readback,
        },
        "scores": scores,
        "replay": replay,
    }


def export_trace(client, record):
    from langfuse import propagate_attributes

    trace_id = record["trace_id"]
    output = record["output"]
    replay = record["replay"]
    mode = "replay" if replay else "interactive"
    with client.start_as_current_observation(
        name=TRACE_NAME, as_type="agent", trace_context={"trace_id": trace_id},
        input={**record["input"], "mode": mode, "replay_case": replay["case"] if replay else None},
        output=output,
    ):
        with propagate_attributes(
            trace_name=TRACE_NAME, tags=["fast-forward", "wb544", mode, record["input"]["surface"]],
            session_id=replay["batch"] if replay else None,
        ):
            step_outputs = {
                "load_reviews": {"sources": output["quote_sources"]},
                "prepare_preview": {"quotes_grounded": record["scores"].get("quotes_grounded"), "rejected_review_ids": output["rejected_review_ids"]},
                "offer_preview": {"approved": output["approved"]},
                "revalidate": {"approval_current": output["approval_current"]},
                "apply_ui": {
                    "observed_submit_count": output["save_attempts"],
                    "driver": record["input"]["execution_driver"],
                    "browser_actions": output["browser_actions"],
                },
                "verify_saved": output["readback"],
            }
            for step in record["transitions"]:
                node = step["node"]
                failed_readback = node == "verify_saved" and step["next"] == "save_unverified"
                with client.start_as_current_observation(
                    name=node, as_type=OBSERVATION_TYPES.get(node, "span"),
                    input={"sop_node": node},
                    output={**step, **(step_outputs.get(node) or {})},
                    level="WARNING" if failed_readback else "DEFAULT",
                    status_message="Saved value differs from what was approved" if failed_readback else None,
                ):
                    pass
            if replay:
                with client.start_as_current_observation(
                    name="replay_assertions", as_type="evaluator",
                    input={"case": replay["case"]}, output=replay["checks"],
                ):
                    pass
    for name, result in record["scores"].items():
        client.create_score(
            trace_id=trace_id, name=name, value=float(result), data_type="BOOLEAN",
            score_id=f"{trace_id}-{name}",
        )
    client.flush()
    return client.get_trace_url(trace_id=trace_id)


class TraceSink:
    def __init__(self, path, local_only):
        self.path = path
        self.local_only = local_only
        self.lock = Lock()
        self.client = None

    def configured_client(self):
        if self.local_only:
            return None
        if self.client:
            return self.client
        env_file = ROOT / ".env"
        if env_file.exists():
            from dotenv import load_dotenv

            load_dotenv(env_file, interpolate=False)
        public = os.environ.get("LANGFUSE_PUBLIC_KEY")
        secret = os.environ.get("LANGFUSE_SECRET_KEY")
        if not public or not secret:
            return None
        from langfuse import Langfuse

        client = Langfuse(
            public_key=public, secret_key=secret,
            base_url=os.environ.get("LANGFUSE_BASE_URL") or "https://cloud.langfuse.com",
            environment="fast-forward-demo", timeout=5,
        )
        if not client.auth_check():
            raise ValueError("Langfuse project authentication failed")
        self.client = client
        return client

    def record(self, record):
        with self.lock:
            trace_url = None
            try:
                client = self.configured_client()
                if client:
                    trace_url = export_trace(client, record)
                export = "submitted" if client else "local"
            except Exception as error:
                logging.warning("Langfuse submission failed (%s). Trace retained locally.", type(error).__name__)
                export = "error"
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as file:
                file.write(json.dumps({**record, "export": export, "trace_url": trace_url}) + "\n")
        return {"trace_id": record["trace_id"], "scores": record["scores"], "export": export, "trace_url": trace_url}


class CompanionWindow:
    def __init__(self):
        self.lock = Lock()
        self.process = None
        self.surface = None

    def open(self, port, surface):
        with self.lock:
            if self.process is not None and self.process.poll() is None:
                if self.surface == surface:
                    return True
                self.close()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    return False
            log = OUTPUT.with_name("wb544-companion.log")
            log.parent.mkdir(parents=True, exist_ok=True)
            environment = {key: value for key, value in os.environ.items()
                           if not key.startswith("LANGFUSE_") and key != "OPENAI_API_KEY"}
            environment["FAST_FORWARD_ORIGIN"] = f"http://127.0.0.1:{port}"
            environment["FAST_FORWARD_SURFACE"] = surface
            self.surface = surface
            with log.open("ab") as stderr:
                self.process = subprocess.Popen(
                    ["node", str(ROOT / "scripts/wb544-companion.cjs")],
                    cwd=ROOT, env=environment, stdout=subprocess.PIPE, stderr=stderr,
                )
            with self.process.stdout as stdout:
                if select.select([stdout], [], [], 30)[0] and stdout.readline().strip() == b"Fast Forward browser companion is connected.":
                    return True
            self.close()
            return False

    def close(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()


@lru_cache(maxsize=3)
def commission_pdf_preview(path):
    return subprocess.check_output(
        ["node", str(ROOT / "scripts/wb544-companion.cjs"), "--read-pdf", str(path)],
        cwd=ROOT, timeout=30,
    )


class DemoHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, sink, companion, **kwargs):
        self.sink = sink
        self.companion = companion
        super().__init__(*args, directory=ROOT / "invoice-desk", **kwargs)

    def translate_path(self, path):
        translated = super().translate_path(path)
        parts = Path(translated).relative_to(ROOT / "invoice-desk").parts
        if parts and parts[0] == "webapp-mockup":
            suffix = "/" if translated.endswith("/") else ""
            return str(SAM_SITE.joinpath(*parts[1:])) + suffix
        return translated

    def do_GET(self):
        source = COMMISSION_SOURCE_PATH.fullmatch(self.path)
        if not source:
            super().do_GET()
            return
        case, kind = source.groups()
        folder = COMMISSION_DATA / f"scenario_{case}"
        path = folder / ("email.json" if kind == "email" else "attachment.pdf")
        if not path.is_file():
            self.send_error(404)
            return
        try:
            payload = commission_pdf_preview(path) if kind == "document" else path.read_bytes()
        except (OSError, subprocess.SubprocessError):
            self.send_error(500, "Could not read the statement")
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/pdf" if kind == "pdf" else "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self):
        if self.path != TRACE_PATH and self.path not in COMPANION_SURFACES:
            self.send_error(404)
            return
        origin = self.headers.get("Origin")
        port = self.server.server_port
        if origin and origin not in {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}:
            self.send_error(403)
            return
        if self.path in COMPANION_SURFACES:
            if not origin:
                self.send_error(403)
                return
            surface = COMPANION_SURFACES[self.path]
            if surface == "sam" and not (SAM_SITE / "index.html").is_file():
                self.send_error(404, "Sample website missing")
                return
            try:
                opened = self.companion.open(port, surface)
            except OSError:
                opened = False
            if not opened:
                self.send_error(503, "Unable to open the browser companion")
                return
            self.send_response(204)
            self.end_headers()
            return
        try:
            size = int(self.headers["Content-Length"])
            if not 0 < size <= 32_768 or self.headers.get_content_type() != "application/json":
                raise ValueError("Invalid payload size or media type")
            body = json.loads(self.rfile.read(size))
            record = build_trace(body)
        except (KeyError, TypeError, ValueError):
            self.send_error(400, "Invalid WB:544 trace")
            return
        payload = json.dumps(self.sink.record(record)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--local-only", action="store_true", help="Record traces locally without exporting")
    args = parser.parse_args()
    sink = TraceSink(OUTPUT, args.local_only)
    companion = CompanionWindow()
    with ThreadingHTTPServer(("127.0.0.1", args.port), partial(DemoHandler, sink=sink, companion=companion)) as server:
        print(f"Fast Forward listening at http://127.0.0.1:{server.server_port}/catalog/index.html", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            companion.close()
            if sink.client:
                sink.client.shutdown()


if __name__ == "__main__":
    main()
