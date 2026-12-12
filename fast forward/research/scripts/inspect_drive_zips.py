#!/usr/bin/env python3
"""Read GUIOpsBench ZIP directories and small metadata members using byte ranges."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from html import unescape
import io
import json
from pathlib import Path
import re
import struct
import subprocess
import zlib
import tempfile
from urllib.parse import urlencode
import zipfile

FOLDERS = {
    "grounding": "1rK5nZfdd0-iTw6Lhihp86eYJVGX_1a2u",
    "completion": "1lQ1XsAmR7U4cyTviHoghTiMBDlFLtdd5",
    "understanding": "13TZpL3EMpG8BNblv1Kk1pOTpCJe0qSTw",
}
LIMIT = 8_000_000


def curl(url, *args):
    return subprocess.check_output(
        ["curl", "-fsSL", "--retry", "1", "--max-time", "25", *args, url]
    )


class RemoteZip(io.RawIOBase):
    def __init__(self, url, size=None):
        self.url = url
        self.position = 0
        self.received = 0
        if size is None:
            first, size = self.get_range(0, 7)
            if not first.startswith(b"PK"):
                raise ValueError("The URL did not return a ZIP")
        self.size = size

    def get_range(self, start, end):
        count = end - start + 1
        if not 0 < count <= LIMIT or self.received + count > 2 * LIMIT:
            raise ValueError("ZIP metadata budget exceeded")
        separator = "&" if "?" in self.url else "?"
        url = f"{self.url}{separator}metadata_range={start}-{end}"
        with tempfile.NamedTemporaryFile() as headers:
            data = curl(url, "--range", f"{start}-{end}", "--max-filesize",
                        str(max(count, 65536)), "--dump-header", headers.name)
            ranges = re.findall(
                rb"^content-range:\s*bytes\s+(\d+)-(\d+)/(\d+)",
                Path(headers.name).read_bytes(), re.IGNORECASE | re.MULTILINE,
            )
        if not ranges or tuple(map(int, ranges[-1][:2])) != (start, end) or len(data) != count:
            raise ValueError(f"Server did not return requested range {start}-{end}")
        self.received += count
        return data, int(ranges[-1][2])

    def seekable(self):
        return True

    def readable(self):
        return True

    def seek(self, offset, whence=io.SEEK_SET):
        origin = {io.SEEK_SET: 0, io.SEEK_CUR: self.position, io.SEEK_END: self.size}[whence]
        self.position = origin + offset
        if self.position < 0:
            raise OSError("Negative seek position")
        return self.position

    def tell(self):
        return self.position

    def read(self, size=-1):
        remaining = self.size - self.position
        count = remaining if size < 0 else min(remaining, size)
        if count <= 0:
            return b""
        data, total = self.get_range(self.position, self.position + count - 1)
        if total != self.size:
            raise ValueError("Remote ZIP size changed")
        self.position += count
        return data


def list_files(group):
    url = f"https://drive.google.com/drive/folders/{FOLDERS[group]}"
    page = curl(url, "--max-filesize", "3000000").decode()
    pattern = r'data-id="([\w-]+)" jsname="vtaz5c"[^>]+data-tooltip="([^"]+\.zip) '
    files = sorted({(unescape(name), file_id) for file_id, name in re.findall(pattern, page)})
    if len(files) != 8:
        raise ValueError(f"Expected eight archives for {group}, got {len(files)}")
    return files



def read_deflated_member(remote, info):
    # This fetch is bounded to the local header and its compressed member.
    # A short lookahead accommodates the ZIP header extension and UTF-8 path.
    start = info.header_offset
    size = 30 + len(info.filename.encode("utf-8")) + 256 + info.compress_size
    data, _ = remote.get_range(start, min(start + size, remote.size) - 1)
    if data[:4] != b"PK\x03\x04":
        raise ValueError(f"Bad local ZIP header for {info.filename}")
    name_size, extra_size = struct.unpack_from("<HH", data, 26)
    offset = 30 + name_size + extra_size
    if offset + info.compress_size > len(data):
        data, _ = remote.get_range(start + offset, start + offset + info.compress_size - 1)
    else:
        data = data[offset:offset + info.compress_size]
    if info.compress_type == zipfile.ZIP_DEFLATED:
        data = zlib.decompress(data, -zlib.MAX_WBITS)
    elif info.compress_type != zipfile.ZIP_STORED:
        raise ValueError(f"Unsupported ZIP compression for {info.filename}")
    if len(data) != info.file_size or zlib.crc32(data) != info.CRC:
        raise ValueError(f"ZIP CRC or size differs for {info.filename}")
    return data.decode("utf-8")


def read_sops(url, size, entries):
    # Independent byte ranges avoid sharing a seek position.
    def extract(info):
        remote = RemoteZip(url, size)
        try:
            return info.filename, read_deflated_member(remote, info), remote.received
        except (ValueError, subprocess.SubprocessError) as exc:
            print(f"{info.filename}: {exc}", flush=True)
            return info.filename, None, remote.received
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(extract, entries))


def inspect(job):
    name, file_id, member_limit, all_sops = job
    query = urlencode({"id": file_id, "export": "download", "confirm": "t"})
    remote = RemoteZip(f"https://drive.usercontent.google.com/download?{query}")
    with zipfile.ZipFile(remote) as archive:
        members = [
            {"name": info.filename, "size": info.file_size, "compressed_size": info.compress_size}
            for info in archive.infolist()
            if info.filename.endswith((".json", ".jsonl", ".csv", ".txt", ".md"))
            and not any(part.startswith(("._", "__MACOSX")) for part in info.filename.split("/"))
        ]
        examples = {}
        if name.startswith("ops_task_completion"):
            sample = [member for member in members if member["name"].endswith("/sop.json")]
        else:
            sample = [member for member in members if "/doms/" not in member["name"]]
        if all_sops:
            entries = [archive.getinfo(member["name"]) for member in sample if 0 < member["size"] <= 1_000_000]
            for path, data, size in read_sops(remote.url, remote.size, entries):
                remote.received += size
                if data:
                    examples[path] = data
            print(f"{name}: {len(examples)} of {len(sample)} SOP texts", flush=True)
        for member in sample[:member_limit]:
            if 0 < member["size"] <= 1_000_000:
                examples[member["name"]] = archive.read(member["name"]).decode("utf-8", "replace")
    print(f"{name}: {len(members)} metadata files, {remote.received:,} bytes retrieved", flush=True)
    return {
        "name": name, "file_id": file_id, "archive_size": remote.size,
        "members": members, "examples": examples, "bytes_read": remote.received,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=FOLDERS)
    parser.add_argument("output", type=Path)
    parser.add_argument("--examples", type=int, default=0,
                        help="Maximum number of small metadata members to read per archive")
    parser.add_argument("--all-sops", action="store_true", help="Read completion SOP text from individually bounded ranges")
    args = parser.parse_args()
    if args.all_sops and args.group != "completion":
        parser.error("--all-sops requires the completion group")
    jobs = [(name, file_id, args.examples, args.all_sops) for name, file_id in list_files(args.group)]
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(inspect, jobs))
    args.output.write_text(json.dumps(results, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
