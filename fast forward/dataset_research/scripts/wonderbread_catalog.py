#!/usr/bin/env python3
"""Join WONDERBREAD Parquet, Zenodo indexes, and WebArena labels into demonstration rows."""

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from xml.etree import ElementTree as ET
from zipfile import ZipFile

RELEASE = 'https://zenodo.org/records/14094162'
MIRROR = 'https://huggingface.co/datasets/tkukurin/wonderbread'
WEB_ARENA = 'https://github.com/web-arena-x/webarena/blob/dce04686a56253aefba7b18a4fa0937cf1dc987b/config_files/test.raw.json'
APPLICATIONS = {
    'gitlab': 'GitLab',
    'reddit': 'Postmill (Reddit clone)',
    'shopping': 'OneStopShop (Magento storefront)',
    'shopping_admin': 'Magento Admin',
}
XLSX_NS = {'x': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}


def load_json(path):
    return json.loads(path.read_bytes())


def records(book):
    with ZipFile(book) as archive:
        shared = ET.fromstring(archive.read('xl/sharedStrings.xml'))
        strings = [''.join(item.itertext()) for item in shared]
        for sheet in range(2, 8):
            root = ET.fromstring(archive.read(f'xl/worksheets/sheet{sheet}.xml'))
            for row in root.findall('.//x:row', XLSX_NS)[1:]:
                values = {}
                for cell in row.findall('./x:c', XLSX_NS):
                    value = cell.find('./x:v', XLSX_NS)
                    if value is not None:
                        col = cell.attrib['r'].rstrip('0123456789')
                        values[col] = strings[int(value.text)] if cell.get('t') == 's' else value.text
                yield values


def workbook_assignments(book):
    by_folder = defaultdict(list)
    pseudonyms = {}
    for row in records(book):
        person = ' '.join(row.get('B', '').casefold().split())
        match = re.search(r'drive\.google\.com/drive/(?:u/\d+/)?folders/([\w-]+)', row.get('C', ''))
        if not person or not match:
            continue
        label = pseudonyms.setdefault(person, f'WB-H{len(pseudonyms) + 1:02d}')
        by_folder[match.group(1)].append({
            'demonstrator_id': label,
            'reported_difficulty': row.get('E'),
            'possibility_annotation': row.get('D'),
            'has_workbook_note': bool(row.get('F', '').strip()),
        })
    return by_folder, len(pseudonyms)


def only(items):
    values = set(filter(None, items))
    return next(iter(values)) if len(values) == 1 else None


def media_fields(assets, collection, kind):
    member = assets.get(kind)
    return {
        f'{kind}_path': member['path'] if member else None,
        f'{kind}_bytes': member['bytes'] if member else None,
        f'{kind}_crc32': member['crc32'] if member else None,
        f'{kind}_url': collection if member else None,
    }


def modality_fields(raw):
    events = json.loads(raw)
    if isinstance(events, dict):
        events = events['trace']
    actions = [item['data'] for item in events if item['type'] == 'action']
    states = [item['data'] for item in events if item['type'] == 'state']
    kinds = Counter(action['type'] for action in actions)
    times = [item['data'].get('secs_from_start') for item in events]
    times = [value for value in times if isinstance(value, (int, float))]
    seen_programs = sorted({state['active_application_name'] for state in states
                            if state.get('active_application_name')})
    return {
        'mouse': any(kind in kinds for kind in ('click', 'mouseup', 'mousedown')),
        'keyboard': any(kind in kinds for kind in ('keystroke', 'keypress', 'keydown', 'keyup', 'type')),
        'timestamped': bool(times) and all(action.get('timestamp') for action in actions),
        'dom': any(state.get('html') for state in states),
        'dom_element_snapshot': any(bool(state.get('json_state')) for state in states),
        'accessibility': any(state.get(key) for state in states
                             for key in ('axtree', 'ax_tree', 'accessibility_tree', 'AXTree')),
        'steps': len(actions),
        'state_count': len(states),
        'action_types': dict(kinds),
        'trace_end_seconds': round(max(times), 4) if times else None,
        'trace_start_seconds': round(min(times), 4) if times else None,
        'first_observed_page': urlparse(states[0].get('url') or '').path if states else None,
        'last_observed_page': urlparse(states[-1].get('url') or '').path if states else None,
        'observed_programs': seen_programs,
    }


def expectation(evaluation):
    answer = evaluation.get('reference_answers')
    checks = evaluation.get('program_html') or []
    types = evaluation['eval_types']
    deterministic_answer = isinstance(answer, dict) and bool(answer.keys() & {'exact_match', 'must_include', 'must_exclude'})
    deterministic_dom = bool(checks) and all(set(check.get('required_contents', ())) <= {'exact_match', 'must_include', 'must_exclude'}
                                             and bool(check.get('required_contents')) for check in checks)
    objective = bool(deterministic_answer or deterministic_dom or evaluation.get('reference_url'))
    outcome = {key: evaluation[key] for key in ('reference_answers', 'reference_url', 'program_html')
               if evaluation.get(key)}
    final_state = {key: outcome[key] for key in ('reference_url', 'program_html') if key in outcome}
    return {
        'objective_ground_truth': objective,
        'ground_truth_type': '+'.join(types),
        'expected_outcome': json.dumps(outcome, ensure_ascii=False) if outcome else None,
        'expected_final_state': json.dumps(final_state, ensure_ascii=False) if final_state else None,
    }


def normalized(args):
    import pyarrow.parquet as pq

    full = load_json(args.index / 'demos-index.json')
    trace = load_json(args.index / 'demos_sop_and_trace_only-index.json')
    gold = load_json(args.index / 'gold_demos-index.json')
    debug = load_json(args.index / 'debug_demos-index.json')
    paths = {kind: data['recordings'] for kind, data in [('full', full), ('trace', trace), ('gold', gold), ('debug', debug)]}
    with args.asset_validation.open(newline='') as source:
        validation = {row['folder_name']: row for row in csv.DictReader(source)}
    drive = defaultdict(set)
    for item in load_json(args.drive_metadata)['results']:
        if item and item.get('folder_id'):
            drive[item['folder_name']].add(item['folder_id'])
    assignments, workbook_count = workbook_assignments(args.annotator_workbook)
    tasks = {item['task_id']: item for item in load_json(args.webarena)}
    evidence = load_json(args.verified_samples) if args.verified_samples else {}
    file = pq.ParquetFile(args.parquet)
    counts = Counter()
    recording_sets = defaultdict(set)
    demo_sizes = []
    authors = set()
    distinct = set()
    actions = Counter()
    difficulties = Counter()
    possibility = Counter()
    status = Counter()
    cameras = Counter()
    for batch in file.iter_batches(batch_size=8):
        for item in batch.to_pylist():
            recording_id = item['workflow_id']
            if recording_id in distinct:
                raise ValueError(f'Duplicate recording ID: {recording_id}')
            distinct.add(recording_id)
            task = tasks[item['task_id']]
            assets = paths['full'][recording_id]
            trace_assets = paths['trace'][recording_id]
            if assets['trace']['crc32'] != trace_assets['trace']['crc32']:
                raise ValueError(f'Different processed traces within release for {recording_id}')
            author_validation = validation[assets['folder']]
            if author_validation['is_mp4'] != 'True' or author_validation['is_trace_valid'] != 'True':
                raise ValueError(f'Unexpected asset-validation status for {recording_id}')
            folders = drive[assets['folder']] | drive[recording_id]
            candidates = [assignment for folder in folders for assignment in assignments[folder]]
            label = only(candidate['demonstrator_id'] for candidate in candidates)
            if label:
                authors.add(label)
                recording_sets['author_joined'].add(recording_id)
            difficulty = only(candidate['reported_difficulty'] for candidate in candidates)
            if difficulty:
                difficulties[difficulty] += 1
            possibility_label = only(candidate['possibility_annotation'] for candidate in candidates)
            if possibility_label:
                possibility[possibility_label] += 1
            if item['intent'] != task['intent']:
                counts['intent_literal_mismatch'] += 1
            sample = evidence.get(recording_id, {})
            row = {
                'dataset': 'WONDERBREAD',
                'configuration': 'full',
                'split': 'train',
                'task_id': str(item['task_id']),
                'recording_id': recording_id,
                'actor': 'human',
                'demonstrator_id': label,
                'application': APPLICATIONS[item['site']],
                'os': None,
                'description': item['intent'],
                'canonical_task_description': task['intent'],
                'category': 'browser',
                'subcategory': task.get('intent_template'),
                'difficulty': difficulty,
                'cross_application': len(task['sites']) > 1,
                'video': bool(assets.get('video')),
                'screenshots': assets['screenshots'] > 0,
                'screenshot_count': assets['screenshots'],
                'sop': bool(item['sop'] and assets.get('sop')),
                'human_explanation': None,
                'operator_note_available': any(candidate['has_workbook_note'] for candidate in candidates),
                'possibility_annotation': possibility_label,
                'synchronized': None,
                'duration_seconds': None,
                'result': 'unlabeled',
                'quality': 'Unknown',
                'quality_basis': 'Capture and trace indexed. Individual end-state and media synchronization reviewed on selected recordings.',
                'intent_template_id': task.get('intent_template_id'),
                'authentication_required': task.get('require_login'),
                'requires_reset': task.get('require_reset'),
                'required_applications': [APPLICATIONS[item['site']]],
                'start_url': task.get('start_url'),
                'environment_reproducibility': 'WebArena seeded self-hosted application, fixture and evaluator setup required',
                'source_url': RELEASE,
                'task_definition_url': WEB_ARENA,
                'parquet_url': MIRROR,
                'drive_folder_url': f'https://drive.google.com/drive/folders/{next(iter(folders))}' if len(folders) == 1 else None,
                'debug_archive_member': recording_id in paths['debug'],
                'gold_archive_member': recording_id in paths['gold'],
                'notes': 'Zenodo folder contains a (1) suffix. Public Parquet uses the base ID.' if assets['folder'] != recording_id else '',
                **media_fields(assets, full['archive_url'], 'video'),
                **media_fields(assets, full['archive_url'], 'sop'),
                **expectation(task['eval']),
                **modality_fields(item['trace']),
                **sample,
            }
            row.update({
                'event_path': trace_assets['trace']['path'],
                'event_bytes': trace_assets['trace']['bytes'],
                'event_url': trace['archive_url'],
                'event_crc32': trace_assets['trace']['crc32'],
                'raw_event_path': assets['raw_trace']['path'] if assets.get('raw_trace') else None,
                'raw_event_url': full['archive_url'],
            })
            demo_sizes.append(row['video_bytes'])
            for key in ('video', 'mouse', 'keyboard', 'timestamped', 'screenshots', 'dom', 'accessibility', 'sop',
                        'objective_ground_truth', 'synchronized', 'operator_note_available', 'human_explanation', 'cross_application'):
                if row[key] is True:
                    counts[key] += 1
                if row[key] is None:
                    counts[f'{key}_unknown'] += 1
            actions.update(row['action_types'])
            status[row['result']] += 1
            cameras.update(row['observed_programs'])
            recording_sets['task_ids'].add(row['task_id'])
            recording_sets['template_ids'].add(row['intent_template_id'])
            if row['gold_archive_member']:
                recording_sets['gold_task_ids'].add(row['task_id'])
            if row['objective_ground_truth']:
                recording_sets['tasks_with_deterministic_reference'].add(row['task_id'])
            yield row
    if distinct != set(paths['full']) or distinct != set(paths['trace']) or len(distinct) != len(validation):
        raise ValueError('Recording IDs diverge between validated release and Parquet')
    sizes = sorted(demo_sizes)
    matches = {kind: len(recordings) for kind, recordings in paths.items()}
    gold_checks = {kind: sum(paths['gold'][key][kind]['crc32'] == paths['full'][key][kind]['crc32']
                             for key in paths['gold']) for kind in ('video', 'trace', 'sop')}
    debug_checks = {kind: sum(paths['debug'][key][kind]['crc32'] == paths['full'][key][kind]['crc32']
                              for key in paths['debug']) for kind in ('video', 'trace', 'sop')}
    facts = {
        'demos': len(distinct),
        **{key: len(value) for key, value in recording_sets.items()},
        'demonstrators_matched': len(authors),
        'workbook_annotators_with_folder_links': workbook_count,
        'author_reported_annotators': 13,
        'archive_recording_counts': matches,
        'gold_crc_matches_full': gold_checks,
        'debug_crc_matches_full': debug_checks,
        'full_archive_bytes': full['archive_bytes'],
        'central_directory_bytes_retrieved': {name: load_json(args.index / f'{name}-index.json')['retrieved_bytes']
                                              for name in ('demos', 'debug_demos', 'demos_sop_and_trace_only', 'gold_demos', 'gold_demos_sop_and_trace_only')},
        'video_bytes_min': sizes[0],
        'video_bytes_middle': sizes[len(sizes) // 2],
        'video_bytes_max': sizes[-1],
        'video_bytes_total': sum(sizes),
        'counts': counts,
        'actions': actions,
        'programs': cameras,
        'difficulty': difficulties,
        'workbook_possibility': possibility,
        'result': status,
    }
    args.facts.write_text(json.dumps(facts, ensure_ascii=False, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parquet', type=Path, required=True)
    parser.add_argument('--index', type=Path, required=True)
    parser.add_argument('--annotator-workbook', type=Path, required=True)
    parser.add_argument('--asset-validation', type=Path, required=True)
    parser.add_argument('--drive-metadata', type=Path, required=True)
    parser.add_argument('--webarena', type=Path, required=True)
    parser.add_argument('--verified-samples', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--facts', type=Path, required=True)
    args = parser.parse_args()
    temporary = args.output.with_suffix('.tmp')
    with temporary.open('w') as destination:
        for row in normalized(args):
            destination.write(json.dumps(row, ensure_ascii=False) + '\n')
    temporary.replace(args.output)


if __name__ == '__main__':
    main()
