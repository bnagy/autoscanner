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
from corrections import CorrectedLexicon, Corrections
from divisions import Divisions, StatedDivisions
from finals import Finals, FinalsLexicon
from grammar import Cases, Informed
from lemma_final import LemmaFinalLexicon
from lexicon_rules import LexiconRules
from quantities import CENTRE, CHARGE, GATE, STEEPNESS, Curve, Quantities, Shape, StatedLexicon

from autoscanner import prices
from autoscanner.clitics import load_clitics
from autoscanner.counts import COUNTS_NAME, Counts
from autoscanner.marks import marks_of
from autoscanner.oracles import agree
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile
from autoscanner.quantity import Lexicon, load_position_rules
from autoscanner.syllabify import Clusters, load_rules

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


def reader(
    lexicon: Path,
    counts: Path | None,
    clusters: Path | None,
    nuclei: Path | None,
    finals: Path | None = None,
    quantities: Path | None = None,
    charge: int = CHARGE,
    gate: float = GATE,
    final: bool = True,
    shape: Shape = Shape.RAMP,
    centre: float = CENTRE,
    steepness: float = STEEPNESS,
    shifted: bool = False,
    cases: Cases | None = None,
    case_charge: int = 0,
    lemma_charge: int = 0,
    lemma_final_charge: int = 0,
) -> tuple[hexameter.Reader, Informed | None]:
    """Return the reader a run scans with, and the wrapper that reads the syntax, if any.

    Args:
        lexicon: The directory holding the quantity lexicon artefact.
        counts: The directory holding a counts artefact, or None to read without one.
        clusters: The directory holding a clusters artefact, or None.
        nuclei: The directory holding a nuclei artefact, or None.
        finals: The directory holding a final-syllable artefact, or None.
        quantities: The directory holding a quantity record, or None.
        charge: What a reading pays for contradicting a unanimous record of its syllables.
        gate: The minority share above which a quantity record is too mixed to price.
        final: Whether a word's last syllable is priced too.
        shape: Which curve turns a record into a charge, the ramp or the sigmoid.
        centre: Where the sigmoid's inflection sits.
        steepness: How sharply the sigmoid turns at its centre.
        shifted: Whether the sigmoid is read on the excess over even rather than on the share.
        cases: The length of a word's last vowel by what the syntax says the word is, or None.
        case_charge: What a reading pays for contradicting that table.
        lemma_charge: What a reading pays for stating a lemma the parse contradicts.
        lemma_final_charge: What a reading pays for making a lone lemma's final vowel long, or 0.

    Returns:
        The reader, with the corpus's clusters and nuclei where the run names them, and the wrapper
        that prices a reading against the syntax when one was asked for.
    """
    profiles = OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )
    entries = Counts.load(counts / COUNTS_NAME).entries if counts is not None else {}
    settled: object = LexiconRules(Lexicon.load(lexicon / 'lexicon.jsonl'))
    if lemma_final_charge:
        settled = LemmaFinalLexicon(settled, lemma_final_charge)
    if quantities is not None:
        curve = Curve(
            shape=shape,
            scale=charge,
            gate=gate,
            centre=centre,
            steepness=steepness,
            shifted=shifted,
        )
        settled = StatedLexicon(settled, Quantities.load(quantities), curve, final)
    known: object = CorrectedLexicon(
        settled,
        Corrections.load(KB_ROOT / 'quantity' / 'corrections.toml'),
    )
    if finals is not None:
        known = FinalsLexicon(known, Finals.load(finals))
    informed = None
    if cases is not None:
        informed = Informed(
            inner=known, cases=cases, charge=case_charge, lemma_charge=lemma_charge
        )
        known = informed
    scan_reader = hexameter.Reader(
        profiles,
        load_rules(KB_ROOT / 'syllabify' / 'latin.toml'),
        load_position_rules(KB_ROOT / 'quantity' / 'position.toml'),
        known,
        StatedDivisions(
            Counts(entries=entries),
            Divisions.load(KB_ROOT / 'syllabify' / 'divisions.toml'),
        ),
        load_clitics(KB_ROOT / 'clitics' / 'latin.toml'),
        sa.load_compressions(KB_ROOT / 'syllabify' / 'compressions.toml'),
        nuclei=hexameter.Nuclei.load(nuclei) if nuclei is not None else None,
        clusters=Clusters.load(clusters) if clusters is not None else None,
    )
    return scan_reader, informed

def measure(
    lines: list[tuple[str, object]],
    scan_reader: hexameter.Reader,
    out: Path,
    hints: list[dict[str, tuple[str, ...]]] | None = None,
    informed: Informed | None = None,
) -> Counter[str]:
    """Scan each line in the shape its place in the stanza calls for, and count the outcome.

    Args:
        lines: The verses, each with the book it belongs to.
        scan_reader: The reader that turns a word into readings.
        out: Where to write one record per line, for the gap report to read.
        hints: What the syntax said about each line's words, in the same order as *lines*.
        informed: The wrapper those hints are given to, or None.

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
        scan = hexameter.scan_line(tokens, scan_reader, alternatives=3)
        if scan_reader.nuclei is not None:
            scan = audit.rerank(scan, tokens, scan_reader.nuclei)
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
        help='artefacts a run is to ignore, comma separated: counts, clusters, nuclei, quantities',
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
    sa.STRIP_MACRA = not args.keep_macra
    meter.build(args.profile or shapes.PROFILE)
    cases = Cases.load(args.case) if args.case is not None else None
    scan_reader, informed = reader(
        args.lexicon,
        args.counts,
        args.clusters,
        args.nuclei,
        args.finals,
        args.quantities,
        args.quantities_charge,
        args.quantities_gate,
        not args.quantities_skip_final,
        args.quantities_shape,
        args.quantities_centre,
        args.quantities_steepness,
        args.quantities_shifted,
        cases,
        args.case_charge,
        args.lemma_charge,
        args.lemma_final_charge,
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
    counts = measure(lines, scan_reader, args.out, hints, informed)
    report(counts, sys.stdout)
    print(f'records: {args.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
