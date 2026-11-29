"""Command line entry point."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from autoscanner.corpus.artefact import build_artefact
from autoscanner.corpus.hypotactic import read_document
from autoscanner.corpus.labels import LabelInventory
from autoscanner.evaluate import CoverageReport, measure_coverage
from autoscanner.model import Line
from autoscanner.orthography import KB_ROOT, load_profile
from autoscanner.syllabify import load_rules


def _coverage(
    artefact: Path, orthography: Path, rules: Path, sample: int, medieval: bool
) -> CoverageReport:
    """Measure the syllabifier's coverage of an artefact.

    Args:
        artefact: Directory holding ``gold.jsonl``.
        orthography: The profile to read the text in.
        rules: The syllable rules to divide with.
        sample: Read every Nth line, so that a quick run is reproducible.
        medieval: Whether to rewrite the text into a medieval spelling first.

    Returns:
        The coverage report.
    """
    lines = []
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for index, raw in enumerate(handle):
            if sample > 1 and index % sample:
                continue
            lines.append(Line.from_dict(json.loads(raw)['line']))
    return measure_coverage(
        lines, load_profile(orthography), load_rules(rules), medieval=medieval
    )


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

    coverage = commands.add_parser(
        'coverage', help='measure how much of the gold division the syllabus accounts for'
    )
    coverage.add_argument('--artefact', type=Path, required=True, help='built artefact directory')
    coverage.add_argument(
        '--orthography',
        type=Path,
        default=KB_ROOT / 'orthography' / 'classical.toml',
        help='orthography profile',
    )
    coverage.add_argument(
        '--rules', type=Path, default=KB_ROOT / 'syllabify' / 'latin.toml', help='syllable rules'
    )
    coverage.add_argument('--sample', type=int, default=1, help='read every Nth line')
    coverage.add_argument(
        '--medieval', action='store_true', help='rewrite the text into a medieval spelling first'
    )
    coverage.add_argument('--json', action='store_true', help='emit JSON instead of a table')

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

    if args.command == 'coverage':
        report = _coverage(args.artefact, args.orthography, args.rules, args.sample, args.medieval)
        if args.json:
            print(json.dumps(report.as_dict(), indent=2, sort_keys=True))
            return 0
        print(
            f'words={report.words} coverage={report.coverage:.4%} '
            f'syllable_count={report.syllable_count_rate:.4%} top1={report.top1_rate:.4%}'
        )
        print('skipped: ' + ', '.join(f'{name}={count}' for name, count in report.skipped))
        print(
            'lattice sizes: '
            + ', '.join(f'{size}:{count}' for size, count in report.lattice_sizes[:8])
        )
        for surface, gold, got in report.examples:
            print(f'  miss {surface} gold={"|".join(gold)} got={"|".join(got)}')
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
