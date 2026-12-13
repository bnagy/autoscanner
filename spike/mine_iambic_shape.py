r"""Infer the iambic metron and its resolution rule from the corpus's own senarii.

The shape file states a meter as data, and this is how the data is read out of a corpus rather than
guessed: every line the corpus labels for the meter, laid over twelve positions, with the cheapest
alignment of its syllables to those positions chosen line by line. What is left is the corpus's
practice — which positions admit either weight, which demand a long, where two short syllables fill
one position, and how often a line refuses the model altogether.

The base pattern is the iambic trimeter as the handbooks state it, three metra of `x S w S`, and it
is deliberately permissive at the points the meter is known to be: the odd positions and the last.
Everything else is what the alignment is asked to justify.

    /Users/ben/venv/py314/bin/python spike/mine_iambic_shape.py

The exceptions are printed with the line they belong to, so that a rule the corpus breaks can be
read as the rule plus its licence rather than as an average.
"""

from __future__ import annotations

import argparse
import collections
import json
from itertools import combinations
from pathlib import Path

import scan_aeneid as sa

from autoscanner.model import Line

#: The label read as iambic senarii by default: Seneca's, which is the regular kind.
LABELS: tuple[str, ...] = ('ia6g',)

#: The twelve positions of the trimeter, as the handbooks state them: three metra of `x S w S`.
#: `x` and `Z` admit either weight, `S` wants a long, `w` a short.
BASE: tuple[str, ...] = ('x', 'S', 'w', 'S', 'x', 'S', 'w', 'S', 'x', 'S', 'w', 'Z')

#: What each position costs when one syllable fills it against its stated weight. The two are
#: symmetric on purpose: which positions take a resolution is the question this read is meant to
#: answer, so nothing here may prefer one of them.
STRAIN: dict[str, dict[str, int]] = {
    'S': {'S': 0, 'w': 1},
    'w': {'S': 1, 'w': 0},
    'x': {'S': 0, 'w': 0},
    'Z': {'S': 0, 'w': 0},
}

#: What a position costs when two syllables fill it: nothing for two shorts, which is the ordinary
#: resolution, and one for a pair that carries a heavy syllable in it, which is a licence.
PAIR: dict[str, int] = {'S': 0, 'w': 0, 'x': 0, 'Z': 0}



def cost_of(filled: list[tuple[str, ...]]) -> int:
    """Return what a layout strains the stated pattern by.

    Args:
        filled: One entry per position, holding the weights of the syllable or syllables in it.

    Returns:
        The total strain, where a position filled as its stated weight costs nothing.
    """
    total = 0
    for stated, here in zip(BASE, filled, strict=True):
        if len(here) == 1:
            total += STRAIN[stated][here[0]]
        else:
            total += PAIR[stated] + (0 if set(here) == {'w'} else 1)
    return total


def align(weights: str) -> tuple[tuple[tuple[str, ...], ...], int] | None:
    """Return the cheapest way of laying a weight sequence over the twelve positions.

    This and `infer.groupings` enumerate the same layouts, but they stay two functions until the
    infer PR: this one fits a fixed twelve-position template and caps how many of its positions may
    resolve, while the inference searches the position count as well, so one walk would have to
    carry both rules before either is measured against them.

    Args:
        weights: The line's weights, as ``S`` and ``w``, with elided syllables already dropped.

    Returns:
        The syllables each position holds, and the strain of the layout, or None when the line has
        too few syllables for twelve positions or too many to be a senarius at all.
    """
    extra = len(weights) - len(BASE)
    if extra < 0 or extra > 6:
        return None
    best: tuple[tuple[tuple[str, ...], ...], int] | None = None
    for widened in combinations(range(len(BASE)), extra):
        filled = []
        index = 0
        for position in range(len(BASE)):
            size = 2 if position in widened else 1
            filled.append(tuple(weights[index : index + size]))
            index += size
        strain = cost_of(filled)
        if best is None or strain < best[1]:
            best = (tuple(filled), strain)
    return best


def read(path: Path, label: str, author: str | None = None) -> list[Line]:
    """Return the corpus lines carrying one meter label.

    Args:
        path: The directory holding ``gold.jsonl``.
        label: The corpus's name for the meter.
        author: One author to keep, or None for every author.

    Returns:
        The lines, in corpus order.
    """
    out = []
    with (path / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            if str(record['line'].get('meter') or '') != label:
                continue
            if author is not None and str(record['poem'].get('author')) != author:
                continue
            out.append(Line.from_dict(record['line']))
    return out



def main(argv: list[str] | None = None) -> int:
    """Read the corpus's senarii, lay them over the positions, and print what it practises.

    Args:
        argv: The command line, or None to read ``sys.argv``.

    Returns:
        The process exit status.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artefact', type=Path, default=Path('artefacts/gold'))
    parser.add_argument(
        '--label', action='append', default=None, help='a meter label to read, repeatable'
    )
    parser.add_argument('--author', default=None, help='one author to read')
    parser.add_argument('--example', type=int, default=6, help='how many exceptions to print')
    args = parser.parse_args(argv)
    labels = tuple(args.label) if args.label else LABELS

    weights: collections.Counter[str] = collections.Counter()
    place: list[collections.Counter[str]] = [collections.Counter() for _ in BASE]
    widest: list[collections.Counter[int]] = [collections.Counter() for _ in BASE]
    strains: collections.Counter[int] = collections.Counter()
    exceptions: list[tuple[str, str, tuple[tuple[str, ...], ...]]] = []
    short = 0
    long_ = 0
    aligned = 0
    for label in labels:
        for line in read(args.artefact, label, args.author):
            marks = sa.gold_marks(line)
            weights[marks] += 1
            found = align(marks)
            if found is None:
                if len(marks) < len(BASE):
                    short += 1
                else:
                    long_ += 1
                continue
            filled, strain = found
            aligned += 1
            strains[strain] += 1
            for position, here in enumerate(filled):
                if len(here) == 2:
                    place[position]['ww' if set(here) == {'w'} else 'other'] += 1
                else:
                    place[position][here[0]] += 1
                widest[position][len(here)] += 1
            if strain and len(exceptions) < args.example * 40:
                exceptions.append((label, marks, filled))

    total = sum(strains.values()) + short + long_
    print(f'lines {total}  laid over twelve positions {aligned}  too few syllables {short}'
          f'  too many {long_}')
    print()
    print('  pos  stated    long   short  pair ww  pair other  anceps share')
    for position, stated in enumerate(BASE):
        found = place[position]
        anceps = found['S'] / (found['S'] + found['w']) if found['S'] + found['w'] else 0.0
        print(f'  {position + 1:3d}  {stated:6} {found["S"]:7d} {found["w"]:7d}'
              f' {found["ww"]:8d} {found["other"]:11d}  {anceps:11.1%}')
    print()
    print('strains across all lines:', dict(sorted(strains.items())))
    print()
    for strain, count in sorted(strains.items()):
        if not strain:
            continue
        print(f'a layout straining {strain}: {count} lines')
        shown = 0
        for label, marks, filled in exceptions:
            if cost_of(list(filled)) != strain or shown >= args.example:
                continue
            laid = ' '.join(''.join(here) for here in filled)
            print(f'    {label:6} {marks:20} {laid}')
            shown += 1
        print()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
