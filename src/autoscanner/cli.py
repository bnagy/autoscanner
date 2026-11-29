"""Command line entry point."""

from __future__ import annotations

import argparse
import json
import tomllib
from collections.abc import Sequence
from pathlib import Path

from autoscanner.corpus.artefact import build_artefact
from autoscanner.corpus.hypotactic import read_document
from autoscanner.corpus.labels import LabelInventory
from autoscanner.evaluate import CoverageReport, measure_coverage
from autoscanner.mine import mine_syllable_rules, write_rules
from autoscanner.model import Line
from autoscanner.orthography import KB_ROOT, detect, load_profile
from autoscanner.syllabify import load_rules

#: The pre-registered transfer split, which names the works held out of training.
TRANSFER_SPLIT = KB_ROOT.parent / 'splits' / 'transfer.toml'


def _held_works() -> set[tuple[str, str]]:
    """Return the works withheld by the transfer split.

    Returns:
        The author and work pairs the split holds out.
    """
    data = tomllib.loads(TRANSFER_SPLIT.read_text(encoding='utf-8'))
    return {(str(work[0]), str(work[1])) for work in data['works']}


def _read_lines(artefact: Path, sample: int, split: str) -> list[Line]:
    """Read an artefact, keeping the lines the requested split asks for.

    Args:
        artefact: Directory holding ``gold.jsonl``.
        sample: Read every Nth line, so that a quick run is reproducible.
        split: ``all``, ``training`` or ``held-out``.

    Returns:
        The lines, in artefact order.
    """
    held = _held_works() if split != 'all' else set()
    lines: list[Line] = []
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for index, raw in enumerate(handle):
            if sample > 1 and index % sample:
                continue
            record = json.loads(raw)
            key = (str(record['poem']['author']), str(record['poem']['work']))
            if split == 'held-out' and key not in held:
                continue
            if split == 'training' and key in held:
                continue
            lines.append(Line.from_dict(record['line']))
    return lines


def _coverage(
    artefact: Path, orthography: Path, rules: Path, sample: int, medieval: bool, split: str
) -> CoverageReport:
    """Measure the syllabifier's coverage of an artefact.

    Args:
        artefact: Directory holding ``gold.jsonl``.
        orthography: The profile to read the text in.
        rules: The syllable rules to divide with.
        sample: Read every Nth line, so that a quick run is reproducible.
        medieval: Whether to rewrite the text into a medieval spelling first.
        split: Which half of the transfer split to measure.

    Returns:
        The coverage report.
    """
    return measure_coverage(
        _read_lines(artefact, sample, split),
        load_profile(orthography),
        load_rules(rules),
        medieval=medieval,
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
    coverage.add_argument(
        '--split',
        choices=('all', 'training', 'held-out'),
        default='all',
        help='measure the whole corpus, or one half of the transfer split',
    )

    mine = commands.add_parser(
        'mine-syllable-rules', help='count the syllable rules over part of the corpus'
    )
    mine.add_argument('--artefact', type=Path, required=True, help='built artefact directory')
    mine.add_argument('--out', type=Path, required=True, help='file to write the rules to')
    mine.add_argument(
        '--orthography',
        type=Path,
        default=KB_ROOT / 'orthography' / 'classical.toml',
        help='orthography profile',
    )
    mine.add_argument(
        '--split',
        choices=('all', 'training', 'held-out'),
        default='training',
        help='which half of the transfer split to mine, training by default',
    )
    mine.add_argument('--sample', type=int, default=1, help='read every Nth line')

    describe = commands.add_parser(
        'orthography-report', help='describe how a text spells what the analyser reads'
    )
    describe.add_argument('--artefact', type=Path, required=True, help='built artefact directory')
    describe.add_argument('--sample', type=int, default=1, help='read every Nth line')
    describe.add_argument('--json', action='store_true', help='emit JSON instead of a table')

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

    if args.command == 'mine-syllable-rules':
        mined = mine_syllable_rules(
            _read_lines(args.artefact, args.sample, args.split),
            load_profile(args.orthography),
        )
        origin = f'the {args.split} half of the transfer split, {args.artefact}'
        path = write_rules(mined, args.out, origin)
        print(
            f'clusters={len(mined.clusters)} onsets={len(mined.onsets)} words={mined.sounds}'
        )
        print(f'rules: {path}')
        return 0

    if args.command == 'orthography-report':
        texts = [
            word.text
            for line in _read_lines(args.artefact, args.sample, 'all')
            for word in line.words
        ]
        description = detect(texts)
        if args.json:
            print(json.dumps(description.as_dict(), indent=2, sort_keys=True))
            return 0
        print(
            f'words={description.words} macra_words={description.macra_words} '
            f'consonants_written_u={description.consonants_written_u} '
            f'consonants_written_i={description.consonants_written_i} '
            f'vowels_written_u={description.vowels_written_u} '
            f'vowels_written_i={description.vowels_written_i} '
            f'ligatures={description.ligatures} foreign_words={description.foreign_words}'
        )
        print('digraphs: ' + ', '.join(f'{pair}={count}' for pair, count in description.digraphs))
        print(
            'outside the alphabet: '
            + ', '.join(f'{char!r}={count}' for char, count in description.outside_alphabet)
        )
        return 0

    if args.command == 'coverage':
        report = _coverage(
            args.artefact, args.orthography, args.rules, args.sample, args.medieval, args.split
        )
        if args.json:
            print(json.dumps(report.as_dict(), indent=2, sort_keys=True))
            return 0
        print(
            f'words={report.words} coverage={report.coverage:.4%} '
            f'syllable_count={report.syllable_count_rate:.4%} '
            f'syllable_count_top1={report.syllable_count_top1_rate:.4%} '
            f'top1={report.top1_rate:.4%}'
        )
        print('  syllable_count is the lattice containing gold\'s count; '
              'syllable_count_top1 is the cheapest candidate having it')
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
