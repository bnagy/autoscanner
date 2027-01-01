r"""Lay out where an iambic scan disagrees with gold, syllable against syllable.

The block is the same report `mismatches.render` prints for the other meters: status, line,
shape with metron bars for iambic shapes, the scanner and gold rows, the difference row, the
meter and evidence, with alternative parses below. There is one source to compare against,
because pedecerto's scansions of the iambic poets are not the same kind of evidence as its
hexameters and no iambic run reads them.

    /Users/ben/venv/py314/bin/python spike/iambic_gaps.py --limit 10

The scan is written by `spike/scan_poems.py`, and the gold lines come from the artefact it was
built from. Both are read in artefact order, so the pairing is positional and the two counts have to
agree; a mismatch is an error rather than a silently shifted report.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import TextIO

import mismatches
import scan_common as sa
from gap_marks import Marks, add_marks_arguments, line_key

#: Fallback shape names for older scans that did not record one.
METRA_NAME = {0: 'ia3', 1: 'ia2'}


def read_scan(path: Path) -> list[dict[str, object]]:
    """Return the records a scan wrote.

    Args:
        path: The JSONL file the run wrote.

    Returns:
        One record per line, in the order the run produced them.

    Raises:
        FileNotFoundError: If the file is not there.
    """
    with path.open(encoding='utf-8') as handle:
        return [json.loads(raw) for raw in handle]


def report(stream: TextIO, lines: list[str], counters: Counter[str], work: str) -> None:
    """Print the summary and then the blocks.

    Args:
        stream: Where the report goes.
        lines: The blocks, in scan order.
        counters: What the run measured.
        work: The work the scan read.
    """
    total = counters['lines'] or 1
    print(f'work {work}   lines {counters["lines"]}', file=stream)
    for kind in ('agree', 'weight', 'count'):
        found = counters[kind]
        print(f'  {kind:<7} {found:6d}  {found / total:8.4%}', file=stream)
    stated = counters['metra']
    print(f'  {"metra stated":<22} {stated:6d}  {stated / total:8.4%}', file=stream)
    marked = counters['marked']
    print(f'  {"marked off":<22} {marked:6d}  {marked / total:8.4%}', file=stream)
    print('meter', file=stream)
    print('  x is either weight, S heavy, w light, | ends a metron', file=stream)
    print('  a dot is the second short of a resolution: two syllables, one position', file=stream)
    print('  the bars are where the scan ended its metra', file=stream)
    print('  \u2016 marks a customary caesura, which a line keeps or not', file=stream)
    print(
        '  X marks a free anceps position, which is not compared with gold',
        file=stream,
    )
    print('', file=stream)
    for block in lines:
        print(block, file=stream)


def poems(path: Path, author: str, work: str, meter: str) -> list[str]:
    """Return the poem each line of a work belongs to, in artefact order.

    A line's number restarts in every poem and repeats across a work, so a reference needs the poem
    as well: the Epodes hold four line 9s. The artefact states the poem's number beside the line,
    and the gold reader hands back only the work, so the numbers are read here in the same order
    that reader returns the verses.

    Args:
        path: The directory holding ``gold.jsonl``.
        author: The author the work is filed under.
        work: The work to read, as the corpus names it.
        meter: The label a line must carry to be read.

    Returns:
        One poem number per line, in the order the gold reader returns them.
    """
    out: list[str] = []
    with (path / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            if not sa.is_work(record['poem'], author, work):
                continue
            if record['line']['meter'] != meter:
                continue
            out.append(str(record['poem']['number']))
    return out


def main(argv: list[str] | None = None) -> int:
    """Build the report and write it.

    Args:
        argv: The command line, or None to read ``sys.argv``.

    Returns:
        The process exit status.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scan', type=Path, default=Path('artefacts/epodes-scan.jsonl'))
    parser.add_argument('--artefact', type=Path, default=Path('artefacts/gold'))
    parser.add_argument('--author', default='Horace')
    parser.add_argument('--work', default='Epodes')
    parser.add_argument('--meter', default='iambic_strophe')
    parser.add_argument('--limit', type=int, default=0, help='how many disagreements to print')
    parser.add_argument('--all', action='store_true', help='print the lines that agree as well')
    add_marks_arguments(parser)
    parser.add_argument('--out', type=Path, default=Path('artefacts/epodes-gaps.txt'))
    args = parser.parse_args(argv)
    marks = Marks.open(args.marks)

    records = read_scan(args.scan)
    gold = [
        (book, line)
        for book, line in sa.read_lines(args.artefact, 0, None, args.author, args.work)
        if line.meter == args.meter
    ]
    if len(records) != len(gold):
        parser.error(f'{args.scan} holds {len(records)} records and the corpus {len(gold)} lines')

    numbers = poems(args.artefact, args.author, args.work, args.meter)
    if len(numbers) != len(records):
        parser.error(f'the artefact names {len(numbers)} poems and the scan holds {len(records)}')

    meta_path = args.scan.with_suffix('.meta.json')
    meta: dict[str, object] = (
        json.loads(meta_path.read_text(encoding='utf-8')) if meta_path.exists() else {}
    )
    profiles, counts_table, names_table = mismatches.report_tables(meta)

    counters: Counter[str] = Counter()
    printed: list[str] = []
    for record, poem, (_book, line) in zip(records, numbers, gold, strict=True):
        counters['lines'] += 1
        key = line_key(args.author, args.work, poem, record['line'])
        if marks.excluded(key, args.grammar):
            counters['marked'] += 1
            continue
        if not record.get('shape'):
            record = {**record, 'shape': METRA_NAME[line.index % 2]}
        kind = mismatches.difference_kind(record, line)
        counters[kind] += 1
        if record.get('metra'):
            counters['metra'] += 1
        if kind == 'agree' and not args.all:
            continue
        if args.limit and counters[kind] > args.limit:
            continue
        block = mismatches.render(
            mismatches.report_record(
                record,
                line,
                book=f'{args.work} {poem}',
                number=str(record['line']),
                profiles=profiles,
                counts=counts_table,
                names=names_table,
            )
        )
        printed.extend([*block, ''])

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('w', encoding='utf-8') as handle:
        report(handle, printed, counters, args.work)
    report(sys.stdout, printed[:40], counters, args.work)
    print(f'report: {args.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
