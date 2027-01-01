"""Emit a text report of where a scan of the Aeneid disagrees with its two oracles.

The report is written to be read on a screen or in an editor: the line as the corpus prints it, then
one aligned block per source, each block a row of marks above a row of syllables so that a reader
can follow the scansion position by position across the three of them. The three sources divide a
line differently and sometimes count it differently, so the columns are syllables laid against
gold's: a source that reads a dactyl where gold reads a spondee is shown where it diverges, and the
rows come back together at the next syllable the two agree on rather than running a position apart
to the end of the line.

    /Users/ben/venv/py314/bin/python spike/mismatches.py --limit 10

The scanner's own records come from `spike/scan_poems.py`, gold's syllables from the artefact it
was built from, and pedecerto's from its XML. Nothing here decides anything; it lays out what three
sources said about one line and leaves the judgement to the reader.
"""

from __future__ import annotations

import argparse
import difflib
import json
import unicodedata
from collections import Counter
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import poem_shapes
import scan_common as sa
import shapes
from gap_marks import Marks, add_marks_arguments, line_key

from autoscanner.counts import COUNTS_NAME, Count, Counts
from autoscanner.evaluate import DIVERGENCES, divergence
from autoscanner.evaluate import forgiven as _forgiven
from autoscanner.evaluate import label_of as _label
from autoscanner.model import Line, Weight
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile, normalise

#: Where the report goes by default. It sits in the tree so a run can be looked at later, but it
#: quotes pedecerto line by line, and pedecerto's licence forbids publishing anything derived from
#: it, so `artefacts/` is gitignored and the file never reaches a commit.
DEFAULT_REPORT = Path('artefacts/aeneid-gaps.txt')

#: The single syllable each symbol takes when it is not resolved; `x` takes either weight.
SINGLE: dict[str, str] = {'S': 'S', 'w': 'w', 'R': 'S'}


def shape_of(label: str) -> str:
    """Return the shape in data for a corpus line label.

    Args:
        label: The line meter label gold gives the line.

    Returns:
        The shape name, or the label itself when the labels table does not rename it.
    """
    return poem_shapes.label_shape(label.lower()) or label


@cache
def _settings() -> dict[str, object]:
    """Return the shape settings, read once for the process."""
    return poem_shapes.load_settings()


@cache
def _patterns_for(shape: str) -> tuple[tuple[str, ...], ...]:
    """Return the declared report patterns for a shape.

    Args:
        shape: The shape name the line is scanned as.

    Returns:
        One or more patterns, each one symbol per template position, or nothing when the shape has
        no pattern to show.
    """
    templates = _settings().get('report_template') or {}
    if isinstance(templates, dict) and shape in templates:
        return tuple(tuple(piece.strip()) for piece in str(templates[shape]).split('|'))
    return ()


@cache
def _pair_x(shape: str) -> frozenset[int]:
    """Return the positions where an `x` may take two light syllables.

    Args:
        shape: The shape name the line is scanned as.

    Returns:
        The zero-based positions listed for *shape* in the settings' ``pair_x`` table.
    """
    table = _settings().get('pair_x') or {}
    values = table.get(shape, []) if isinstance(table, dict) else []
    return frozenset(int(value) for value in values)


@cache
def _metron_shapes() -> frozenset[str]:
    """Return the shapes whose gap-report rows draw metron bars.

    Returns:
        The shape names enabled in the settings' ``metron`` table.
    """
    table = _settings().get('metron') or {}
    if not isinstance(table, dict):
        return frozenset()
    return frozenset(str(name) for name, enabled in table.items() if bool(enabled))


def gap_path(work: str) -> Path:
    """Return where a report about *work* is written.

    Args:
        work: The work, as the gold corpus names it.

    Returns:
        The path under `artefacts/`, which is gitignored because a report quotes its oracle.
    """
    return Path('artefacts') / f'{sa.slug(work)}-gaps.txt'


def fit_template(
    weights: str,
    pattern: tuple[str, ...],
    pair_x: frozenset[int] = frozenset(),
    *,
    pairs: frozenset[str] = frozenset({'R'}),
) -> tuple[str, ...] | None:
    """Return the template symbol under each weight, or None when the pattern does not fit.

    A resolved position takes two light syllables; the second is marked with a middle dot so the
    shape row stays under the syllables it belongs to. An `x` or boundary-final `X` takes either
    weight; a resolution is licensed on `x` only where the shape names it in *pair_x*, and on
    each symbol named in *pairs*.

    Args:
        weights: The line's weights, one character per syllable.
        pattern: The template symbols, one per position.
        pair_x: The positions, counted from zero, where an `x` may take two lights.
        pairs: The template symbols that may take two lights in place of one syllable.

    Returns:
        One symbol per syllable, or None when the weights do not fill the template.
    """

    @cache
    def walk(position: int, index: int) -> tuple[str, ...] | None:
        if index == len(weights):
            return () if position == len(pattern) else None
        if position == len(pattern):
            return None
        need = pattern[position]
        if need in ('x', 'X') or weights[index] == SINGLE.get(need):
            rest = walk(position + 1, index + 1)
            if rest is not None:
                return (need, *rest)
        takes_pair = need in pairs or (need == 'x' and position in pair_x)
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

    return walk(0, 0)


def _shape_symbols(shape: str, weights: str) -> tuple[str, ...]:
    """Return the shape's symbols for the sounded syllables of a line.

    Args:
        shape: The shape name the line is scanned as.
        weights: The line's weights, one character per syllable.

    Returns:
        One symbol per sounded syllable, or a row of blanks when the shape has no pattern; when
        no pattern fits exactly, the first pattern is handed out in order as the target it is.
    """
    patterns = _patterns_for(shape)
    if not patterns:
        return tuple('' for _ in weights)
    pair_x = _pair_x(shape)
    for pattern in patterns:
        fitted = fit_template(weights, pattern, pair_x)
        if fitted is not None:
            return fitted
    pattern = patterns[0]
    return tuple(pattern[index] if index < len(pattern) else '' for index in range(len(weights)))


@cache
def _shape_table() -> dict[str, tuple[tuple[str, int], ...]]:
    """Return the expanded shape table, read once for the process."""
    return shapes.load(poem_shapes.METER_PATH)


@cache
def _shape_variants(shape: str) -> tuple[tuple[str, tuple[int, ...]], ...]:
    """Return each reading of a shape as its weight string and its free positions."""
    table = _shape_table()
    if shape not in table:
        return ()
    return tuple(
        (variant.weights, variant.free) for variant in shapes.readings(shape, table)
    )


def free_positions(shape: str, weights: str) -> frozenset[int]:
    """Return the positions a shape marks `X` for a line's weight sequence.

    The shape expansion is the source of truth: a matching reading supplies its free offsets,
    including offsets shifted by a resolution. When no reading matches, a report template whose
    last symbol is `X` still makes the line-final position free, so partial and unscannable
    records keep the same exemption.

    Args:
        shape: The shape name the line is scanned as.
        weights: The line's weights, one character per syllable.

    Returns:
        The zero-based positions whose shape symbol is `X`.
    """
    found: set[int] = set()
    for variant_weights, variant_free in _shape_variants(shape):
        if variant_weights == weights:
            found.update(variant_free)
    if found:
        return frozenset(found)
    free = {
        index for index, symbol in enumerate(_shape_symbols(shape, weights)) if symbol == 'X'
    }
    patterns = _patterns_for(shape)
    if weights and patterns and all(pattern and pattern[-1] == 'X' for pattern in patterns):
        free.add(len(weights) - 1)
    return frozenset(free)


def _bars_of(
    columns: list[tuple[int | None, int | None]],
    cells: tuple[Cell, ...],
    metra: tuple[int, ...],
) -> frozenset[int]:
    """Return the columns after which the scan says its metra end.

    The scan counts syllables rather than positions, so a metron ending after the fifth syllable
    ends in the column where the fifth syllable stands; a syllable that is elided takes a column
    but not a count. Only a line whose scan recorded metra has bars.

    Args:
        columns: The line's columns, as `_columns` built them.
        cells: The scanner's cells, which say which columns an elision removed.
        metra: The syllable count each metron ends after, as the record states it.

    Returns:
        The column indices after which a metron ends.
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


def _join(parts: list[str], bars: frozenset[int]) -> str:
    """Return formatted row parts with a bar after each metron-ending column.

    Args:
        parts: One formatted cell per column.
        bars: The column indices after which a metron ends.

    Returns:
        The joined row, with a trailing bar where the last column ends a metron.
    """
    out: list[str] = []
    for index, part in enumerate(parts):
        out.append(part)
        if index in bars:
            out.append('| ')
    return ''.join(out).rstrip()


def _shape_row(
    columns: list[tuple[int | None, int | None]],
    symbols: tuple[str, ...],
    width: int,
    bars: frozenset[int] = frozenset(),
) -> str:
    """Return the aligned shape row for a line's columns.

    Args:
        columns: The line's columns, as `_columns` built them.
        symbols: One template symbol per cell of the scanner's reading.
        width: The column width for this line.
        bars: The column indices after which a metron ends.

    Returns:
        The row, with a blank where the scanner has no syllable in the column.
    """
    out = []
    for column in columns:
        index = column[0]
        out.append(f'{(symbols[index] if index is not None else ""):<{width}}')
    return _join(out, bars)


@dataclass(frozen=True, slots=True)
class Cell:
    """One syllable of one source, as that source spells and weighs it."""

    text: str
    mark: str
    end: bool
    removed: bool = False


@dataclass(frozen=True, slots=True)
class Block:
    """One source's reading of a line."""

    name: str
    cells: tuple[Cell, ...]
    removed: tuple[str, ...] = ()
    note: str = ''


@dataclass
class Record:
    """One line, as the scanner recorded it and as the artefact holds it."""

    book: str
    number: str
    text: str
    status: str
    marks: str
    ours: tuple[Cell, ...]
    gold: tuple[Cell, ...]
    ped: tuple[Cell, ...] | None = None
    ped_removed: tuple[str, ...] = ()
    licences: tuple[str, ...] = ()
    evidence: tuple[str, ...] = ()
    meter: str = ''
    shape: str = ''
    metra: tuple[int, ...] = ()
    alternatives: tuple[tuple[int, str], ...] = ()


def _strip(text: str) -> str:
    """Return a syllable as it reads in a table, without punctuation at its edges.

    Args:
        text: A syllable as the corpus spells it.

    Returns:
        The syllable with edge punctuation removed.
    """
    return text.strip('\u2018\u2019\'"[]{},.;:?!')


def _cells(pairs: list[tuple[str, str, bool]]) -> tuple[Cell, ...]:
    """Build the cells of one source.

    Args:
        pairs: One ``(syllable, mark, is_word_end)`` triple per syllable.

    Returns:
        The cells, with a word-break mark added to the last syllable of each word.
    """
    out = []
    for text, mark, end in pairs:
        cleaned = _strip(text) or text
        out.append(Cell(text=cleaned + ('\u00b7' if end else ''), mark=mark, end=end))
    return tuple(out)


def gold_cells(line: Line) -> tuple[Cell, ...]:
    """Return gold's syllables as cells, with what it elides shown in place.

    An elided syllable takes no position in the scansion, so its cell carries no mark; it is kept
    in the row so that a reader can see what went missing and where.

    Args:
        line: The verse, as the artefact holds it.

    Returns:
        The cells, in order, with the elided syllables bracketed.
    """
    pairs: list[tuple[str, str, bool, bool]] = []
    for word in line.words:
        last = len(word.syllables) - 1
        for index, syllable in enumerate(word.syllables):
            if syllable.weight is Weight.ELIDED:
                pairs.append((syllable.text, ' ', index == last, True))
                continue
            mark = 'S' if syllable.weight is Weight.LONG else 'w'
            if syllable.weight is Weight.UNKNOWN:
                mark = '?'
            pairs.append((syllable.text, mark, index == last, False))
    out: list[Cell] = []
    for text, mark, end, removed in pairs:
        cleaned = _strip(text) or text
        suffix = '\u00b7' if end else ''
        if removed:
            opening = _onset_of(cleaned)
            shown = _elided_text(opening, cleaned[len(opening) :])
            out.append(Cell(text=shown + suffix, mark=' ', end=end, removed=True))
            continue
        out.append(Cell(text=cleaned + suffix, mark=mark, end=end))
    return tuple(out)


def _elided_text(onset: str, residual: str) -> str:
    """Return an elided syllable as the report prints it, with what survives outside the bracket.

    The `u` of `qu` is half of a single consonant, and when the syllable elides that whole
    consonant begins the next syllable, so the vowel it belonged to goes inside the bracket with
    the rest of what is lost: `que` elided reads `q(ue)`, and nothing of it is left to weigh.

    Args:
        onset: The letters the elision leaves standing.
        residual: The letters it loses.

    Returns:
        The syllable, with the part that survives outside the bracket.
    """
    if len(onset) > 1 and onset.endswith('u'):
        return f'{onset[:-1]}({onset[-1]}{residual})'
    return f'{onset}({residual})'


def _onset_of(text: str) -> str:
    """Return the consonants a syllable's text begins with.

    Args:
        text: One syllable, as printed.

    Returns:
        The letters before its first vowel, which is what survives an elision of it.
    """
    from autoscanner.text import VOWELS

    out = ''
    for index, char in enumerate(text):
        if char in VOWELS and not (char == 'u' and index and text[index - 1] == 'q'):
            break
        out += char
    return out



def ped_cells(words: tuple[sa.PedecertoWord, ...]) -> tuple[tuple[Cell, ...], tuple[str, ...]]:
    """Return pedecerto's syllables as cells, and the figures it marks.

    Args:
        words: Pedecerto's words for one line.

    Returns:
        The cells of its slots, and a note for every word it marks with a figure.
    """
    pairs: list[tuple[str, str, bool]] = []
    figures: list[str] = []
    for word in words:
        marks = word.marks
        letters = word.letters
        slots = list(range(len(marks)))
        texts = _split(letters, len(marks))
        for index, mark in zip(slots, marks, strict=True):
            pairs.append((texts[index], mark, index == len(marks) - 1))
        if word.mf in ('SY', 'PE', 'HI'):
            figures.append(f'{word.text} ({word.mf})')
    return _cells(pairs), tuple(figures)


def _split(letters: str, count: int) -> list[str]:
    """Split a word's letters into roughly equal pieces, one per syllable.

    Pedecerto gives no syllable boundaries, only how many syllables a word occupies, so its cells
    are cut evenly for display and the reader is told as much in the report's header.

    Args:
        letters: The word's normalised letters.
        count: How many syllables the word occupies.

    Returns:
        One piece of letters per syllable.
    """
    if count <= 0 or not letters:
        return [''] * max(count, 0)
    size, extra = divmod(len(letters), count)
    out = []
    start = 0
    for index in range(count):
        width = size + (1 if index < extra else 0)
        out.append(letters[start : start + width])
        start += width
    return out


def _fold(text: str) -> str:
    """Return letters without macra, case or punctuation, which is how two spellings compare.

    Args:
        text: A syllable or word as a source spells it.

    Returns:
        Its letters in lower case.
    """
    decomposed = unicodedata.normalize('NFD', text)
    folded = ''.join(char for char in decomposed if not unicodedata.combining(char))
    return ''.join(char for char in folded.lower() if char.isalpha())


def _key(cell: Cell) -> str:
    """Return the letters a syllable lines up by, and nothing for one a source elides.

    Args:
        cell: One syllable.

    Returns:
        The folded letters, or the empty string for a syllable that takes no position.
    """
    return '' if cell.removed else _fold(cell.text)


def _alignment(
    reference: list[str], other: list[str]
) -> tuple[dict[int, int], dict[int, list[int]]]:
    """Return where each of *other*'s syllables falls against the *reference*.

    Args:
        reference: The keys of the reference source's syllables.
        other: The keys of the source being laid against it.

    Returns:
        A map from the other source's index to the reference index it stands in, and a map from a
        reference index to the syllables of the other source that fall just before it.
    """
    at: dict[int, int] = {}
    before: dict[int, list[int]] = {}
    matcher = difflib.SequenceMatcher(a=reference, b=other, autojunk=False)
    for tag, i_start, i_end, j_start, j_end in matcher.get_opcodes():
        if tag in ('equal', 'replace'):
            shared = min(i_end - i_start, j_end - j_start)
            for step in range(shared):
                at[j_start + step] = i_start + step
            for step in range(j_start + shared, j_end):
                before.setdefault(i_start + shared, []).append(step)
        elif tag == 'insert':
            before.setdefault(i_start, []).extend(range(j_start, j_end))
    return at, before


def _split_words(cells: tuple[Cell, ...]) -> list[tuple[int, int]]:
    """Return the range of cells each word occupies.

    Args:
        cells: One source's cells, in order.

    Returns:
        One ``(first, last)`` pair of indices per word, both inclusive.
    """
    ranges = []
    start = 0
    for index, cell in enumerate(cells):
        if cell.end or index == len(cells) - 1:
            ranges.append((start, index))
            start = index + 1
    return ranges


def _columns(
    ours: tuple[Cell, ...], gold: tuple[Cell, ...]
) -> list[tuple[int | None, int | None]]:
    """Return the report's columns, each holding one syllable of ours and of gold or nothing.

    Words are aligned first and syllables only within a word, because a word is the unit both
    sources agree on even when they divide the syllables inside it differently. Gold is the spine,
    so its words and syllables fix the columns; a word or syllable we have and gold does not gets a
    column of its own immediately before the one that follows it. A source that counts a word
    differently therefore comes back into line at the next word rather than staying a position out
    for the rest of the line.

    Args:
        ours: The scanner's cells.
        gold: Gold's cells.

    Returns:
        One ``(ours, gold)`` pair per column, each an index into that source's cells or `None`
        where the source has no syllable there.
    """
    gold_words = _split_words(gold)
    ours_words = _split_words(ours)
    gold_keys = [
        ''.join(_key(gold[index]) for index in range(first, last + 1)) for first, last in gold_words
    ]
    ours_keys = [
        ''.join(_key(ours[index]) for index in range(first, last + 1)) for first, last in ours_words
    ]
    word_at, word_before = _alignment(gold_keys, ours_keys)
    mine = {index: step for step, index in word_at.items()}
    columns: list[tuple[int | None, int | None]] = []
    for index in range(len(gold_words) + 1):
        for step in word_before.get(index, ()):
            first, last = ours_words[step]
            for cell in range(first, last + 1):
                columns.append((cell, None))
        if index == len(gold_words):
            break
        first, last = gold_words[index]
        gold_cells = list(range(first, last + 1))
        step = mine.get(index)
        ours_cells = (
            list(range(ours_words[step][0], ours_words[step][1] + 1)) if step is not None else []
        )
        at, before = _alignment(
            [_key(gold[cell]) for cell in gold_cells], [_key(ours[cell]) for cell in ours_cells]
        )
        inner = {position: order for order, position in at.items()}
        for position in range(len(gold_cells) + 1):
            for order in before.get(position, ()):
                columns.append((ours_cells[order], None))
            if position == len(gold_cells):
                break
            found = inner.get(position)
            columns.append(
                (ours_cells[found] if found is not None else None, gold_cells[position])
            )
    return columns


def _row(
    columns: list[tuple[int | None, int | None]],
    cells: tuple[Cell, ...],
    slot: int,
    width: int,
    bars: frozenset[int] = frozenset(),
) -> tuple[str, str]:
    """Return one source's mark row and syllable row.

    Args:
        columns: The line's columns, as `_columns` built them.
        cells: The source's cells.
        slot: Which entry of each column this source occupies.
        width: The column width for this line.
        bars: The column indices after which a metron ends.

    Returns:
        The row of marks and the row of syllables, with the source's gaps left blank.
    """
    marks = []
    texts = []
    for column in columns:
        index = column[slot]
        if index is None:
            marks.append(' ' * width)
            texts.append(' ' * width)
            continue
        marks.append(f'{cells[index].mark:<{width}}')
        texts.append(f'{cells[index].text:<{width}}')
    return _join(marks, bars), _join(texts, bars)


def _column_state(mine: Cell | None, other: Cell | None) -> str:
    """Return how one column reads: agreement, disagreement, or a syllable only one source has.

    Args:
        mine: The scanner's syllable in the column, or None.
        other: The oracle's syllable in the column, or None.

    Returns:
        ``=`` where the marks agree, ``!`` where they do not, and ``+`` or ``-`` where only one
        source holds a syllable.
    """
    if mine is None and other is None:
        return ' '
    if mine is None:
        return '+'
    if other is None:
        return '-'
    if mine.removed and other.removed:
        return '='
    if mine.removed or other.removed:
        return '!'
    if other.mark == 'x' or mine.mark == other.mark:
        return '='
    return '!'


def _diff(
    columns: list[tuple[int | None, int | None]],
    ours: tuple[Cell, ...],
    theirs: tuple[Cell, ...],
    slot: int,
    width: int,
    bars: frozenset[int] = frozenset(),
) -> str:
    """Return a row saying where one source's marks differ from another's.

    Args:
        columns: The line's columns, as `_columns` built them.
        ours: The scanner's cells.
        theirs: The oracle's cells.
        slot: Which entry of each column the oracle occupies.
        width: The column width for this line.
        bars: The column indices after which a metron ends.

    Returns:
        One character per column: ``=`` where they agree, ``!`` where they do not, and ``+`` or
        ``-`` where only one of them has a syllable.
    """
    out = []
    for column in columns:
        mine = ours[column[0]] if column[0] is not None else None
        other = theirs[column[slot]] if column[slot] is not None else None
        out.append(f'{_column_state(mine, other):<{width}}')
    return _join(out, bars)


def _running_counts(
    cells: tuple[Cell, ...], words: list[tuple[int, int]]
) -> list[int]:
    """Return the number of weight-bearing cells up to and including each word.

    Args:
        cells: One source's cells, in order.
        words: The range each word occupies, as `_split_words` gives them.

    Returns:
        One cumulative count per word.
    """
    out = []
    total = 0
    for first, last in words:
        total += sum(1 for cell in cells[first : last + 1] if not cell.removed)
        out.append(total)
    return out


def _elided_here(
    cells: tuple[Cell, ...], words: list[tuple[int, int]], boundary: int
) -> bool:
    """Return whether a removed cell stands at one side of a word boundary.

    Args:
        cells: One source's cells, in order.
        words: The range each word occupies.
        boundary: The index of the word the boundary follows.

    Returns:
        True when the word before or after the boundary holds an elided syllable.
    """
    for index in (boundary, boundary + 1):
        if index < len(words):
            first, last = words[index]
            if any(cell.removed for cell in cells[first : last + 1]):
                return True
    return False


def agrees(
    ours: tuple[Cell, ...], gold: tuple[Cell, ...], free: frozenset[int] = frozenset()
) -> bool:
    """Return whether a scan agrees with gold, with positions marked X free.

    Two scans agree when they hold the same number of weight-bearing syllables, put the same
    weight on every position but those in *free*, and give each word the same number of positions —
    except at a boundary where a syllable elided, and except for a hypermetric syllable outside
    the template, which a gold line that stays within the template does not carry. An elision of a
    host's final vowel and a prodelision of the next word's initial vowel scan the same verse and
    differ only in which word loses a letter, as ``difficil(e) est`` and ``difficile (e)st`` do,
    so an elided syllable may move a position across the boundary it stands at. The last position
    of a verse is an anceps, so its weight alone may differ, whichever syllable the division puts
    there; a position the shape marks `X` is free for the same reason. No position is free without
    being named in *free*.

    Args:
        ours: The scanner's cells.
        gold: Gold's cells.
        free: Weight-bearing positions whose weight is not compared.

    Returns:
        True when nothing differs but, at most, a position in *free* and the word a syllable
        elided at a boundary belongs to.
    """
    if ours and ours[-1].mark == '?' and ours[-1].end:
        # The syllable outside the template is a hypermetric licence. A gold line that stays
        # inside the template does not carry it, so the licence is not a disagreement; drop it
        # and let the word it followed end where the template ends.
        live_ours = sum(1 for cell in ours if not cell.removed)
        live_gold = sum(1 for cell in gold if not cell.removed)
        if live_ours == live_gold + 1:
            prior = ours[-2] if len(ours) > 1 else None
            ours = ours[:-1]
            if prior is not None and not prior.end:
                ours = (
                    *ours[:-1],
                    Cell(text=prior.text, mark=prior.mark, end=True, removed=prior.removed),
                )
    if sum(1 for cell in ours if not cell.removed) != sum(1 for cell in gold if not cell.removed):
        return False
    ours_words = _split_words(ours)
    gold_words = _split_words(gold)
    if len(ours_words) != len(gold_words):
        return False
    mine_counts = _running_counts(ours, ours_words)
    theirs_counts = _running_counts(gold, gold_words)
    for index, (mine, theirs) in enumerate(zip(mine_counts, theirs_counts, strict=True)):
        if mine == theirs:
            continue
        if index == len(mine_counts) - 1:
            # The totals must agree: an elision may move a position across a boundary, not add one.
            return False
        if not (
            _elided_here(ours, ours_words, index) or _elided_here(gold, gold_words, index)
        ):
            return False
    mine = [cell for cell in ours if not cell.removed]
    theirs = [cell for cell in gold if not cell.removed]
    if len(mine) != len(theirs):
        return False
    for index, (left, right) in enumerate(zip(mine, theirs, strict=True)):
        if left.mark != right.mark and index not in free:
            return False
    return True


def ours_cells(record: dict[str, object]) -> tuple[Cell, ...]:
    """Return the scanner's syllables as cells, with what it elides shown in place.

    The elided syllable is always the word's last, so its residual goes after the syllables that
    survive it and carries the word's end marker. A hypermetric parse leaves one syllable outside
    the template and hands it to the next verse; that syllable is recorded apart from the words,
    so it is shown in the same bracketed form and given a column of its own.

    Args:
        record: One line's record from the scanner's JSONL.

    Returns:
        The cells of the chosen reading, in order, with the elided syllables bracketed.
    """
    out: list[Cell] = []
    words = record['words']
    assert isinstance(words, list)
    for word in words:
        syllables = str(word['syllables']).split('|') if word['syllables'] else []
        marks = str(word['weights'])
        elision = word['elision']
        cleaned = [_strip(syllable) or syllable for syllable in syllables]
        for index, mark in enumerate(marks):
            end = index == len(marks) - 1 and elision is None
            suffix = '\u00b7' if end else ''
            out.append(Cell(text=cleaned[index] + suffix, mark=mark, end=end))
        if elision is not None:
            if str(elision['kind']) == 'prodelision':
                # The word loses its initial vowel and keeps the rest: `est` prints `(e)st`, with
                # the bracket around what is gone and the surviving letters after it.
                plain = _strip(str(word['text'])) or str(word['text'])
                lost = str(elision['residual'])
                survives = plain[len(lost) :] if plain.lower().startswith(lost.lower()) else ''
                lost_text = f'({lost}){survives}'
            else:
                lost_text = _elided_text(str(elision['onset']), str(elision['residual']))
            out.append(Cell(text=lost_text + '\u00b7', mark=' ', end=True, removed=True))
    extra = str(record.get('extra') or '')
    if extra:
        if out and out[-1].end:
            # The syllable outside the template follows the line's last word, so it belongs to
            # that word rather than standing as one of its own.
            last = out[-1]
            out[-1] = Cell(text=last.text.removesuffix('\u00b7'), mark=last.mark, end=False)
        # It is a syllable of the line, not an elision: a gold line with the longer template
        # carries it as its final position, whose weight is a free anceps where the shape marks X.
        # The mark is unknown because the template did not place it.
        cleaned = _strip(extra) or extra
        out.append(Cell(text=cleaned + '\u00b7', mark='?', end=True))
    return tuple(out)



#: What a word's own letters propose, as a hint beside the artefacts' silence.
HINTS: dict[str, str] = {
    'consonant': 'a u or i before a vowel, which the reading may take as a consonant',
    'pair': 'two vowels side by side, which the reading may take as one nucleus',
}


def _classify(word: str) -> str:
    """Return what opens a word's syllable count, for the summary.

    Args:
        word: The word as printed.

    Returns:
        ``consonant``, ``pair`` or ``settled``.
    """
    from autoscanner.text import VOWELS

    letters = ''.join(char for char in word.lower() if char.isalpha())
    for index, char in enumerate(letters):
        following = letters[index + 1 : index + 2]
        if char == 'u' and index and letters[index - 1] == 'q':
            continue
        if following not in VOWELS:
            continue
        if char in 'iu':
            return 'consonant'
        if char in VOWELS:
            return 'pair'
    return 'settled'


def held(
    word: str, profiles: OrthographyProfiles, counts: Counts | None, names: Counts | None
) -> str:
    """Return which artefacts hold an entry for a word.

    The distinction the report needs is between a word the evidence never saw and a word the
    evidence saw and reads another way, because the first is a gap to fill and the second is a
    disagreement to settle.

    Args:
        word: The word as printed.
        profiles: The orthographies words are read in.
        counts: The counts artefact the run read, or None.
        names: The names artefact the run read, or None.

    Returns:
        ``both``, ``counts``, ``names`` or ``neither``.
    """
    key = normalise(word, profiles.for_text(word)).normalised
    here = counts is not None and counts.of(key) is not None
    there = names is not None and names.of(key) is not None
    if here and there:
        return 'both'
    if here:
        return 'counts'
    if there:
        return 'names'
    return 'neither'


@dataclass(frozen=True, slots=True)
class Verdict:
    """One line's agreement with the two oracles, as the report counts it."""

    gold_ok: bool
    ped_ok: bool
    forgiven: bool


def tally(
    counters: Counter[str],
    record: dict[str, object],
    line: Line | None,
    second: str,
    profiles: OrthographyProfiles,
    counts: Counts | None,
    names: Counts | None,
) -> Verdict:
    """Count one line's agreement with gold and pedecerto, and return which way it went.

    The counters are the ones :func:`summary` prints, so the page and the text report cannot
    disagree about a figure. Whichever lines the caller counts is its own decision: the text
    report leaves the review's marked lines out before it gets here, and the page counts the
    whole scan.

    Args:
        counters: The run's counters, updated in place.
        record: One line's record from the scanner's JSONL.
        line: Gold's line, or None when the artefact holds none for this key.
        second: Pedecerto's marks for the line, or '' when it has none.
        profiles: The orthographies words are read in.
        counts: The counts artefact the run read, or None.
        names: The names artefact the run read, or None.

    Returns:
        The line's verdict: exact agreement with gold, agreement with pedecerto, and whether the
        difference is the one vowel pair the corpus divides either way.
    """
    counters[f'status:{record["status"]}'] += 1
    ours = ''.join(str(word['weights']) for word in record['words'])
    gold = str(record['gold']['marks'])
    shape = str(record.get('shape') or (shape_of(line.meter) if line is not None else ''))
    free = free_positions(shape, ours)
    gold_ok = (
        agrees(ours_cells(record), gold_cells(line), free)
        if line is not None
        else sa.agree(ours, gold, free=free)
    )
    ped_ok = bool(second) and sa.agree(ours, second, free=free)
    forgiven = (not gold_ok) and _forgiven(record)
    golded = gold_ok or forgiven
    counters['agree_gold_exact'] += gold_ok
    counters['agree_gold'] += golded
    counters['agree_ped'] += ped_ok
    counters['forgiven'] += forgiven
    if golded and ped_ok:
        counters['line:both'] += 1
    elif golded:
        counters['line:gold'] += 1
    elif ped_ok:
        counters['line:ped'] += 1
    elif sa.agree(gold, second, free=free):
        counters['error'] += 1
    else:
        counters['oracle_quarrel'] += 1
    if not gold_ok:
        kind, index = divergence(record)
        if forgiven:
            counters['first:forgiven'] += 1
        else:
            counters['first:' + kind] += 1
            if index is not None:
                words = record['words']
                assert isinstance(words, list)
                blame = str(words[index]['text'])
                counters['held:' + held(blame, profiles, counts, names)] += 1
    return Verdict(gold_ok=gold_ok, ped_ok=ped_ok, forgiven=forgiven)


def _marks(sequence: str) -> str:
    """Return a weight sequence spaced out so it can be read a syllable at a time.

    Args:
        sequence: The marks, as ``S`` and ``w``.

    Returns:
        The marks with a space between them, or ``(none)`` when there are none.
    """
    return ' '.join(sequence) if sequence else '(none)'


def _entry(entry: Count | None) -> str:
    """Return what one artefact says about a form.

    Args:
        entry: The count the artefact holds, or None when it holds none.

    Returns:
        The count as a reader needs it, or the fact that the form is absent.
    """
    if entry is None:
        return 'no entry, so the letters are the whole of the evidence'
    return (
        f'{entry.syllables} syllables over {entry.tokens} tokens '
        f'({entry.share:.0%}), {entry.division}'
    )


def evidence_of(
    record: dict[str, object],
    profiles: OrthographyProfiles,
    counts: Counts | None,
    names: Counts | None,
) -> tuple[str, ...]:
    """Return what the record and the artefacts say about the word a line diverges at.

    The marks alone do not say whether a difference is a word the evidence never saw or a word it
    reads another way, and the report is read to decide exactly that. This names the kind of
    divergence, the word it opens at, the two readings of that word, and the count each artefact
    holds for it.

    Args:
        record: One line's record from the scanner's JSONL.
        profiles: The orthographies words are read in.
        counts: The counts artefact the run read, or None.
        names: The names artefact the run read, or None.

    Returns:
        The lines, already labelled, or nothing when every word agrees.
    """
    kind, index = divergence(record)
    if index is None:
        if kind == 'settled':
            return ('  diverge nothing: every word agrees with gold',)
        return (f'  diverge {_label(kind)}',)
    words = record['words']
    assert isinstance(words, list)
    gold = record.get('gold') or {}
    assert isinstance(gold, dict)
    theirs = gold.get('words') or []
    assert isinstance(theirs, list)
    word = words[index]
    other = str(theirs[index]) if index < len(theirs) else ''
    text = str(word['text'])
    mine = str(word['weights'])
    if index == len(words) - 1 and record.get('extra'):
        mine += '?'
    out = [
        f'  diverge {_label(kind)}, at word {index + 1} of {len(words)}',
        f'  word    {text}   ours {_marks(mine)}, gold {_marks(other)}',
    ]
    key = normalise(text, profiles.for_text(text)).normalised
    for name, source in (('counts', counts), ('names', names)):
        if source is None:
            out.append(f'  {name:<7} (not read, so no evidence is quoted)')
            continue
        out.append(f'  {name:<7} {_entry(source.of(key))}')
    hint = HINTS.get(_classify(text))
    if hint is not None:
        out.append(f'  hint    {hint}')
    return tuple(out)


def _metra_of(record: dict[str, object]) -> tuple[int, ...]:
    """Return the syllable counts at which the scan says its metra end.

    Args:
        record: One line's record from the scanner's JSONL.

    Returns:
        One count per metron, or nothing when the record states none.
    """
    metra = record.get('metra')
    if not isinstance(metra, list):
        return ()
    return tuple(int(end) for end in metra)


def _alternatives_of(record: dict[str, object]) -> tuple[tuple[int, str], ...]:
    """Return the chosen parse and its alternatives, with costs, for the block's footer.

    Args:
        record: One line's record from the scanner's JSONL.

    Returns:
        ``(cost, marks)`` pairs when the record kept alternatives, or nothing when it did not.
    """
    raw = record.get('alternatives')
    if not isinstance(raw, list) or not raw:
        return ()
    out = [(int(record['cost']), str(record['marks']))]
    for option in raw:
        if isinstance(option, dict):
            out.append((int(option['cost']), str(option['marks'])))
    return tuple(out)


def report_record(
    record: dict[str, object],
    line: Line,
    *,
    book: str,
    number: str,
    profiles: OrthographyProfiles,
    counts: Counts | None,
    names: Counts | None,
    ped: tuple[Cell, ...] | None = None,
    ped_removed: tuple[str, ...] = (),
) -> Record:
    """Return the report's record for one scanned line and its gold line.

    Every gap report builds its block from this record, so the meter appends, and the evidence
    rows, are the same for hexameter, elegiac and iambic scans.

    Args:
        record: One line's record from the scanner's JSONL.
        line: Gold's line for the same verse.
        book: The work or book the verse belongs to, as the block titles it.
        number: The line number within the book.
        profiles: The orthographies words are read in.
        counts: The counts artefact the run read, or None.
        names: The names artefact the run read, or None.
        ped: Pedecerto's cells for a hexameter line, or None.
        ped_removed: The figure labels pedecerto records apart from its pattern.

    Returns:
        The record `mismatches.render` lays out.
    """
    shape = str(record.get('shape') or shape_of(line.meter))
    return Record(
        book=book,
        number=number,
        text=' '.join(str(word['text']) for word in record['words']),
        status=str(record['status']),
        marks=str(record['marks']),
        ours=ours_cells(record),
        gold=gold_cells(line),
        ped=ped,
        ped_removed=ped_removed,
        licences=tuple(record.get('licences') or ()),
        evidence=evidence_of(record, profiles, counts, names),
        meter=meter_of(record, line.meter),
        shape=shape,
        metra=_metra_of(record),
        alternatives=_alternatives_of(record),
    )


def report_tables(
    meta: dict[str, object],
) -> tuple[OrthographyProfiles, Counts | None, Counts | None]:
    """Return the orthographies and evidence tables a scan's metadata names.

    Args:
        meta: A scan's metadata.

    Returns:
        The orthography profiles, the counts table and the names table, each or None.
    """
    sources = meta.get('sources') or {}
    assert isinstance(sources, dict)
    counts = _load_counts(_as_path(sources.get('counts')))
    names = _load_counts(_as_path(sources.get('names')))
    profiles = OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )
    return profiles, counts, names


def difference_kind(record: dict[str, object], line: Line) -> str:
    """Return whether a line agrees with gold, differs in count, or differs in weight.

    Args:
        record: One line's record from the scanner's JSONL.
        line: Gold's line for the same verse.

    Returns:
        ``agree``, ``count`` or ``weight``.
    """
    ours = ours_cells(record)
    gold = gold_cells(line)
    shape = str(record.get('shape') or shape_of(line.meter))
    weights = ''.join(cell.mark for cell in ours if not cell.removed and cell.mark in ('S', 'w'))
    if agrees(ours, gold, free_positions(shape, weights)):
        return 'agree'
    if _counted(ours) != _counted(gold):
        return 'count'
    return 'weight'




def _counted(cells: tuple[Cell, ...]) -> int:
    """Return how many syllables a source counts, leaving out the ones it elides.

    Args:
        cells: The source's cells.

    Returns:
        The number of cells that carry a position in the scansion.
    """
    return sum(1 for cell in cells if not cell.removed)


def _syllables(cells: tuple[Cell, ...]) -> str:
    """Return how many syllables a source holds, and how many take no position.

    Args:
        cells: The source's cells.

    Returns:
        The count, with the number that take no position in brackets when there is one.
    """
    outside = sum(1 for cell in cells if cell.removed)
    return str(len(cells)) if not outside else f'{len(cells)} ({outside} elided)'


def meter_of(record: dict[str, object], label: str) -> str:
    """Return what a block says about the meter its line was parsed as.

    A hypermetric line is one whose parse holds a syllable more than the template it matched, so
    the template's own length is what makes the status readable: the pentameter that took
    ``supplicium`` at 116.8 is a ten-position variant with one syllable outside it.

    Args:
        record: One line's record from the scanner's JSONL.
        label: The meter the run chose for the line.

    Returns:
        The meter's name, the positions the matched template holds, and any syllable outside it.
    """
    feet = record.get('feet') or ()
    positions = len(feet) if isinstance(feet, (list, tuple)) else 0
    outside = 1 if record.get('extra') else 0
    text = label
    if positions:
        text += f'   template {positions} positions'
    if outside:
        text += f', {outside} syllable outside'
    return text


def render(record: Record) -> list[str]:
    """Return the report lines for one line of verse.

    Args:
        record: The line, as the three sources read it.

    Returns:
        The lines of the block, without a trailing blank line.
    """
    width = 4
    for cells in (record.ours, record.gold, record.ped or ()):
        for cell in cells:
            width = max(width, min(len(cell.text) + 1, 12))
    head = f'\u2500\u2500 {record.book}.{record.number} '
    out = [head + '\u2500' * max(0, 76 - len(head))]
    out.append(
        f'  status  {record.status}   syllables ours {_syllables(record.ours)}'
        f', gold {_syllables(record.gold)}, pedecerto {_syllables(record.ped or ())}'
    )
    out.append(f'  line    {record.text}')
    columns = _columns(record.ours, record.gold)
    bars = (
        _bars_of(columns, record.ours, record.metra)
        if record.metra and record.shape in _metron_shapes()
        else frozenset()
    )
    if record.shape:
        weights = ''.join(
            cell.mark for cell in record.ours if not cell.removed and cell.mark in ('S', 'w')
        )
        fitted = iter(_shape_symbols(record.shape, weights))
        symbols = tuple(
            next(fitted) if not cell.removed and cell.mark in ('S', 'w') else ' '
            for cell in record.ours
        )
        out.append(f'  {"shape":<7} {_shape_row(columns, symbols, width, bars)}')
    if record.status == 'unscannable':
        out.append('  note    no parse exists; the cells below are each word\'s cheapest reading')
    for name, cells, slot in (('ours', record.ours, 0), ('gold', record.gold, 1)):
        if not cells:
            out.append(f'  {name:<7} (none)')
            continue
        marks, texts = _row(columns, cells, slot, width, bars)
        out.append(f'  {name:<7} {marks}')
        out.append(f'  {"":<7} {texts}')
    out.append(f'  {"vs gold":<7} {_diff(columns, record.ours, record.gold, 1, width, bars)}')
    if record.meter:
        out.append(f'  {"meter":<7} {record.meter}')
    out.extend(record.evidence)
    if record.ped is not None:
        # Pedecerto gives a word's slot count and not its syllables, so its cells are cut evenly
        # across the letters and say nothing about where one syllable ends; its pattern is worth
        # reading, its columns are not, and it is kept out of the alignment.
        pattern = ''.join(cell.mark for cell in record.ped if not cell.removed)
        out.append(f'  {"ped":<7} {pattern}')
    if record.licences:
        out.append('  licences ' + '  '.join(record.licences))
    if record.ped_removed:
        out.append('  figure  pedecerto ' + '  '.join(record.ped_removed))
    if record.alternatives:
        out.append('our parses:')
        for rank, (cost, marks) in enumerate(record.alternatives, start=1):
            out.append(f'   {rank}. cost {cost:3d}  {marks}')
    return out


def _when(path: Path) -> str:
    """Return when a file was last written, so a stale report can be seen for one.

    Args:
        path: The file to ask about.

    Returns:
        Its modification time as text, or ``unknown`` if it cannot be read.
    """
    import datetime

    try:
        stamp = path.stat().st_mtime
    except OSError:
        return 'unknown'
    return datetime.datetime.fromtimestamp(stamp).strftime('%Y-%m-%d %H:%M:%S')


def summary(counters: Counter[str], sources: list[str], work: str) -> list[str]:
    """Return the report's opening summary of the whole run.

    Args:
        counters: The counts gathered over every line.
        sources: What the report was built from, one line per source.
        work: The work the run scanned, which titles the report.

    Returns:
        The summary lines.
    """
    lines = counters['lines'] or 1
    out = [f'{work} gap analysis', '']
    out.extend(sources)
    out.append('')
    out.append(f'  lines {counters["lines"]}, of which the scanner reports')
    for status in ('ok', 'hypermetric', 'partial', 'unscannable'):
        found = counters[f'status:{status}']
        out.append(f'    {status:<12} {found:6d}  {found / lines:8.4%}')
    out.append('')
    out.append('  agreement, counting positions the shape marks X as free')
    exact = counters['agree_gold_exact']
    forgiven = counters['forgiven']
    for label, found in (
        ('agrees with gold, exactly', exact),
        ('agrees with gold, forgiving the line', exact + forgiven),
        ('agrees with pedecerto', counters['agree_ped']),
    ):
        out.append(f'    {label:<40} {found:6d}  {found / lines:8.4%}')
    out.append(
        f'    {"of those, one vowel pair either way":<40} {forgiven:6d}  {forgiven / lines:8.4%}'
    )
    out.append('')
    out.append('  every line once, by which oracle supports it')
    cells = (
        ('both oracles', counters['line:both']),
        ('gold only', counters['line:gold']),
        ('pedecerto only', counters['line:ped']),
        ('neither, the oracles agree', counters['error']),
        ('neither, the oracles differ', counters['oracle_quarrel']),
    )
    total = sum(found for _, found in cells)
    for label, found in (*cells, ('total', total)):
        out.append(f'    {label:<40} {found:6d}  {found / lines:8.4%}')
    if total != counters['lines']:
        # The five cells partition the lines, so a total that misses is a bug in the counting
        # rather than a fact about the scan, and the report says so instead of printing quietly.
        out.append(f'    DOES NOT ADD UP: {counters["lines"]} lines were counted')
    out.append('')
    out.append('  the first difference from gold, by the kind that explains it')
    for kind, label in DIVERGENCES:
        out.append(f'    {label:<48} {counters[f"first:{kind}"]:6d}')
    out.append(f'    {"one vowel pair the corpus divides either way":<48} {forgiven:6d}')
    out.append(f'    {"marked off by the review":<48} {counters["marked"]:6d}')
    out.append('')
    out.append('  what the artefacts hold about the word the first difference falls on')
    for kind, label in (
        ('both', 'by both artefacts'),
        ('counts', 'by the counts, not by the names'),
        ('names', 'by the names, not by the counts'),
        ('neither', 'by neither, so the letters are all there is'),
    ):
        out.append(f'    {label:<48} {counters[f"held:{kind}"]:6d}')
    out.append('')
    out.append('  A form is looked up as the token is printed, so a compound such as `mōlīrīve`')
    out.append('  is unheld even where the scanner reaches it through the host it is built on.')
    out.append('')
    out.append(
        '  Pedecerto gives a word\'s slot count and not its boundaries, so its cells are cut evenly'
    )
    out.append(
        '  across the letters and say nothing about where a syllable ends. Its pattern is printed'
    )
    out.append(
        '  under each line for the count and the weights, but only ours and gold are laid column by'
    )
    out.append('  column; the alignment is by word and then by syllable within it.')
    out.append('')
    return out


def main(argv: list[str] | None = None) -> int:
    """Write the report.

    Args:
        argv: The arguments to parse, defaulting to the process arguments.

    Returns:
        The process exit status.
    """
    parser = argparse.ArgumentParser(
        description='Write a text report of where a scan disagrees with its two oracles.'
    )
    parser.add_argument(
        '--author', default=sa.AUTHOR, help='the author the gold artefact files it under'
    )
    parser.add_argument('--work', default=sa.WORK, help='the work scanned, as the corpus names it')
    parser.add_argument('--scan', type=Path, default=None, help='the scanner JSONL')
    parser.add_argument('--artefact', type=Path, default=sa.ARTEFACT)
    parser.add_argument(
        '--pedecerto',
        type=Path,
        default=None,
        help='the second oracle, which is named per work because its file stems are its own',
    )
    parser.add_argument(
        '--out',
        type=Path,
        default=None,
        help='where the report goes, `artefacts/<work>-gaps.txt` by default',
    )
    parser.add_argument('--limit', type=int, default=10, help='how many lines to show')
    parser.add_argument(
        '--lines',
        default=None,
        help='show these lines whatever their verdict, as book.line separated by commas',
    )
    parser.add_argument(
        '--kind',
        choices=('both', 'gold', 'ped', 'neither'),
        default='neither',
        help='which disagreements to show',
    )
    parser.add_argument(
        '--meta', type=Path, default=None, help='the run metadata beside the scan, if any'
    )
    parser.add_argument('--counts', type=Path, default=None, help='counts artefact directory')
    parser.add_argument('--names', type=Path, default=None, help='names artefact directory')
    add_marks_arguments(parser)
    args = parser.parse_args(argv)
    marks = Marks.open(args.marks)

    if args.scan is None:
        args.scan = sa.scan_path(args.work)
    if args.pedecerto is None:
        args.pedecerto = sa.default_pedecerto(args.author, args.work)
    if args.pedecerto is None:
        parser.error(
            '--pedecerto is required for a work other than the Aeneid: pedecerto names its files '
            "by its own author stems rather than by the corpus's names"
        )
    if args.out is None:
        args.out = gap_path(args.work)

    meta_path = args.meta if args.meta is not None else args.scan.with_suffix('.meta.json')
    meta: dict[str, object] = (
        json.loads(meta_path.read_text(encoding='utf-8')) if meta_path.exists() else {}
    )
    run_sources = meta.get('sources') or {}
    assert isinstance(run_sources, dict)
    counts_dir = args.counts or _as_path(run_sources.get('counts'))
    names_dir = args.names or _as_path(run_sources.get('names'))
    counts = _load_counts(counts_dir)
    names = _load_counts(names_dir)

    profiles = OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )
    ped = sa.load_pedecerto(args.pedecerto, profiles)
    ped_seq = {key: ''.join(word.marks for word in words) for key, words in ped.items()}

    key_by_line: dict[tuple[str, str], str] = {}
    gold_lines: dict[tuple[str, str], Line] = {}
    with (args.artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            poem = record['poem']
            if not sa.is_work(poem, args.author, args.work):
                continue
            key = (sa.book_of(poem), str(record['line']['number']))
            gold_lines[key] = Line.from_dict(record['line'])
            key_by_line[key] = line_key(
                args.author, str(poem.get('work')), str(poem.get('number')), key[1]
            )
    counters: Counter[str] = Counter()
    chosen: list[dict[str, object]] = []
    named: set[tuple[str, str]] = set()
    if args.lines:
        for piece in str(args.lines).split(','):
            book, _, number = piece.strip().partition('.')
            if book and number:
                named.add((book, number))
    room = max(args.limit, len(named))
    with args.scan.open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            key = (str(record['book']), str(record['line']))
            second = ped_seq.get(key, '')
            counters['lines'] += 1
            if marks.excluded(key_by_line.get(key) or '', args.grammar):
                counters['marked'] += 1
                continue
            line = gold_lines.get(key)
            verdict = tally(counters, record, line, second, profiles, counts, names)
            wanted = key in named if named else {
                'both': not (verdict.gold_ok and verdict.ped_ok),
                'gold': not verdict.gold_ok,
                'ped': not verdict.ped_ok,
                'neither': not (verdict.gold_ok or verdict.ped_ok) and not verdict.forgiven,
            }[args.kind]
            if wanted and len(chosen) < room:
                chosen.append(record)

    header = [
        f'  scan      {args.scan}  (written {_when(args.scan)})',
        f'  artefact  {args.artefact / "gold.jsonl"}',
        f'  pedecerto {args.pedecerto}',
        f'  counts    {counts_dir if counts is not None else "not read"}',
        f'  names     {names_dir if names is not None else "not read"}',
        f'  kind      {args.kind}, showing {len(chosen)} of the lines that qualify',
    ]
    header.extend(_price_lines(meta, meta_path))
    blocks = summary(counters, header, args.work)
    for record in chosen:
        key = (str(record['book']), str(record['line']))
        ped_here, ped_removed = ped_cells(ped.get(key, ()))
        blocks.extend(
            render(
                report_record(
                    record,
                    gold_lines[key],
                    book=key[0],
                    number=key[1],
                    profiles=profiles,
                    counts=counts,
                    names=names,
                    ped=ped_here if key in ped else None,
                    ped_removed=ped_removed,
                )
            )
        )
        blocks.append('')
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text('\n'.join(blocks) + '\n', encoding='utf-8')
    print(f'{len(chosen)} lines written to {args.out}')
    return 0


def _as_path(value: object) -> Path | None:
    """Return a path a run recorded as its evidence, if it recorded one.

    Args:
        value: What the metadata holds, which is a string or nothing at all.

    Returns:
        The path, or `None` when the run named none.
    """
    if isinstance(value, str) and value:
        return Path(value)
    return None


def _load_counts(where: Path | None) -> Counts | None:
    """Return the counts an artefact directory holds, if it holds any.

    Args:
        where: The artefact directory, or `None` when the run named none.

    Returns:
        The counts, or `None` when there is no artefact to read.
    """
    if where is None:
        return None
    path = where / COUNTS_NAME
    if not path.exists():
        return None
    return Counts.load(path)


def _price_lines(meta: dict[str, object], meta_path: Path) -> list[str]:
    """Return the price table a run was charged at, as report header lines.

    A report whose prices are unknown cannot be compared with another report, and a report whose
    prices are wrong is worse than one that says nothing, so the table is printed whenever the run
    recorded it and its absence is printed rather than assumed.

    Args:
        meta: The run's metadata, or an empty mapping when there was none.
        meta_path: Where the metadata was looked for, for the reader who has to find it.

    Returns:
        The header lines, three prices to a line.
    """
    prices = meta.get('prices') or {}
    if not isinstance(prices, dict) or not prices:
        return [f'  prices    not recorded; no metadata at {meta_path}']
    items = [f'{name} {value}' for name, value in prices.items()]
    out = []
    for start in range(0, len(items), 3):
        label = '  prices    ' if start == 0 else ' ' * 12
        out.append(label + '  '.join(items[start : start + 3]))
    out.append(f'  meta      {meta_path}  (written {meta.get("written", "unknown")})')
    return out


if __name__ == '__main__':
    raise SystemExit(main())

