#!/usr/bin/env python3
"""Fetch the small, public sources used to build the catalog."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
from urllib.parse import quote

from build_catalog import A11Y, A11Y_REV, MARBLE_REV, PSAI_REV, SOP, SOP_REV, SOP_TITLES, WEBARENA_REV, WB, WB_REV


def build_urls():
    marble = f"https://raw.githubusercontent.com/marble-company/make-it-hackathon/{MARBLE_REV}"
    repo = "anaisleila/computer-use-data-psai"
    a11y_full = "berkeley-hci/A11y-CUA"
    a11y_full_rev = "e1680f3b1733a90404a56e7c192051406183ad1f"
    urls = {
        "wb-metadata.raw": "https://zenodo.org/records/14094162/files/metadata.json",
        "webarena-tasks.raw": f"https://raw.githubusercontent.com/web-arena-x/webarena/{WEBARENA_REV}/config_files/test.raw.json",
        "psai-hub.raw": f"https://huggingface.co/api/datasets/{repo}/revision/{PSAI_REV}",
        "psai-tree.raw": f"https://huggingface.co/api/datasets/{repo}/tree/{PSAI_REV}?recursive=true",
        "a11y-hub.raw": f"https://huggingface.co/api/datasets/{a11y_full}/revision/{a11y_full_rev}",
        "a11y-reduced-hub.raw": f"https://huggingface.co/api/datasets/berkeley-hci/Reduced-A11y-CUA/revision/{A11Y_REV}",
        "wb-readme.raw": f"{WB}/raw/{WB_REV}/README.md",
    }
    for task in range(1, 61):
        urls[f"a11y-task-{task}.raw"] = f"{A11Y}/resolve/{A11Y_REV}/SU/SU1/{task}/metadata_{task}.json"
    for config in SOP_TITLES:
        files = ["test_set_with_outputs.csv"]
        if config == "email_intent":
            files.append("data.csv")
        if config != "order_fulfillment":
            urls[f"sop-meta-{config}.raw"] = f"{SOP}/resolve/{SOP_REV}/data/{config}/metadata.json"
        for file in files:
            path = f"data/{config}/{file}"
            urls[f'sopfile-{path.replace("/", "-")}.raw'] = f"{SOP}/resolve/{SOP_REV}/{quote(path)}"
    for workflow, rollouts in {
        "invoice-follow-up": ("demo-01", "demo-02"),
        "purchase-routing": ("P-101", "P-102", "P-103", "P-104"),
    }.items():
        for rollout in rollouts:
            url = f"{marble}/data/{workflow}/rollouts/{rollout}.json"
            urls[f"data-{workflow}-rollouts-{rollout}.json.raw"] = url
    return urls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    args.destination.mkdir(parents=True, exist_ok=True)
    urls = build_urls()

    def fetch(item):
        name, url = item
        data = subprocess.check_output(
            ["curl", "-fsSL", "--retry", "1", "--max-time", "25", "--max-filesize", "3000000", url]
        )
        (args.destination / name).write_bytes(data)

    with ThreadPoolExecutor(max_workers=10) as pool:
        list(pool.map(fetch, urls.items()))
    print(f"Fetched {len(urls)} small source files")


if __name__ == "__main__":
    main()
