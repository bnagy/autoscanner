"""Command line entry point."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from autoscanner.corpus.artefact import build_artefact
from autoscanner.corpus.hypotactic import read_document
from autoscanner.corpus.labels import LabelInventory


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line interface.

    Args:
        argv: Arguments to parse, defaulting to the process arguments.

    Returns:
        The process exit status.
    """
    parser = argparse.ArgumentParser(
        prog='autoscanner',
        description='Build and inspect the gold corpus artefact.',
    )
    commands = parser.add_subparsers(dest='command', required=True)

    build = commands.add_parser('build-gold', help='build the per-verse gold artefact')
    build.add_argument('--source', type=Path, required=True, help='directory of author JSON files')
    build.add_argument('--out', type=Path, required=True, help='directory for the artefact')
    build.add_argument('--limit', type=int, default=None, help='read at most N author files')

    inventory = commands.add_parser(
        'label-inventory', help='count the meter labels the corpus uses'
    )
    inventory.add_argument('--source', type=Path, required=True)
    inventory.add_argument('--json', action='store_true', help='emit JSON instead of a table')

    args = parser.parse_args(argv)

    if args.command == 'build-gold':
        manifest = build_artefact(args.source, args.out, args.limit)
        counts = manifest.counts
        print(
            f"poems={counts['poems']} lines={counts['lines']} "
            f"words={counts['words']} syllables={counts['syllables']}"
        )
        print(f"artefact: {args.out / 'gold.jsonl'} sha256={manifest.artefact['sha256']}")
        return 0

    labels = LabelInventory()
    for path in sorted(args.source.glob('*.json')):
        document = read_document(path)
        for poem in document.poems:
            labels.add(poem.meter)
            for line in poem.lines:
                labels.add(line.meter)

    unmapped = labels.unmapped()
    if args.json:
        print(
            json.dumps(
                {
                    'normalised': dict(labels.normalised),
                    'raw': dict(labels.raw),
                    'unmapped': [{'label': label, 'count': count} for label, count in unmapped],
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return 0

    width = max((len(label) for label in labels.normalised), default=0)
    print(f"{'label':{width}s}  {'count':>7s}")
    for label, count in sorted(labels.normalised.items(), key=lambda item: (-item[1], item[0])):
        print(f'{label:{width}s}  {count:7d}')
    if unmapped:
        print('\nno description in docs/reference/meter-labels.md:')
        for label, count in unmapped:
            print(f'  {label} ({count})')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
