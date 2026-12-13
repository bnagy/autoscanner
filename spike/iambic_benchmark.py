r"""Scan the corpus's iambic lines with the shape their metre needs, and report each author.

The iambic strophe driver is written for one work and one stanza, and this is the wider question:
given the rules as they stand, how do the corpus's iambic lines scan? The labels are the corpus's,
which counts feet, while `knowledge/meters/latin.toml` counts metra, so a line the corpus calls
`ia4` is the shape this repository calls `ia2`. `ia3` is three lines of Seneca's *Medea* that sit
among his dimeters and are read the same way.

Nothing here reads pedecerto: its scansions of the iambic poets are not the same kind of evidence as
its hexameters, and the first question is whether the rules reproduce gold at all.

    /Users/ben/venv/py314/bin/python spike/iambic_benchmark.py

The table is per author. Comedy is left out: Plautus and Terence license iambic shortening, hiatus
and resolutions in every foot, and none of those is modelled yet, so scanning them measures the
absence of a feature rather than the rules.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import TextIO

import audit
import hexameter
import meter
import scan_aeneid as sa
import shapes

from autoscanner import prices
from autoscanner.marks import marks_of
from autoscanner.model import Line
from autoscanner.oracles import agree

#: The corpus's labels this reads, with the shape each is scanned in. The corpus counts feet and the
#: shape file counts metra, so its `ia4` is `ia2` here and its `ia6` is a whole senarius.
SHAPES: dict[str, str] = {
    'ia3': 'ia2',
    'ia4': 'ia2',
    'ia6': 'senarius',
    'ia6g': 'senarius',
}

#: The labels read unless the caller names others, which are the stichic dimeters.
DEFAULT: tuple[str, ...] = ('ia3', 'ia4')

#: The comic poets, left out until iambic shortening, hiatus and resolutions everywhere are
#: modelled.
COMEDY: frozenset[str] = frozenset({'Plautus', 'Terence'})

#: How many positions each shape has before any resolution.
POSITIONS: dict[str, int] = {'ia3': 12, 'ia2': 8, 'senarius': 12}


@dataclass
class Tally:
    """What one author's lines measured."""

    lines: int = 0
    ok: int = 0
    agree: int = 0
    strict: int = 0
    length: int = 0
    resolved: int = 0
    resolved_agree: int = 0
    meters: Counter[str] = field(default_factory=Counter)
    notes: Counter[str] = field(default_factory=Counter)

    def add(self, status: str, ours: str, theirs: str, resolved: bool, meter: str) -> None:
        """Record one line's outcome.

        Args:
            status: What the scan reported for the line.
            ours: The weights the scan chose.
            theirs: The weights gold gives.
            resolved: Whether the line needed more syllables than its positions.
            meter: The corpus's label for the line.
        """
        self.lines += 1
        self.ok += status == 'ok'
        self.agree += agree(ours, theirs)
        self.strict += agree(ours, theirs, anceps=False)
        self.length += len(ours) == len(theirs)
        self.resolved += resolved
        self.resolved_agree += resolved and agree(ours, theirs)
        if status != 'ok':
            self.notes[status] += 1
        self.meters[meter] += 1



def collect(
    artefact: Path, meters: tuple[str, ...]
) -> dict[tuple[str, str], list[Line]]:
    """Return the lines to read, grouped by the work they belong to.

    Args:
        artefact: The directory holding ``gold.jsonl``.
        meters: The corpus labels to keep.

    Returns:
        The works that hold lines of a wanted meter, each with those lines in corpus order.
    """
    works: dict[tuple[str, str], list[Line]] = defaultdict(list)
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            name = str(record['line'].get('meter') or '')
            if name not in meters:
                continue
            poem = record['poem']
            author = str(poem.get('author'))
            if author in COMEDY:
                continue
            key = (author, str(poem.get('work')))
            works[key].append(Line.from_dict(record['line']))
    return dict(works)


def scan(
    works: dict[tuple[str, str], list[Line]],
    scan_reader: hexameter.Reader,
    rerank: bool = False,
) -> dict[str, Tally]:
    """Read every work and hold the result to gold, by author.

    Args:
        works: The lines to read, grouped by author and work.
        scan_reader: The reader that turns a word into readings.
        rerank: Whether to keep the three cheapest parses and re-rank them afterwards, instead of
            paying what each reading's structures entail as the search runs.

    Returns:
        One tally per author.
    """
    totals: dict[str, Tally] = defaultdict(Tally)
    for (author, _work), lines in sorted(works.items()):
        for line in lines:
            shape = SHAPES[str(line.meter)]
            meter.build(name=shape)
            tokens = [
            sa.token_of(sa.input_text(word.text), scan_reader.profiles) for word in line.words
        ]
            if rerank:
                found = hexameter.scan_line(tokens, scan_reader, alternatives=3)
                if scan_reader.nuclei is not None:
                    found = audit.rerank(
                        found, tokens, scan_reader.nuclei, scan_reader.roles
                    )
            else:
                found = hexameter.scan_line(
                    tokens,
                    scan_reader,
                    alternatives=3,
                    boundary=audit.boundary(scan_reader.roles),
                )
            ours = marks_of([weight for option in found.options for weight in option.weights])
            theirs = sa.gold_marks(line)
            resolved = len(ours) > POSITIONS[shape]
            totals[author].add(str(found.status), ours, theirs, resolved, str(line.meter))
    return dict(totals)


def report(totals: dict[str, Tally], stream: TextIO) -> None:
    """Print one row per author, with the corpus totals beneath.

    Args:
        totals: What each author measured.
        stream: Where the report goes.
    """
    combined = Tally()
    header = (
        f'{"author":14} {"lines":>6} {"ok":>6} {"gold":>6} {"share":>7} '
        f'{"strict":>6} {"length":>7} {"resolved":>8} {"res ok":>7}'
    )
    print(header, file=stream)
    for author, tally in sorted(totals.items(), key=lambda item: -item[1].lines):
        share = tally.agree / tally.lines if tally.lines else 0.0
        res = tally.resolved_agree / tally.resolved if tally.resolved else 0.0
        print(
            f'{author:14} {tally.lines:6d} {tally.ok:6d} {tally.agree:6d} {share:7.2%}'
            f' {tally.strict:6d} {tally.length:7d} {tally.resolved:8d} {res:7.1%}',
            file=stream,
        )
        for name in ('lines', 'ok', 'agree', 'strict', 'length', 'resolved', 'resolved_agree'):
            setattr(combined, name, getattr(combined, name) + getattr(tally, name))
        combined.meters.update(tally.meters)
        combined.notes.update(tally.notes)
    share = combined.agree / combined.lines if combined.lines else 0.0
    res = combined.resolved_agree / combined.resolved if combined.resolved else 0.0
    print(
        f'{"all":14} {combined.lines:6d} {combined.ok:6d} {combined.agree:6d} {share:7.2%}'
        f' {combined.strict:6d} {combined.length:7d} {combined.resolved:8d} {res:7.1%}',
        file=stream,
    )
    meters = ', '.join(f'{name}: {n}' for name, n in combined.meters.most_common())
    print(f'  meters {meters}', file=stream)
    for author, tally in sorted(totals.items(), key=lambda item: -item[1].lines):
        if tally.notes:
            notes = ', '.join(f'{name}: {n}' for name, n in tally.notes.most_common())
            print(f'  {author}: {notes}', file=stream)


def main(argv: list[str] | None = None) -> int:
    """Read the iambic labels and print what the rules make of them.

    Args:
        argv: The command line, or None to read ``sys.argv``.

    Returns:
        The process exit status.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artefact', type=Path, default=Path('artefacts/gold'))
    parser.add_argument('--lexicon', type=Path, default=Path('artefacts/lexicon'))
    parser.add_argument(
        '--meter', action='append', default=None, help='a corpus meter label to read, repeatable'
    )
    parser.add_argument(
        '--rerank',
        action='store_true',
        help="keep the three cheapest parses and re-rank them, instead of pricing inline",
    )
    parser.add_argument(
        '--roles',
        type=Path,
        default=None,
        help='the roles artefact, which prices an i or u by the role the corpus gives it',
    )
    parser.add_argument(
        '--role-max',
        type=int,
        default=None,
        help='the ceiling a choice between the two roles of an i or u is charged against',
    )
    args = parser.parse_args(argv)
    if args.role_max is not None:
        prices.ROLE_MAX_COST = args.role_max

    meters = tuple(args.meter) if args.meter else DEFAULT
    meter.build(shapes.PROFILE)
    scan_reader, _ = sa.reader(
        sa.ReaderSettings(
            lexicon=args.lexicon,
            counts=Path('artefacts/counts-epodes'),
            clusters=Path('artefacts/clusters-corpus'),
            nuclei=Path('artefacts/nuclei-corpus'),
            roles=args.roles,
            quantities=Path('artefacts/quantities-corpus'),
            rules=True,
            corrections=True,
            entails=not args.rerank,
        )
    )
    report(scan(collect(args.artefact, meters), scan_reader, args.rerank), sys.stdout)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

