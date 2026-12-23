"""Command line entry point."""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from collections.abc import Iterator, Sequence
from pathlib import Path

from autoscanner.corpus.artefact import build_artefact
from autoscanner.corpus.hypotactic import read_document
from autoscanner.corpus.labels import LabelInventory
from autoscanner.corpus.lexicon import build_lexicon
from autoscanner.corpus.morphology import build_morphology
from autoscanner.counts import COUNTS_NAME, capitalised_forms, mine_counts, write_counts
from autoscanner.evaluate import CoverageReport, measure_coverage, measure_quantity
from autoscanner.mine import mine_syllable_rules, write_rules
from autoscanner.model import Line
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, detect, load_profile
from autoscanner.quantity import Lexicon, Morphology, load_position_rules
from autoscanner.syllabify import MAX_DIVISIONS, load_rules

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


def _iter_lines(
    artefact: Path,
    split: str,
    exclude: frozenset[tuple[str, str]],
) -> Iterator[Line]:
    """Yield the lines of an artefact one at a time.

    Mining reads the whole corpus, which is too large to hold in memory as model objects, so the
    reader streams it.

    Args:
        artefact: Directory holding ``gold.jsonl``.
        split: ``all``, ``training`` or ``held-out``.
        exclude: Author and work pairs to leave out.

    Yields:
        The lines the split and the exclusion leave.
    """
    held = _held_works() if split != 'all' else set()
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            key = (str(record['poem']['author']), str(record['poem']['work']))
            if key in exclude:
                continue
            if split == 'held-out' and key not in held:
                continue
            if split == 'training' and key in held:
                continue
            yield Line.from_dict(record['line'])


def _coverage(
    artefact: Path,
    orthography: Path,
    greek_orthography: Path,
    rules: Path,
    sample: int,
    medieval: bool,
    split: str,
) -> CoverageReport:
    """Measure the syllabifier's coverage of an artefact.

    Args:
        artefact: Directory holding ``gold.jsonl``.
        orthography: The profile to read Latin text in.
        greek_orthography: The profile to read Greek text in.
        rules: The syllable rules to divide with.
        sample: Read every Nth line, so that a quick run is reproducible.
        medieval: Whether to rewrite the text into a medieval spelling first.
        split: Which half of the transfer split to measure.

    Returns:
        The coverage report.
    """
    return measure_coverage(
        _read_lines(artefact, sample, split),
        _profiles(orthography, greek_orthography),
        load_rules(rules),
        medieval=medieval,
    )


def _profiles(latin: Path, greek: Path) -> OrthographyProfiles:
    """Load the two profiles a document is read through.

    Args:
        latin: The profile to read Latin text in.
        greek: The profile to read Greek text in.

    Returns:
        The profiles, with the choice between them.
    """
    return OrthographyProfiles(latin=load_profile(latin), greek=load_profile(greek))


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
        help='orthography profile for Latin text',
    )
    coverage.add_argument(
        '--greek-orthography',
        type=Path,
        default=KB_ROOT / 'orthography' / 'greek.toml',
        help='orthography profile for Greek text',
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
        help='orthography profile for Latin text',
    )
    mine.add_argument(
        '--greek-orthography',
        type=Path,
        default=KB_ROOT / 'orthography' / 'greek.toml',
        help='orthography profile for Greek text',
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

    lexicon = commands.add_parser('build-lexicon', help='build the quantity lexicon artefact')
    lexicon.add_argument('--index', type=Path, required=True, help='the wikt SQLite index')
    lexicon.add_argument('--out', type=Path, required=True, help='directory for the artefact')
    lexicon.add_argument(
        '--vocabulary', type=Path, default=None, help='file of keys to cover, one per line'
    )
    lexicon.add_argument(
        '--lewis-short',
        type=Path,
        default=None,
        help='the Perseus Lewis & Short XML, whose readings rank above the index',
    )

    quantities = commands.add_parser(
        'quantity-coverage', help='measure the lexicon against the lengths gold determines'
    )
    quantities.add_argument('--artefact', type=Path, required=True, help='built artefact directory')
    quantities.add_argument(
        '--lexicon', type=Path, required=True, help='lexicon artefact, or the directory holding it'
    )
    quantities.add_argument(
        '--orthography',
        type=Path,
        default=KB_ROOT / 'orthography' / 'classical.toml',
        help='orthography profile for Latin text',
    )
    quantities.add_argument(
        '--greek-orthography',
        type=Path,
        default=KB_ROOT / 'orthography' / 'greek.toml',
        help='orthography profile for Greek text',
    )
    quantities.add_argument(
        '--position',
        type=Path,
        default=KB_ROOT / 'quantity' / 'position.toml',
        help='the position rules',
    )
    quantities.add_argument('--sample', type=int, default=1, help='read every Nth line')
    quantities.add_argument(
        '--split',
        choices=('all', 'training', 'held-out'),
        default='all',
        help='which half of the transfer split to measure',
    )
    quantities.add_argument(
        '--morphology',
        type=Path,
        default=None,
        help='morphology artefact to fall back on where the dictionaries are silent',
    )
    quantities.add_argument(
        '--macron-ablation', action='store_true', help='strip macra from the text first'
    )
    quantities.add_argument('--json', action='store_true', help='emit JSON instead of a table')

    derived = commands.add_parser(
        'build-morphology', help='derive readings for the forms the dictionaries leave silent'
    )
    derived.add_argument('--index', type=Path, required=True, help='the wikt SQLite index')
    derived.add_argument(
        '--lexicon', type=Path, required=True, help='lexicon artefact, or the directory holding it'
    )
    derived.add_argument(
        '--endings',
        type=Path,
        default=KB_ROOT / 'quantity' / 'endings.toml',
        help='the ending table',
    )
    derived.add_argument(
        '--vocabulary', type=Path, default=None, help='file of keys to cover, one per line'
    )
    derived.add_argument('--out', type=Path, required=True, help='directory for the artefact')

    counted = commands.add_parser(
        'mine-scan-counts',
        help='record the syllable count of forms whose letters leave it open',
    )
    counted.add_argument('--artefact', type=Path, required=True, help='built artefact directory')
    counted.add_argument('--out', type=Path, required=True, help='directory for the artefact')
    counted.add_argument(
        '--split',
        choices=('all', 'training', 'held-out'),
        default='all',
        help='which half of the transfer split to mine, every line by default',
    )
    counted.add_argument(
        '--exclude', default=None, help='a work to leave out, written Author/Work'
    )
    counted.add_argument(
        '--minimum-tokens', type=int, default=20, help='how often a form must appear to be recorded'
    )
    counted.add_argument(
        '--share', type=float, default=0.95, help='how much of a form one count must account for'
    )
    counted.add_argument('--limit', type=int, default=1000, help='how many forms to keep')
    counted.add_argument(
        '--names',
        action='store_true',
        help='mine only the forms the lexicon calls names, which the thresholds otherwise exclude',
    )
    counted.add_argument(
        '--lexicon', type=Path, default=None, help='lexicon artefact, which --names reads'
    )
    counted.add_argument(
        '--greek-names',
        action='store_true',
        help='mine the Greek names alone, whether or not their letters leave the count open',
    )

    args = parser.parse_args(argv)

    if args.command == 'build-morphology':
        vocabulary = None
        if args.vocabulary is not None:
            vocabulary = [
                line.strip()
                for line in args.vocabulary.read_text(encoding='utf-8').splitlines()
                if line.strip()
            ]
        lexical = args.lexicon / 'lexicon.jsonl' if args.lexicon.is_dir() else args.lexicon
        derived_manifest = build_morphology(
            args.index, lexical, args.endings, args.out, vocabulary
        )
        print(
            f'keys={derived_manifest.entries} readings={derived_manifest.readings} '
            f'strata={dict(sorted(derived_manifest.strata.items()))}'
        )
        name = args.out / "morphology.jsonl"
        print(f'artefact: {name} sha256={derived_manifest.artefact_sha256}')
        return 0

    if args.command == 'mine-scan-counts':
        exclude: frozenset[tuple[str, str]] = frozenset()
        if args.exclude:
            author, _, work = str(args.exclude).partition('/')
            exclude = frozenset({(author, work)})
        allowed: frozenset[str] | None = None
        if args.names:
            if args.lexicon is None:
                print('--names needs --lexicon', file=sys.stderr)
                return 2
            source = args.lexicon / 'lexicon.jsonl' if args.lexicon.is_dir() else args.lexicon
            allowed = frozenset(
                key
                for key, readings in Lexicon.load(source).entries.items()
                if any(
                    r.pos in ('name', 'proper') or 'name' in r.tags or r.lemma[:1].isupper()
                    for r in readings
                )
            ) | capitalised_forms(
                _iter_lines(args.artefact, args.split, exclude),
                _profiles(
                    KB_ROOT / 'orthography' / 'classical.toml',
                    KB_ROOT / 'orthography' / 'greek.toml',
                ),
            )
        mined_counts = mine_counts(
            _iter_lines(args.artefact, args.split, exclude),
            _profiles(
                KB_ROOT / 'orthography' / 'classical.toml',
                KB_ROOT / 'orthography' / 'greek.toml',
            ),
            minimum_tokens=args.minimum_tokens,
            share=args.share,
            limit=args.limit,
            allowed=allowed,
            greek_only=args.greek_names,
        )
        origin = f'the {args.split} half of {args.artefact}, excluding {args.exclude or "nothing"}'
        count_manifest = write_counts(mined_counts, args.out, origin)
        print(
            f'hard_forms={mined_counts.forms} hard_tokens={mined_counts.tokens} '
            f'kept={len(mined_counts.counts)} kept_tokens={mined_counts.kept_tokens}'
        )
        print(
            f'artefact: {args.out / COUNTS_NAME} '
            f'sha256={count_manifest["artefact"]["sha256"]}'
        )
        return 0

    if args.command == 'build-lexicon':
        vocabulary = None
        if args.vocabulary is not None:
            vocabulary = [
                line.strip()
                for line in args.vocabulary.read_text(encoding='utf-8').splitlines()
                if line.strip()
            ]
        lexicon_manifest = build_lexicon(args.index, args.out, vocabulary, args.lewis_short)
        name = args.out / 'lexicon.jsonl'
        print(
            f'keys={lexicon_manifest.entries} readings={lexicon_manifest.readings} '
            f'bytes={lexicon_manifest.artefact_bytes}'
        )
        print(f'artefact: {name} sha256={lexicon_manifest.artefact_sha256}')
        return 0

    if args.command == 'quantity-coverage':
        source = args.lexicon / 'lexicon.jsonl' if args.lexicon.is_dir() else args.lexicon
        quantities_report = measure_quantity(
            _read_lines(args.artefact, args.sample, args.split),
            _profiles(args.orthography, args.greek_orthography),
            Lexicon.load(source),
            load_position_rules(args.position),
            ablate=args.macron_ablation,
            morphology=None if args.morphology is None else Morphology.load(args.morphology),
        )
        if args.json:
            print(json.dumps(quantities_report.as_dict(), indent=2, sort_keys=True))
            return 0
        found = quantities_report
        print(
            f'words={found.words} types={found.types} hit={found.hit_rate:.4%} '
            f'type_hit={found.type_hit_rate:.4%}'
        )
        print(
            f'determinable={found.determinable} correct={found.correct} '
            f'wrong={found.wrong} silent={found.silent} divided={found.divided}'
        )
        print(f'accuracy={found.accuracy:.4%} ambiguity={found.ambiguity_rate:.4%}')
        return 0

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
            _profiles(args.orthography, args.greek_orthography),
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
            f'ligatures={description.ligatures} foreign_words={description.foreign_words} '
            f'greek_words={description.greek_words}'
        )
        print('digraphs: ' + ', '.join(f'{pair}={count}' for pair, count in description.digraphs))
        print(
            'outside the alphabet: '
            + ', '.join(f'{char!r}={count}' for char, count in description.outside_alphabet)
        )
        return 0

    if args.command == 'coverage':
        report = _coverage(
            args.artefact,
            args.orthography,
            args.greek_orthography,
            args.rules,
            args.sample,
            args.medieval,
            args.split,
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
        for name, stratum in (('latin', report.latin), ('greek', report.greek)):
            print(
                f'  {name}: words={stratum.words} coverage={stratum.coverage:.4%} '
                f'top1={stratum.top1_rate:.4%}'
            )
        print('skipped: ' + ', '.join(f'{name}={count}' for name, count in report.skipped))
        print(f'bounded at {MAX_DIVISIONS} divisions: {report.bounded} words measured')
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
