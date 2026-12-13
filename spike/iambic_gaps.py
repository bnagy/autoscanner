r"""Lay out where an iambic scan disagrees with gold, syllable against syllable.

The report is the hexameter report's shape without the second oracle: the line as the corpus prints
it, then a row of marks above a row of syllables for gold and the same for the scanner, and a row
that says where the two part company. There is one source to compare against, because pedecerto's
scansions of the iambic poets are not the same kind of evidence as its hexameters and no iambic run
reads them.

    /Users/ben/venv/py314/bin/python spike/iambic_gaps.py --limit 10

The scan is written by `spike/scan_iambics.py`, and the gold lines come from the artefact it was
built from. Both are read in artefact order, so the pairing is positional and the two counts have to
agree; a mismatch is an error rather than a silently shifted report.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Sequence
from functools import cache
from pathlib import Path
from typing import TextIO

import scan_aeneid as sa
from gap_marks import Marks, marks_path
from mismatches import (
    Cell,
    _alignment,
    _columns,
    _counted,
    _key,
    _split_words,
    gold_cells,
    ours_cells,
)

from autoscanner.model import Line

#: How wide one column may grow before a long syllable is left to run over its neighbours.
WIDTH = 12

#: The single syllable each symbol takes, `x` taking either. A pair fills a position only where
#: `_fit` licenses it (an `R`, or an `x` opening a metron), which is why the report's template
#: cannot simply be `infer.ACCEPT`: the report states the meter the strophe licenses, and the
#: inference asks what the corpus does. `meter.ADMITS` is narrower again, because the streaming
#: matcher consumes one syllable at a time.
SINGLE = {'S': 'S', 'w': 'w', 'R': 'S'}

#: The strophe as Watson's commentary states it, one symbol per position: `x` one syllable of
#: either weight, `R` one heavy or two lights, `w` light, `S` heavy. The last position of a verse is
#: an anceps, as `knowledge/meters/latin.toml` states it.
PATTERN = {
    'ia3': ('x', 'R', 'w', 'R', 'x', 'R', 'w', 'S', 'x', 'S', 'w', 'x'),
    'ia2': ('x', 'R', 'w', 'S', 'x', 'S', 'w', 'x'),
}

#: How many positions a metron holds, which is where the grid draws its bars.
METRON = 4

#: The position a shape's customary caesura follows, where the corpus has one: the trimeter's fifth
#: stands in 92.9% of the 183 odd lines, and the dimeter's best site in 61.7%, measured 2026-12-12.
CAESURA = {'ia3': 5}

#: Which shape a line takes, by its place in the stanza, as the scanner chooses it.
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


def template(name: str) -> tuple[str, ...]:
    """Return the line shape as one symbol per position.

    Args:
        name: The shape the line is scanned as.

    Returns:
        The metron repeated, with `x` where the meter admits either weight.
    """
    return PATTERN[name]


def _fit(weights: str, symbols: tuple[str, ...]) -> tuple[str, ...]:
    """Return which template position each syllable of a scan fills.

    A position normally takes one syllable. A position the template states as long or anceps may
    take two short syllables instead, which is a resolution, and then the second of them is marked
    with a dot so that the template row stays under the syllables it belongs to rather than sliding
    one place along for the rest of the line. An anceps is resolved only where it opens a foot,
    which is the anapaest Watson licenses in the first foot of every metron and names on Epodes
    2.35, where `laqueō` fills the third metron's; a pair is admitted at positions 1, 5 and 9 and
    nowhere else an `x` stands, and the final `x` of a verse takes one syllable.

    Args:
        weights: The scan's weights, one character per syllable.
        symbols: The shape's positions.

    Returns:
        One entry per syllable: its template symbol, or a dot for the second of a resolution. When
        the weights do not fill the template at all, the symbols are handed out in order and the
        row is a target rather than a parse.
    """

    @cache
    def walk(position: int, index: int) -> tuple[str, ...] | None:
        if index == len(weights):
            return () if position == len(symbols) else None
        if position == len(symbols):
            return None
        need = symbols[position]
        if need == 'x' or weights[index] == SINGLE.get(need):
            rest = walk(position + 1, index + 1)
            if rest is not None:
                return (need, *rest)
        takes_pair = need in ('S', 'R') or (need == 'x' and position % METRON == 0)
        if (
            takes_pair
            and index + 1 < len(weights)
            and weights[index] == 'w'
            and weights[index + 1] == 'w'
        ):
            rest = walk(position + 1, index + 2)
            if rest is not None:
                return (need, '\u00b7', *rest)
        return None

    fitted = walk(0, 0)
    if fitted is not None:
        return fitted
    return tuple(symbols[index] if index < len(symbols) else '' for index in range(len(weights)))


def _emit(
    parts: list[str],
    bars: frozenset[int],
    width: int,
    caesurae: frozenset[int] = frozenset(),
    marked: frozenset[int] = frozenset(),
) -> str:
    """Return one row of a block, with a bar after each column that ends a metron.

    The bars are added to every row at the same places, so the meter, the two sources, the
    variations of the scan and the diff all keep their columns aligned with one another. A double
    bar marks a customary caesura the meter wants, which a line keeps or not: a hyphen stands
    where that line has no break there.

    Args:
        parts: One entry per column, already the text of that cell.
        bars: The column indices after which a metron ends.
        width: The column width for this line.
        caesurae: The column indices after which the customary caesura falls.
        marked: The caesurae this row fills with the bar, the rest taking the hyphen.

    Returns:
        The row.
    """
    out: list[str] = []
    for index, part in enumerate(parts):
        out.append(f'{part:<{width}}')
        if index in bars:
            out.append('| ')
        elif index in caesurae:
            out.append('‖ ' if index in marked else '- ')
    return ''.join(out).rstrip()


def _ends(columns: list[tuple[int | None, int | None]], fitted: tuple[str, ...]) -> list[int]:
    """Return the column at which each position ends, in order.

    A resolved position ends at its second short, so the column the dot stands in is the one a bar
    follows: a metron is not cut between the two syllables that fill one of its positions.

    Args:
        columns: The line's columns, as `_columns` built them.
        fitted: One template symbol per syllable of the scan, blank for an elided one.

    Returns:
        One column index per position the scan fills.
    """
    out: list[int] = []
    for index, column in enumerate(columns):
        if column[0] is None or column[0] >= len(fitted):
            continue
        symbol = fitted[column[0]]
        if symbol == '·' and out:
            out[-1] = index
        elif symbol in ('S', 'w', 'x', 'R'):
            out.append(index)
    return out


def _bars(ends: list[int], metron: int) -> frozenset[int]:
    """Return the columns after which a metron ends.

    Args:
        ends: The column at which each position ends, in order.
        metron: How many positions a metron has.

    Returns:
        The column indices, counted as `_emit` counts them.
    """
    return frozenset(ends[index] for index in range(metron - 1, len(ends), metron))


def _after(ends: list[int], position: int) -> frozenset[int]:
    """Return the column after which a stated position ends.

    Args:
        ends: The column at which each position ends, in order.
        position: Which position, counted from one.

    Returns:
        A set holding that column index, or the empty set when the scan stops short of it.
    """
    return frozenset({ends[position - 1]}) if position <= len(ends) else frozenset()


def _bars_of(
    columns: list[tuple[int | None, int | None]], cells: tuple[Cell, ...], metra: list[int]
) -> frozenset[int]:
    """Return the columns after which the scan says its metra end.

    The scan counts syllables rather than positions, so a metron ending after the fifth syllable
    ends in the column the fifth syllable stands in. A syllable that is elided takes a column but
    not a count, because the scan's count is of the weights that fill the template, so the columns
    are walked and only the cells that carry a weight are counted.

    Args:
        columns: The line's columns, as `_columns` built them.
        cells: The scanner's cells, which say which of them an elision removed.
        metra: The syllable count each metron ends after, as the record states it.

    Returns:
        The column indices, counted as `_emit` counts them; the scan's own boundaries, empty only
        when it names none.
    """
    out: set[int] = set()
    pending = iter(metra)
    target = next(pending, None)
    seen = 0
    for index, column in enumerate(columns):
        mine = column[0]
        if mine is None or cells[mine].removed:
            continue
        seen += 1
        if target is not None and seen == target:
            out.add(index)
            target = next(pending, None)
    return frozenset(out)


def _diff_row(
    columns: list[tuple[int | None, ...]],
    ours: tuple[Cell, ...],
    gold: tuple[Cell, ...],
    bars: frozenset[int],
    width: int,
    caesurae: frozenset[int] = frozenset(),
    marked: frozenset[int] = frozenset(),
) -> str:
    """Return the row saying where the scan's weights differ from gold's.

    The last position of the verse is an anceps, and the two sides are not compared on it: gold
    lengthens a final syllable by convention, so a difference there is shown as agreeing, as it is
    counted.

    Args:
        columns: The line's columns, as `_columns` built them.
        ours: The scanner's cells.
        gold: Gold's cells.
        bars: The column indices after which a metron ends.
        width: The column width for this line.
        caesurae: The column indices after which the customary caesura falls.
        marked: The caesurae this row fills with the bar, the rest taking the hyphen.

    Returns:
        The row, one character per column.
    """
    parts: list[str] = []
    last = len(columns) - 1
    for position, column in enumerate(columns):
        mine = ours[column[0]] if column[0] is not None else None
        other = gold[column[-1]] if column[-1] is not None else None
        if position == last and mine is not None and other is not None:
            # The last position of a verse is an anceps, so the two sides are not compared on it:
            # gold lengthens a final syllable by convention, and a difference there is not a
            # disagreement the line can be held to.
            parts.append('=')
        elif mine is None and other is None:
            parts.append(' ')
        elif mine is None:
            parts.append('+')
        elif other is None:
            parts.append('-')
        elif mine.removed and other.removed:
            parts.append('=')
        elif mine.removed or other.removed:
            parts.append('!')
        elif other.mark == 'x' or mine.mark == other.mark:
            parts.append('=')
        else:
            parts.append('!')
    return _emit(parts, bars, width, caesurae, marked)


def _grid(
    rows: Sequence[tuple[Cell, ...]], gold: tuple[Cell, ...]
) -> list[tuple[int | None, ...]] | None:
    """Return one column per syllable any of the parses or gold places, aligned against gold.

    The rows are the parses of one line: the scan's chosen reading first, then the alternatives it
    kept. Gold is the spine, as it is in `_columns`, and the words are aligned before the syllables
    inside them; the difference is that every row's insertions are in the same grid, so a row that
    divides a word into fewer syllables than another leaves a column blank rather than sliding its
    remaining syllables along. A row whose words do not divide into as many words as gold's cannot
    rest on a word-aligned grid and is reported as missing, for the caller to lay out on its own.

    Args:
        rows: The cells of every parse of the line, the chosen reading first.
        gold: Gold's cells.

    Returns:
        One tuple per column: each row's index or None in the row's own place, then gold's index
        or None; None when some row has a different number of words from gold.
    """
    gold_words = _split_words(gold)
    word_ranges = [_split_words(cells) for cells in rows]
    if any(len(ranges) != len(gold_words) for ranges in word_ranges):
        return None
    columns: list[tuple[int | None, ...]] = []
    for number, (gold_first, gold_last) in enumerate(gold_words):
        inside = list(range(gold_first, gold_last + 1))
        row_ranges = [
            list(range(ranges[number][0], ranges[number][1] + 1)) for ranges in word_ranges
        ]
        pairings = []
        for cells, indices in zip(rows, row_ranges, strict=True):
            at, before = _alignment(
                [_key(gold[index]) for index in inside],
                [_key(cells[index]) for index in indices],
            )
            pairings.append(({reference: other for other, reference in at.items()}, before))
        for position in range(len(inside) + 1):
            widest = max((len(before.get(position, ())) for _, before in pairings), default=0)
            for step in range(widest):
                columns.append(
                    (
                        *(
                            row_ranges[slot][before[position][step]]
                            if step < len(before.get(position, ()))
                            else None
                            for slot, (_, before) in enumerate(pairings)
                        ),
                        None,
                    )
                )
            if position == len(inside):
                break
            columns.append(
                (
                    *(
                        row_ranges[slot][at[position]] if position in at else None
                        for slot, (at, _) in enumerate(pairings)
                    ),
                    inside[position],
                )
            )
    return columns


def _caesura_of(
    name: str,
    ends: list[int],
    columns: list[tuple[int | None, ...]],
    ours: tuple[Cell, ...],
) -> tuple[frozenset[int], frozenset[int]]:
    """Return the customary caesura's columns, and the ones this line fills with the bar.

    The meter states the caesura in every line of the shape; a line shows it only where its own
    words end there, and a hyphen stands where it does not.

    Args:
        name: The line shape the run scanned it as.
        ends: The column at which each position the scan fills ends.
        columns: The line's columns, as `_columns` or `_grid` built them.
        ours: The scanner's cells.

    Returns:
        The columns after which the customary caesura falls, and the ones this line marks.
    """
    if name not in CAESURA or CAESURA[name] > len(ends):
        return frozenset(), frozenset()
    caesurae = _after(ends, CAESURA[name])
    index = columns[ends[CAESURA[name] - 1]][0] or 0
    return caesurae, caesurae if ours[index].end else frozenset()


def _cell_parts(
    columns: list[tuple[int | None, ...]], cells: tuple[Cell, ...], slot: int, attribute: str
) -> list[str]:
    """Return one attribute of one source's cells, one entry per column.

    Args:
        columns: The line's columns.
        cells: The source's cells.
        slot: Which entry of each column belongs to the source.
        attribute: The cell attribute to read, such as ``mark`` or ``text``.

    Returns:
        One entry per column, blank where the source has no syllable in it.
    """
    return [
        getattr(cells[column[slot]], attribute) if column[slot] is not None else ' '
        for column in columns
    ]


def _parse_row(
    columns: list[tuple[int | None, ...]],
    cells: tuple[Cell, ...],
    gold: tuple[Cell, ...],
    bars: frozenset[int],
    width: int,
    caesurae: frozenset[int],
    marked: frozenset[int],
    aligned: bool,
    label: str,
    score: int,
    slot: int,
) -> list[str]:
    """Return one alternative parse's marks and texts rows, with its score to the right.

    The parse is laid on the same grid as the others when the rows share gold's words, so a word it
    divides into fewer syllables leaves a column blank rather than sliding the rest of the line
    along; a row that cannot share the grid is aligned against gold on its own (and says so through
    `_grid`). The bars are the line's, drawn at the same columns on every row, so the variations
    line up with the chosen reading at every position even where their own metra would end
    elsewhere.

    Args:
        columns: The line's shared columns.
        cells: The alternative's cells.
        gold: Gold's cells.
        bars: The column indices after which a metron ends.
        width: The column width for this line.
        caesurae: The column indices after which the customary caesura falls.
        marked: The caesurae this row fills with the bar.
        aligned: Whether every row shares the grid.
        label: What the row is called.
        score: The parse's cost.
        slot: Which entry of each column belongs to this parse.

    Returns:
        The parse's marks row and texts row.
    """
    own = (
        [(column[slot], column[-1]) for column in columns]
        if aligned
        else _columns(cells, gold)
    )
    parts = []
    texts = []
    for column in own:
        index = column[0]
        parts.append(cells[index].mark if index is not None else ' ')
        texts.append(cells[index].text if index is not None else ' ')
    return [
        f'  {label:<7} {_emit(parts, bars, width, caesurae, marked)}  {score}',
        f'  {"":<7} {_emit(texts, bars, width, caesurae, marked)}',
    ]


def blocks(
    record: dict[str, object], line: Line, number: str, book: str, name: str
) -> tuple[list[str], str]:
    """Return one line's block, and whether it agrees.

    The two sides are compared on the cells that take a position in the scansion, because a
    syllable either side elides carries no weight of its own; comparing the raw cell lists reads a
    difference in elision as a difference in count, which is not what the line disagrees about. The
    last position of a verse is an anceps, so a weight there does not separate the sides.

    The bars are the metron boundaries the scan itself used, which its record states as the syllable
    each metron ends after. Only a line that does not fill the template has none, and a fragment's
    boundaries are counted from its positions instead.

    Args:
        record: The line's record from the scan.
        line: The verse as the corpus prints it.
        number: The line's number within its work.
        book: The work or book it belongs to.
        name: The line shape the run scanned it as.

    Returns:
        The block's lines, and ``agree``, ``weight`` or ``count`` for what separates them.
    """
    ours = ours_cells(record)
    gold = gold_cells(line)
    others: list[tuple[int, tuple[Cell, ...]]] = []
    alternatives = record.get('alternatives')
    if isinstance(alternatives, list):
        for other in alternatives:
            if isinstance(other, dict) and isinstance(other.get('words'), list):
                others.append((int(other['cost']), ours_cells({'words': other['words']})))
    width = 4
    for cells in (ours, gold, *(cells for _, cells in others)):
        for cell in cells:
            width = max(width, min(len(cell.text) + 1, WIDTH))
    head = f'── {book}.{number} '
    out = [head + '─' * max(0, 76 - len(head))]
    out.append(
        f'  status  {record["status"]}   syllables ours {_counted(ours)}, gold {_counted(gold)}'
    )
    out.append(f'  line    {" ".join(word.text for word in line.words)}')
    rows = (ours, *(cells for _, cells in others))
    shared = _grid(rows, gold)
    aligned = shared is not None
    columns: list[tuple[int | None, ...]] = shared if shared is not None else _columns(ours, gold)
    marks = [cell.mark for cell in ours]
    positions = iter(_fit(''.join(mark for mark in marks if mark in ('S', 'w')), template(name)))
    fitted = tuple(next(positions) if mark in ('S', 'w') else '' for mark in marks)
    ends = _ends(columns, fitted)
    metra = record.get('metra')
    recorded = [int(end) for end in metra] if isinstance(metra, list) else []
    bars = _bars_of(columns, ours, recorded) if recorded else _bars(ends, METRON)

    meter_parts = [
        fitted[column[0]] if column[0] is not None and column[0] < len(fitted) else ' '
        for column in columns
    ]
    caesurae, marked = _caesura_of(name, ends, columns, ours)
    label = 'meter'
    heading = _emit(meter_parts, bars, width, caesurae, caesurae)
    out.append(f'  {label:<7} {heading}')
    out.append(f'  {"":<7} {"-" * len(heading)}')

    marks_row = _emit(_cell_parts(columns, ours, 0, 'mark'), bars, width, caesurae, marked)
    out.append(f'  {"ours":<7} {marks_row}  {int(record["cost"])}')
    out.append(
        f'  {"":<7} {_emit(_cell_parts(columns, ours, 0, "text"), bars, width, caesurae, marked)}'
    )
    for number, (cost, cells) in enumerate(others, start=2):
        out.extend(
            _parse_row(
                columns,
                cells,
                gold,
                bars,
                width,
                caesurae,
                marked,
                aligned,
                f'ours {number}',
                cost,
                number - 1,
            )
        )
    gold_marks = _emit(_cell_parts(columns, gold, -1, 'mark'), bars, width, caesurae, marked)
    gold_texts = _emit(_cell_parts(columns, gold, -1, 'text'), bars, width, caesurae, marked)
    out.append(f'  {"gold":<7} {gold_marks}')
    out.append(f'  {"":<7} {gold_texts}')
    out.append(f'  {"vs gold":<7} {_diff_row(columns, ours, gold, bars, width, caesurae, marked)}')
    mine = [cell.mark for cell in ours if not cell.removed]
    theirs = [cell.mark for cell in gold if not cell.removed]
    if len(mine) != len(theirs):
        return out, 'count'
    # The last position of a verse is an anceps, so a weight there is not a disagreement.
    if mine[:-1] == theirs[:-1]:
        return out, 'agree'
    return out, 'weight'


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
        '  the last position of a verse is an anceps, so a weight there is not a disagreement',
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
    parser.add_argument(
        '--marks',
        type=Path,
        default=None,
        help='the review marks beside the scan, `artefacts/<scan>.marks.json` by default',
    )
    parser.add_argument(
        '--grammar',
        action='store_true',
        help='read the grammar-only lines again, leaving only the gold errors out',
    )
    parser.add_argument('--out', type=Path, default=Path('artefacts/epodes-gaps.txt'))
    args = parser.parse_args(argv)
    marks = Marks.load(args.marks if args.marks is not None else marks_path(args.scan))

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

    counters: Counter[str] = Counter()
    printed: list[str] = []
    for record, poem, (_book, line) in zip(records, numbers, gold, strict=True):
        counters['lines'] += 1
        key = f'{args.work} {poem}.{record["line"]}'
        if marks.excluded(key, args.grammar):
            counters['marked'] += 1
            continue
        name = METRA_NAME[line.index % 2]
        block, kind = blocks(record, line, str(record['line']), f'{args.work} {poem}', name)
        counters[kind] += 1
        if record.get('metra'):
            counters['metra'] += 1
        if kind == 'agree' and not args.all:
            continue
        if args.limit and counters[kind] > args.limit:
            continue
        printed.extend([*block, ''])

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('w', encoding='utf-8') as handle:
        report(handle, printed, counters, args.work)
    report(sys.stdout, printed[:40], counters, args.work)
    print(f'report: {args.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
