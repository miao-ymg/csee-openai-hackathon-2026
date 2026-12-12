#!/usr/bin/env python3
"""List or retrieve exact SOP/trace members from the original WONDERBREAD release."""

import argparse
from pathlib import Path
import re
import zipfile

from inspect_drive_zips import RemoteZip

URL = "https://zenodo.org/records/14094162/files/demos_sop_and_trace_only.zip"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workflow_ids", nargs="+", help="Quote each complete 'task @ timestamp' ID")
    parser.add_argument("--out", type=Path, help="Extract text/JSON only; otherwise print exact members")
    args = parser.parse_args()
    for workflow_id in args.workflow_ids:
        if not re.fullmatch(r"\d+ @ \d{4}(?:-\d{2}){5}", workflow_id):
            parser.error(f"Invalid workflow ID: {workflow_id}")
    with RemoteZip(URL) as remote, zipfile.ZipFile(remote) as archive:
        members = {info.filename: info for info in archive.infolist()}
        for workflow_id in args.workflow_ids:
            matches = [
                info for name, info in members.items()
                if not any(part.startswith(("._", "__MACOSX")) for part in name.split("/"))
                and f"/{workflow_id}/" in name
                and Path(name).name in (f"{workflow_id}.json", f"SOP - {workflow_id}.txt")
            ]
            if len(matches) != 2:
                raise ValueError(f"Expected trace and procedure for {workflow_id}, found {[item.filename for item in matches]}")
            for info in matches:
                print(f"{info.filename}\t{info.file_size}\t{info.compress_size}")
                if args.out:
                    output = args.out / workflow_id
                    output.mkdir(parents=True, exist_ok=True)
                    (output / Path(info.filename).name).write_bytes(archive.read(info))
        print(f"Downloaded {remote.received:,} bytes in bounded ranges")


if __name__ == "__main__":
    main()
