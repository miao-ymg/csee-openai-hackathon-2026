#!/usr/bin/env python3
"""Index or extract selected members from WONDERBREAD ZIPs using HTTP ranges."""

import argparse
import io
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
from zipfile import ZipFile

RECORD = 'https://zenodo.org/records/14094162/files/'
ARCHIVES = {
    'demos': 132_654_580_976,
    'debug_demos': 942_954_169,
    'demos_sop_and_trace_only': 771_411_148,
    'gold_demos': 33_048_721_712,
    'gold_demos_sop_and_trace_only': 190_530_778,
}
RECORDING_ID = re.compile(r'\d+ @ \d{4}(?:-\d{2}){5}')
RECORDING_FOLDER = re.compile(r'(?P<id>\d+ @ \d{4}(?:-\d{2}){5})(?: \(1\))?')
CHUNK_BYTES = 12_000_000
DIRECTORY_BUDGET = 95_000_000
MEMBER_BUDGET = 130_000_000


class ArchiveReader(io.RawIOBase):
    def __init__(self, name, budget=DIRECTORY_BUDGET):
        self.name = name
        self.url = f'{RECORD}{name}.zip'
        self.size = ARCHIVES[name]
        self.position = 0
        self.received = 0
        self.budget = budget

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=io.SEEK_SET):
        self.position = (0, self.position, self.size)[whence] + offset
        if self.position < 0:
            raise OSError('Negative seek position')
        return self.position

    def read(self, length=-1):
        remaining = self.size - self.position
        count = remaining if length < 0 else min(length, remaining)
        if count <= 0:
            return b''
        if self.received + count > self.budget:
            raise ValueError(f'{self.name}: HTTP range budget exceeded')
        chunks = []
        end = self.position + count
        for start in range(self.position, end, CHUNK_BYTES):
            stop = min(start + CHUNK_BYTES, end) - 1
            chunks.append(self._read_range(start, stop))
        self.position = end
        self.received += count
        return b''.join(chunks)

    def _read_range(self, start, stop):
        count = stop - start + 1
        with tempfile.NamedTemporaryFile() as headers:
            data = subprocess.check_output([
                'curl', '--fail', '--silent', '--show-error', '--location',
                '--retry', '2', '--retry-delay', '1', '--max-time', '45',
                '--dump-header', headers.name, '--max-filesize', str(max(65_536, count)),
                '--range', f'{start}-{stop}', f'{self.url}?dataset_range={start}-{stop}',
            ])
            ranges = re.findall(rb'^content-range:\s*bytes\s+(\d+)-(\d+)/(\d+)',
                                Path(headers.name).read_bytes(), re.IGNORECASE | re.MULTILINE)
        if len(data) != count or not ranges or tuple(map(int, ranges[-1])) != (start, stop, self.size):
            raise ValueError(f'{self.name}: response differs from requested byte range {start}-{stop}')
        return data


def member_index(archive):
    recordings = {}
    duplicates = []
    for member in archive.infolist():
        path = PurePosixPath(member.filename)
        if member.is_dir() or any(part.startswith(('._', '__MACOSX')) for part in path.parts):
            continue
        folder = next((match for part in path.parts[:-1]
                       if (match := RECORDING_FOLDER.fullmatch(part))), None)
        if folder is None:
            continue
        recording = folder['id']
        item = recordings.setdefault(recording, {'screenshots': 0, 'folder': folder.group(0)})
        if item['folder'] != folder.group(0):
            raise ValueError(f'Two archive folders resolve to {recording}')
        if path.suffix == '.png' and 'screenshots' in path.parts:
            item['screenshots'] += 1
            continue
        name = path.name.replace(folder.group(0), recording)
        kind = {
            f'{recording}.mp4': 'video',
            f'{recording}.json': 'trace',
            f'[raw] {recording}.json': 'raw_trace',
            f'SOP - {recording}.txt': 'sop',
            f'[raw] SOP - {recording}.txt': 'raw_sop',
        }.get(name)
        if kind is None:
            continue
        data = {
            'path': member.filename,
            'bytes': member.file_size,
            'compressed_bytes': member.compress_size,
            'crc32': f'{member.CRC:08x}',
            'header_offset': member.header_offset,
        }
        if kind in item:
            duplicates.append({'recording': recording, 'kind': kind, 'path': member.filename})
        item[kind] = data
    return recordings, duplicates


def index(name, destination):
    with ArchiveReader(name) as response, ZipFile(response) as archive:
        recordings, duplicates = member_index(archive)
        result = {
            'archive_url': response.url,
            'archive_bytes': response.size,
            'retrieved_bytes': response.received,
            'recordings': recordings,
            'duplicate_members': duplicates,
        }
    destination.write_text(json.dumps(result, ensure_ascii=False))
    counts = {kind: sum(bool(row.get(kind)) for row in recordings.values())
              for kind in ('video', 'trace', 'raw_trace', 'sop', 'screenshots')}
    print(f'{name}: {len(recordings)} IDs {counts}, {response.received:,} bytes retrieved', flush=True)


def extract(args):
    with ArchiveReader(args.archive, DIRECTORY_BUDGET + MEMBER_BUDGET) as response, ZipFile(response) as archive:
        recordings, _ = member_index(archive)
        members = [recordings[recording][kind] for recording in args.recording for kind in args.kind]
        if sum(item['bytes'] for item in members) > MEMBER_BUDGET:
            raise ValueError('Selected ZIP members exceed the extraction budget')
        for item in members:
            member = item['path']
            path = PurePosixPath(member)
            recording = next(match['id'] for part in path.parts[:-1]
                             if (match := RECORDING_FOLDER.fullmatch(part)))
            destination = args.output / recording / path.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(archive.read(member))
            print(f'{destination} ({item["bytes"]:,} bytes)', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    index_parser = commands.add_parser('index', help='Fetch central directories only')
    index_parser.add_argument('output', type=Path)
    index_parser.add_argument('archives', nargs='+', choices=ARCHIVES)
    extract_parser = commands.add_parser('extract', help='Download exact recording assets')
    extract_parser.add_argument('output', type=Path)
    extract_parser.add_argument('archive', choices=ARCHIVES)
    extract_parser.add_argument('recording', nargs='+')
    extract_parser.add_argument('--kind', nargs='+', choices=('video', 'trace', 'raw_trace', 'sop'), required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.command == 'index':
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs = [pool.submit(index, name, args.output / f'{name}-index.json') for name in args.archives]
            for job in jobs:
                job.result()
    else:
        if any(not RECORDING_ID.fullmatch(recording) for recording in args.recording):
            parser.error('Quote each recording ID in full')
        extract(args)


if __name__ == '__main__':
    main()
