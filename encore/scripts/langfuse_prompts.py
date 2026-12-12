"""Keep the gate wordings in Langfuse prompt management, one version per wording.

    uv run python scripts/langfuse_prompts.py                    # register what is missing, show the versions
    uv run python scripts/langfuse_prompts.py --production v5    # move the production label to the version labelled v5

Each wording in `encore.matcher.WORKING_WORDINGS` becomes one version of the text prompt
`gate-question`, labelled with its wording name (v1, v2, ...). The version labelled `production` is
what the matcher fetches when no wording is named (ENCORE_WORKING_WORDING unset). A wording that is
already there with the same text is left alone, so running this twice changes nothing.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from encore.cli import load_env  # noqa: E402

NOTES = {
    "v1": "First wording: has the person started, and is it clear which process.",
    "v2": "Judge only from the open email, attachment and last actions.",
    "v3": "Beyond reasonable doubt.",
    "v4": "The bare one-line question.",
    "v5": "Written from the Langfuse traces of v1: name the yes case, ignore whether the person has started.",
    "v6": "v5 plus: once the attachment is open its columns decide, whatever the subject says.",
}
SECOND_LOOK_NOTES = {
    "v1": "Leave the chosen column out and ask again; another sure answer means two columns could hold the value.",
    "v2": "Stricter: only a column with the same kind of value counts (gross and net), not a premium for a commission.",
    "v3": "v2 plus: a different quantity does not count even when numbers are equal. Tried on the flagged moments, not used.",
}


def existing(client, name: str, label: str):
    try:
        return client.get_prompt(name, label=label, cache_ttl_seconds=0, max_retries=0, fetch_timeout_seconds=10)
    except Exception:
        return None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--production", default=None, help="wording whose version gets the production label")
    ap.add_argument("--prompt", default="gate-question", choices=["gate-question", "column-second-look"],
                    help="which prompt --production applies to")
    args = ap.parse_args()
    load_env()
    from langfuse import get_client

    from encore import matcher

    client = get_client()
    if not client.auth_check():
        sys.exit("Langfuse keys are not accepted.")
    for name, wordings, notes, tag in ((matcher.GATE_PROMPT, matcher.WORKING_WORDINGS, NOTES, "gate"),
                                       (matcher.SECOND_LOOK_PROMPT, matcher.SECOND_LOOK_WORDINGS, SECOND_LOOK_NOTES, "columns")):
        for wording, text in wordings.items():
            found = existing(client, name, wording)
            if found is not None and found.prompt == text:
                print(f"{name} {wording}: version {found.version}, unchanged")
                continue
            made = client.create_prompt(name=name, prompt=text, labels=[wording], type="text",
                                        tags=["encore", tag], config={"wording": wording},
                                        commit_message=notes.get(wording, f"wording {wording}"))
            print(f"{name} {wording}: created version {made.version}")
    name = args.prompt
    if args.production:
        found = existing(client, name, args.production)
        if found is None:
            sys.exit(f"no version labelled {args.production}")
        client.update_prompt(name=name, version=found.version, new_labels=[args.production, "production"])
        print(f"{name}: production label now on version {found.version} ({args.production})")
    prod = existing(client, name, "production")
    print(f"{name}: production = version {prod.version if prod else 'none'}")


if __name__ == "__main__":
    main()
