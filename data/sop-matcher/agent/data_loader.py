"""
Bridges the real synthetic_data/ scenarios (data/synthetic_data/scenario_NN/
email.json + optional attachment.pdf, generated in a separate session) into
the shape matcher.match_and_plan() expects: a flat dict with
from/subject/body/attachment_summary (attachment_summary here is the raw
extracted PDF text, not a hand-written summary -- more realistic, and the
matcher's prompt doesn't care which, it just reasons over whatever text is
there).

Also loads manifest.json, normalizing "none" (string, as written by the
data-gen session) to None so it compares cleanly against matcher output.
"""
import json
import os
import glob
from pypdf import PdfReader

DATA_DIR = os.environ.get(
    "SYNTHETIC_DATA_DIR",
    os.path.join(os.path.dirname(__file__), "..", "..", "synthetic_data"),
)


def _extract_pdf_text(path: str) -> str:
    reader = PdfReader(path)
    return "\n".join(page.extract_text() or "" for page in reader.pages).strip()


def load_scenario(scenario_dir: str, *, include_envelope: bool = False) -> dict:
    with open(os.path.join(scenario_dir, "email.json")) as f:
        email = json.load(f)

    attachment_path = os.path.join(scenario_dir, "attachment.pdf")
    attachment_summary = None
    if os.path.exists(attachment_path):
        attachment_summary = _extract_pdf_text(attachment_path)

    item = {
        "from": email["from"],
        "subject": email["subject"],
        "body": email["body"],
        "attachment_summary": attachment_summary,
    }
    if include_envelope:
        item.update(date=email.get("date"), to=email.get("to"))
    return item


def load_all_scenarios(data_dir: str = DATA_DIR, *, include_envelope: bool = False) -> dict[str, dict]:
    """Returns {scenario_id: email_dict} for every scenario_* folder found."""
    scenarios = {}
    for d in sorted(glob.glob(os.path.join(data_dir, "scenario_*"))):
        scenario_id = os.path.basename(d)
        scenarios[scenario_id] = load_scenario(d, include_envelope=include_envelope)
    return scenarios


def load_manifest(data_dir: str = DATA_DIR) -> dict[str, dict]:
    """Returns {scenario_id: {expected_sop, expected_confidence_tier, dimension, notes}}
    with expected_sop normalized so the string "none" becomes None."""
    with open(os.path.join(data_dir, "manifest.json")) as f:
        rows = json.load(f)
    out = {}
    for row in rows:
        expected_sop = row["expected_sop"]
        if expected_sop == "none":
            expected_sop = None
        out[row["scenario_id"]] = {**row, "expected_sop": expected_sop}
    return out


if __name__ == "__main__":
    scenarios = load_all_scenarios()
    manifest = load_manifest()
    print(f"loaded {len(scenarios)} scenarios, {len(manifest)} manifest entries")
    for sid in scenarios:
        has_attachment = scenarios[sid]["attachment_summary"] is not None
        expected = manifest.get(sid, {}).get("expected_sop")
        tier = manifest.get(sid, {}).get("expected_confidence_tier")
        print(f"  {sid}: attachment={has_attachment!s:5s} expected_sop={expected!s:40s} tier={tier}")
