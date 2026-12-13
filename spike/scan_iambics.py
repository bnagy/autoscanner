r"""Scan a work written in iambic strophes against gold, taking the line shape from the stanza.

The strophe alternates a trimeter with a dimeter, and the corpus labels both lines with the
stanza's name rather than the line's own, so this reader chooses the shape by the line's place in
its poem: the first line of a pair is the trimeter, the second the dimeter. Nothing here reads
pedecerto, whose scansions of the iambic poets are not the same kind of evidence as its hexameters;
the first question is whether the scanner can reproduce gold at all.

Run it from the repository root with the project interpreter:

    /Users/ben/venv/py314/bin/python spike/scan_iambics.py --work Epodes \\
        --clusters artefacts/clusters-corpus --nuclei artefacts/nuclei-corpus
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import TextIO

import audit
import hexameter
import hints as grammar_hints
import meter
import scan_aeneid as sa
import shapes
from grammar import Cases, Informed
from quantities import CENTRE, CHARGE, GATE, STEEPNESS, Shape

from autoscanner import prices
from autoscanner.marks import marks_of
from autoscanner.oracles import agree

#: Which shape a line takes, by its index within the poem. The iambic strophe is a trimeter
#: followed by a dimeter, so an even index is the first line of the pair.
PARITY: dict[int, str] = {0: 'ia3', 1: 'ia2'}

#: The ways a run may state the strophe: the metron this project reads, or the foot menu Watson's
#: commentary gives, with the anapaest licensed in the first foot of every metron and the caesuras
#: priced.
SHAPES: dict[str, dict[int, str]] = {
    'metron': {0: 'ia3', 1: 'ia2'},
    'epode': {0: 'epode_ia3', 1: 'epode_ia2'},
}

#: How many positions each line shape has before any resolution.
POSITIONS: dict[str, int] = {'ia3': 12, 'ia2': 8, 'epode_ia3': 12, 'epode_ia2': 8}


def measure(
    lines: list[tuple[str, object]],
    scan_reader: hexameter.Reader,
    out: Path,
    hints: list[dict[str, tuple[str, ...]]] | None = None,
    informed: Informed | None = None,
    rerank: bool = False,
) -> Counter[str]:
    """Scan each line in the shape its place in the stanza calls for, and count the outcome.

    Args:
        lines: The verses, each with the book it belongs to.
        scan_reader: The reader that turns a word into readings.
        out: Where to write one record per line, for the gap report to read.
        hints: What the syntax said about each line's words, in the same order as *lines*.
        informed: The wrapper those hints are given to, or None.
        rerank: Whether to keep the three cheapest parses and re-rank them afterwards, instead of
            paying what each reading's structures entail as the search runs.

    Returns:
        The counters the report is printed from.
    """
    counts: Counter[str] = Counter()
    handle = out.open('w', encoding='utf-8')
    for position, (book, line) in enumerate(lines):
        counts['lines'] += 1
        if informed is not None and hints is not None:
            informed.hints = hints[position]
            scan_reader._cache.clear()
        name = PARITY[line.index % 2]
        meter.build(name=name)
        tokens = [
            sa.token_of(sa.input_text(word.text), scan_reader.profiles) for word in line.words
        ]
        if rerank:
            scan = hexameter.scan_line(tokens, scan_reader, alternatives=3)
            if scan_reader.nuclei is not None:
                scan = audit.rerank(scan, tokens, scan_reader.nuclei, scan_reader.roles)
        else:
            # The next two parses change no figure, but the gap report shows them beside the chosen
            # one, which is how a line that misses gold says what the scanner preferred to it.
            scan = hexameter.scan_line(
                tokens,
                scan_reader,
                alternatives=3,
                boundary=audit.boundary(scan_reader.roles),
            )
        counts[f'status:{scan.status}'] += 1
        ours = marks_of([weight for option in scan.options for weight in option.weights])
        theirs = sa.gold_marks(line)
        counts['sequence_agree'] += agree(ours, theirs)
        counts['sequence_strict'] += agree(ours, theirs, anceps=False)
        counts['sequence_same_length'] += len(ours) == len(theirs)
        if len(ours) > POSITIONS[name]:
            counts['resolved'] += 1
            counts['resolved_agree'] += agree(ours, theirs)
        record = sa._record(book, line, scan, tokens, None)
        print(json.dumps(record, ensure_ascii=False), file=handle)
    handle.close()
    return counts


def report(counts: Counter[str], stream: TextIO) -> None:
    """Print what the run measured.

    Args:
        counts: The counters :func:`measure` returned.
        stream: Where the report goes.
    """
    lines = counts['lines'] or 1
    print(f'lines {counts["lines"]}', file=stream)
    for status in ('ok', 'hypermetric', 'partial', 'unscannable'):
        found = counts[f'status:{status}']
        print(f'  {status:<12} {found:6d}  {found / lines:8.4%}', file=stream)
    for label, key in (
        ('line ~ gold', 'sequence_agree'),
        ('line = gold', 'sequence_strict'),
        ('line = gold length', 'sequence_same_length'),
    ):
        print(f'  {label:<22} {counts[key]:6d}  {counts[key] / lines:8.4%}', file=stream)
    resolved = counts['resolved'] or 1
    share = counts['resolved_agree'] / resolved
    print(f'  resolved lines {counts["resolved"]:6d}  agree {share:8.4%}', file=stream)


def main(argv: list[str] | None = None) -> int:
    """Scan one work against gold and print the counters.

    Args:
        argv: The command line, or None to read ``sys.argv``.

    Returns:
        The process exit status.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artefact', type=Path, default=Path('artefacts/gold'))
    parser.add_argument('--lexicon', type=Path, default=Path('artefacts/lexicon'))
    parser.add_argument('--counts', type=Path, default=None)
    parser.add_argument('--clusters', type=Path, default=None)
    parser.add_argument('--nuclei', type=Path, default=None)
    parser.add_argument('--roles', type=Path, default=None)
    parser.add_argument('--finals', type=Path, default=None)
    parser.add_argument('--quantities', type=Path, default=None)
    parser.add_argument(
        '--quantities-charge',
        type=float,
        default=CHARGE,
        help='what a reading pays for contradicting a unanimous quantity record',
    )
    parser.add_argument(
        '--quantities-gate',
        type=float,
        default=GATE,
        help='the minority share above which a ramp prices nothing',
    )
    parser.add_argument(
        '--quantities-shape',
        type=Shape,
        choices=list(Shape),
        default=Shape.RAMP,
        help='the curve that turns a quantity record into a charge',
    )
    parser.add_argument(
        '--quantities-centre',
        type=float,
        default=CENTRE,
        help='where the sigmoid inflection sits, as a share of the better-supported weight',
    )
    parser.add_argument(
        '--quantities-steepness',
        type=float,
        default=STEEPNESS,
        help='how sharply the sigmoid turns at its centre',
    )
    parser.add_argument(
        '--quantities-shifted',
        action='store_true',
        help='read the sigmoid on the excess over even, so it starts at a ratio of two to one',
    )
    parser.add_argument(
        '--quantities-skip-final',
        action='store_true',
        help="leave each word's last syllable unpriced, where position and anceps decide",
    )
    parser.add_argument(
        '--rerank',
        action='store_true',
        help="keep the three cheapest parses and re-rank them, instead of pricing inline",
    )
    parser.add_argument(
        '--nucleus-max',
        type=int,
        default=None,
        help='the ceiling a joined vowel pair is charged against',
    )
    parser.add_argument(
        '--nucleus-exponent',
        type=float,
        default=None,
        help='how sharply the price of joining a pair rises as its record falls from unanimous',
    )
    parser.add_argument(
        '--macron-join',
        type=int,
        default=None,
        help='what a printed macron adds to the price of joining the pair',
    )
    parser.add_argument(
        '--role-max',
        type=int,
        default=None,
        help='the ceiling a choice between the two roles of an i or u is charged against',
    )
    parser.add_argument(
        '--case',
        type=Path,
        default=None,
        help='the length of a last vowel by the features the syntax gives the word',
    )
    parser.add_argument(
        '--case-charge',
        type=int,
        default=0,
        help='what a reading pays for contradicting that table',
    )
    parser.add_argument(
        '--lemma-charge',
        type=int,
        default=0,
        help='what a reading pays for stating a lemma the parse contradicts',
    )
    parser.add_argument(
        '--lemma-final-charge',
        type=int,
        default=1,
        help="what a reading pays for making a lone lemma's final vowel long, 0 to charge nothing",
    )
    parser.add_argument(
        '--keep-macra',
        action='store_true',
        help='read the corpus with its macra, which no text scanned in earnest will have',
    )
    parser.add_argument('--author', default='Horace')
    parser.add_argument('--work', default='Epodes')
    parser.add_argument('--meter', default='iambic_strophe')
    parser.add_argument(
        '--shape',
        choices=sorted(SHAPES),
        default='epode',
        help='how the strophe is stated: the foot menu of Watson, or the metron this project read',
    )
    parser.add_argument('--limit', type=int, default=0)
    parser.add_argument('--out', type=Path, default=Path('artefacts/epodes-scan.jsonl'))
    parser.add_argument('--profile', type=Path, default=None)
    parser.add_argument(
        '--without',
        default='',
        help=(
            'artefacts a run is to ignore, comma separated: counts, clusters, nuclei, roles, '
            'quantities'
        ),
    )
    args = parser.parse_args(argv)
    PARITY.clear()
    PARITY.update(SHAPES[args.shape])

    # Every artefact was built to be read, so a run reads the standard ones and an ablation
    # has to ask for its absence.
    skipped = {name.strip() for name in args.without.split(',') if name.strip()}
    defaults = {
        'counts': Path('artefacts') / f'counts-{sa.slug(args.work)}',
        'clusters': Path('artefacts/clusters-corpus'),
        'nuclei': Path('artefacts/nuclei-corpus'),
        'quantities': Path('artefacts/quantities-corpus'),
    }
    for name, directory in defaults.items():
        if name in skipped:
            setattr(args, name, None)
        elif getattr(args, name) is None and directory.exists():
            setattr(args, name, directory)

    if args.nucleus_max is not None:
        prices.NUCLEUS_MAX_COST = args.nucleus_max
    if args.nucleus_exponent is not None:
        prices.NUCLEUS_EXPONENT = args.nucleus_exponent
    if args.macron_join is not None:
        prices.MACRON_JOIN_COST = args.macron_join
    if args.role_max is not None:
        prices.ROLE_MAX_COST = args.role_max
    sa.STRIP_MACRA = not args.keep_macra
    meter.build(args.profile or shapes.PROFILE)
    cases = Cases.load(args.case) if args.case is not None else None
    scan_reader, informed = sa.reader(
        sa.ReaderSettings(
            lexicon=args.lexicon,
            counts=args.counts,
            clusters=args.clusters,
            nuclei=args.nuclei,
            roles=args.roles,
            finals=args.finals,
            quantities=args.quantities,
            charge=args.quantities_charge,
            gate=args.quantities_gate,
            final=not args.quantities_skip_final,
            shape=args.quantities_shape,
            centre=args.quantities_centre,
            steepness=args.quantities_steepness,
            shifted=args.quantities_shifted,
            rules=True,
            corrections=True,
            cases=cases,
            case_charge=args.case_charge,
            lemma_charge=args.lemma_charge,
            lemma_final_charge=args.lemma_final_charge,
            entails=not args.rerank,
        )
    )
    every = sa.read_lines(args.artefact, 0, None, args.author, args.work)
    told = (
        grammar_hints.hints_by_line(grammar_hints.CACHE, args.artefact, args.author, args.work)
        if informed is not None
        else None
    )
    lines = [(book, line) for book, line in every if line.meter == args.meter]
    hints = None
    if told is not None:
        hints = [
            h for h, (_, line) in zip(told, every, strict=True) if line.meter == args.meter
        ]
    if args.limit:
        lines = lines[: args.limit]
        hints = None if hints is None else hints[: args.limit]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    counts = measure(lines, scan_reader, args.out, hints, informed, args.rerank)
    report(counts, sys.stdout)
    print(f'records: {args.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
