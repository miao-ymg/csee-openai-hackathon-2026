#!/usr/bin/env python3
"""Normalize the six rollout and two media files in Marble's public example repo."""

import argparse
import json
from pathlib import Path

REPO = 'https://github.com/marble-company/make-it-hackathon'
REVISION = '1958e83d4859937b826114b2de3d502962643e03'
RAW = f'https://raw.githubusercontent.com/marble-company/make-it-hackathon/{REVISION}'
WORKFLOWS = {
    'invoice-follow-up': ('demo-01', 'demo-02'),
    'purchase-routing': ('P-101', 'P-102', 'P-103', 'P-104'),
}


def load_json(from_path):
    return json.loads(from_path.read_bytes())


def normalized(root, media_probes, visual_check):
    for workflow, rollouts in WORKFLOWS.items():
        graph_path = f'data/{workflow}/workflow.json'
        graph = load_json(root / (graph_path.replace('/', '-') + '.raw'))
        for rollout in rollouts:
            event_path = f'data/{workflow}/rollouts/{rollout}.json'
            data = load_json(root / (event_path.replace('/', '-') + '.raw'))
            assert data['provenance'] == 'synthetic' and data['workflow_id'] == workflow and data['rollout_id'] == rollout
            events = data['events']
            actions = set(event['type'] for event in events)
            assert [event['t_ms'] for event in events] == sorted(event['t_ms'] for event in events)
            branch = 'Reminders' if rollout == 'demo-01' else 'Schedule follow-up'
            probe = media_probes.get(f'marble-{rollout[-2:]}') if data['recording'] else None
            video_path = f'data/{workflow}/{data["recording"]}' if data['recording'] else None
            size = (root / f'{rollout}.mp4.raw').stat().st_size if video_path else None
            check = visual_check.get(rollout, {})
            yield {
                'dataset': 'Marble examples',
                'configuration': workflow,
                'split': 'examples',
                'task_id': workflow,
                'recording_id': rollout,
                'actor': 'synthetic',
                'demonstrator_id': None,
                'application': 'Marble invoice demo' if video_path else 'Marble Purchase Desk',
                'os': None,
                'description': graph['title'],
                'category': 'browser',
                'subcategory': workflow,
                'difficulty': None,
                'cross_application': False,
                'video': bool(video_path),
                'mouse': 'click' in actions,
                'keyboard': 'type' in actions,
                'timestamped': True,
                'screenshots': False,
                'dom': False,
                'accessibility': False,
                'sop': False,
                'human_explanation': False,
                'objective_ground_truth': bool(data.get('expected_receipt')),
                'synchronized': check.get('synchronized'),
                'expected_outcome': data.get('expected_receipt'),
                'duration_seconds': probe['duration_seconds'] if probe else None,
                'trace_end_seconds': events[-1]['t_ms'] / 1000,
                'steps': len(events),
                'result': check.get('result', 'unlabeled'),
                'video_bytes': size,
                'video_path': video_path,
                'event_path': event_path,
                'video_url': f'{RAW}/{video_path}' if video_path else None,
                'event_url': f'{RAW}/{event_path}',
                'source_url': f'{REPO}/tree/{REVISION}/data/{workflow}',
                'workflow_graph_url': f'{RAW}/{graph_path}',
                'authentication_required': False,
                'environment_reproducibility': ('Video and illustrative graph only. No invoice app source in example repo.' if video_path
                                                else 'Local example app and four seeded cases shipped in the repo.'),
                'quality': 'Partial',
                'quality_basis': check.get('quality_basis', 'Authored synthetic rollout with event targets, route receipt and operator feedback. No rendered execution movie.'),
                'notes': f'Synthetic example. {branch} branch.' if video_path else 'Synthetic scenario. Operator feedback is authored fixture data.',
                'operator_feedback': data.get('operator_feedback'),
                'viewport': data['viewport'],
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source_cache', type=Path, help='Pinned files cached as flattened path names with .raw suffixes')
    parser.add_argument('output', type=Path)
    parser.add_argument('--media-probes', type=Path)
    parser.add_argument('--visual-check', type=Path)
    args = parser.parse_args()
    probes = load_json(args.media_probes) if args.media_probes else {}
    check = load_json(args.visual_check) if args.visual_check else {}
    rows = list(normalized(args.source_cache, probes, check))
    args.output.write_text(''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows))


if __name__ == '__main__':
    main()
