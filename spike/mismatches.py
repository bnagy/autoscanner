"""Emit a text report of where a scan of the Aeneid disagrees with its two oracles.

The report is written to be read on a screen or in an editor: the line as the corpus prints it, then
one aligned block per source, each block a row of marks above a row of syllables so that a reader
can follow the scansion position by position across the three of them. The three sources divide a
line differently and sometimes count it differently, so the columns are syllables laid against
gold's: a source that reads a dactyl where gold reads a spondee is shown where it diverges, and the
rows come back together at the next syllable the two agree on rather than running a position apart
to the end of the line.

    /Users/ben/venv/py314/bin/python spike/mismatches.py --limit 10

The scanner's own records come from `spike/scan_aeneid.py`, gold's syllables from the artefact it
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
from pathlib import Path

import scan_aeneid as sa

from autoscanner.counts import COUNTS_NAME, Count, Counts
from autoscanner.model import Line, Weight
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile, normalise

#: Where the report goes by default. It sits in the tree so a run can be looked at later, but it
#: quotes pedecerto line by line, and pedecerto's licence forbids publishing anything derived from
#: it, so `artefacts/` is gitignored and the file never reaches a commit.
DEFAULT_REPORT = Path('artefacts/aeneid-gaps.txt')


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
) -> tuple[str, str]:
    """Return one source's mark row and syllable row.

    Args:
        columns: The line's columns, as `_columns` built them.
        cells: The source's cells.
        slot: Which entry of each column this source occupies.
        width: The column width for this line.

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
    return ''.join(marks).rstrip(), ''.join(texts).rstrip()


def _diff(
    columns: list[tuple[int | None, int | None]],
    ours: tuple[Cell, ...],
    theirs: tuple[Cell, ...],
    slot: int,
    width: int,
) -> str:
    """Return a row saying where one source's marks differ from another's.

    Args:
        columns: The line's columns, as `_columns` built them.
        ours: The scanner's cells.
        theirs: The oracle's cells.
        slot: Which entry of each column the oracle occupies.
        width: The column width for this line.

    Returns:
        One character per column: ``=`` where they agree, ``!`` where they do not, and ``+`` or
        ``-`` where only one of them has a syllable.
    """
    out = []
    for column in columns:
        mine = ours[column[0]] if column[0] is not None else None
        other = theirs[column[slot]] if column[slot] is not None else None
        if mine is None and other is None:
            continue
        if mine is None:
            mark = '+'
        elif other is None:
            mark = '-'
        elif mine.removed and other.removed:
            mark = '='
        elif mine.removed or other.removed:
            mark = '!'
        elif other.mark == 'x' or mine.mark == other.mark:
            mark = '='
        else:
            mark = '!'
        out.append(f'{mark:<{width}}')
    return ''.join(out).rstrip()


def ours_cells(record: dict[str, object]) -> tuple[Cell, ...]:
    """Return the scanner's syllables as cells, with what it elides shown in place.

    The elided syllable is always the word's last, so its residual goes after the syllables that
    survive it and carries the word's end marker.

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
            lost = _elided_text(str(elision['onset']), str(elision['residual'])) + '\u00b7'
            out.append(Cell(text=lost, mark=' ', end=True, removed=True))
    return tuple(out)



def _classify(word: str) -> str:
    """Return what opens a word's syllable count, for the summary.

    Args:
        word: The word as printed.

    Returns:
        ``glide``, ``pair`` or ``settled``.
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
            return 'glide'
        if char in VOWELS:
            return 'pair'
    return 'settled'


#: What opens a line's disagreement with gold, in the order the report looks for it. The order is
#: not arbitrary: an elision changes a word's syllable count, so it has to be named before the count
#: is, and a word's last weight is the one weight the line rather than the word decides.
DIVERGENCES: tuple[tuple[str, str], ...] = (
    ('unparsed', 'no parse, so no reading to blame'),
    ('elision', 'an elision on one side and not the other'),
    ('count', 'a syllable count'),
    ('weight', 'a weight inside the word'),
    ('final', 'a word-final weight, which the next word settles'),
)

#: What a word's own letters propose, as a hint beside the artefacts' silence.
HINTS: dict[str, str] = {
    'glide': 'a u or i before a vowel, which the reading may take as a consonant',
    'pair': 'two vowels side by side, which the reading may take as one nucleus',
}


def _label(kind: str) -> str:
    """Return the report's wording for a kind of divergence.

    Args:
        kind: One of the keys of :data:`DIVERGENCES`.

    Returns:
        The wording the report prints.
    """
    return dict(DIVERGENCES).get(kind, kind)


def _elidable_end(word: object) -> bool:
    """Return whether a word's last syllable could be elided, which is how a missing elision looks.

    The record says what the scanner elided and never what the oracle elided, so an elision the
    oracle made and the scanner did not is invisible as an elision and visible only as a word the
    two sides count differently. A syllable that ends in a vowel or in `m` is one the oracle may
    have dropped, which is enough to name the class; whether it should have dropped it is the
    question the line is being read to answer.

    Args:
        word: One word of a line's record.

    Returns:
        True when the word's last syllable ends in a vowel or in `m`.
    """
    from autoscanner.text import VOWELS

    assert isinstance(word, dict)
    syllables = str(word['syllables']).split('|') if word['syllables'] else []
    if not syllables:
        return False
    letters = ''.join(char for char in syllables[-1].lower() if char.isalpha())
    return bool(letters) and (letters[-1] in VOWELS or letters[-1] == 'm')


def divergence(record: dict[str, object]) -> tuple[str, int | None]:
    """Return what opens a line's disagreement with gold, and the word it opens at.

    The first word whose marks differ is asked in turn whether an elision explains the difference,
    then whether the two sides count the word differently, then whether they disagree before its
    last syllable. A difference confined to that last syllable is left for the line to settle,
    because a word-final weight depends on the onset of the word after it.

    Args:
        record: One line's record from the scanner's JSONL.

    Returns:
        One of the keys of :data:`DIVERGENCES` with the index of the word the two sides first
        differ at, or ``settled`` and `None` when no word differs.
    """
    words = record['words']
    assert isinstance(words, list)
    gold = record.get('gold') or {}
    assert isinstance(gold, dict)
    theirs = gold.get('words') or []
    assert isinstance(theirs, list)
    if not words or len(theirs) != len(words):
        return 'unparsed', None
    for index, (word, marks) in enumerate(zip(words, theirs, strict=True)):
        mine = str(word['weights'])
        if not mine:
            return 'unparsed', index
        if mine == str(marks):
            continue
        if word['elision'] is not None and len(mine) != len(marks):
            return 'elision', index
        if len(mine) == len(marks) + 1 and _elidable_end(word):
            return 'elision', index
        if len(mine) != len(marks):
            return 'count', index
        if mine[:-1] != str(marks)[:-1]:
            return 'weight', index
        return 'final', index
    return 'settled', None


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
    out = [
        f'  diverge {_label(kind)}, at word {index + 1} of {len(words)}',
        f'  word    {text}   ours {_marks(str(word["weights"]))}, gold {_marks(other)}',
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




#: The vowel pairs the language joins into one nucleus, from the profile's own table. A division
#: that disagrees about one of these is an error rather than a variant, because the merge is not
#: optional: the `Eu` of `Eurōque` is one syllable in Greek whatever a Latin ear might prefer.
DIPHTHONGS = frozenset({'ae', 'au', 'oe', 'eu', 'ei'})


def _pair_in_question(syllables: str, ours: int, theirs: int) -> tuple[str, str] | None:
    """Return the vowel pair a division difference turns on, and the letter after it.

    Args:
        syllables: Our division of the word, its syllables joined by ``|``.
        ours: How many syllables we made.
        theirs: How many the oracle made.

    Returns:
        The two letters whose division differs together with the letter that follows them, or
        `None` when the difference is not one syllable or does not fall on vowels.
    """
    from autoscanner.text import VOWELS

    if abs(ours - theirs) != 1:
        return None
    parts = [_fold(part) for part in syllables.split('|')]
    if not all(parts):
        return None
    letters = ''.join(parts)
    if ours > theirs:
        cut = 0
        for part in parts[:-1]:
            cut += len(part)
            pair = letters[cut - 1 : cut + 1]
            if len(pair) == 2 and all(char in VOWELS for char in pair):
                return pair, letters[cut + 1 : cut + 2]
        return None
    offset = 0
    for part in parts:
        if len(part) >= 2 and all(char in VOWELS for char in part):
            end = offset + len(part)
            return part, letters[end : end + 1]
        offset += len(part)
    return None


def _fixed_diphthong(pair: str, following: str) -> bool:
    """Return whether a pair is a diphthong the language does not divide.

    `eu` and `ei` close with a letter that may instead be a consonant, and it is a consonant when
    a vowel follows it: the `Eu` of `Eurōque` is one syllable, but the `u` of `Euander` heads one,
    so a division that separates them there is a variant rather than an error.

    Args:
        pair: The two letters the division disagrees about.
        following: The letter after them, empty at the end of the word.

    Returns:
        True when the pair must stand as one nucleus.
    """
    from autoscanner.text import VOWELS

    if pair not in DIPHTHONGS:
        return False
    return not (pair[-1] in ('i', 'u') and following in VOWELS)


def _forgiven(record: dict[str, object]) -> bool:
    """Return whether a line's only disagreement is a vowel pair the corpus divides either way.

    A word may carry a synizesis the oracle does not use, or lack one it does, and the ear does not
    hear the difference: `Trōia` with two syllables where gold has three, `cui` with two where gold
    has one. That is forgiven when it is the only disagreement in the line and the pair involved is
    not a diphthong the language insists on. The line's last position is anceps and is left out of
    the comparison, as it is everywhere else in the report, so a line that differs only in a macron
    the oracle prints and we do not still counts as agreeing.

    Args:
        record: One line's record from the scanner's JSONL.

    Returns:
        True when every word agrees but one, and that one differs by a single syllable on a pair
        that may be divided either way.
    """
    gold = record.get('gold') or {}
    theirs = gold.get('words') or []
    words = record['words']
    if not theirs or len(theirs) != len(words):
        return False
    ours_all = ''.join(str(word['weights']) for word in words)
    gold_all = ''.join(str(marks) for marks in theirs)
    if len(gold_all) == len(ours_all) + 1 and gold_all.startswith(ours_all):
        # A hypermetric line hands its last syllable to the next verse, so the oracle counts one
        # more than we do and every position we claim matches: this is a notation, not a scansion.
        return True
    variants = 0
    for index, (word, marks) in enumerate(zip(words, theirs, strict=False)):
        mine = str(word['weights'])
        last = index == len(words) - 1
        if last:
            mine, marks = mine[:-1], marks[:-1]
        if mine == marks:
            continue
        found = _pair_in_question(str(word['syllables']), len(mine), len(marks))
        if found is None or _fixed_diphthong(*found):
            return False
        variants += 1
    return variants == 1


def _counted(cells: tuple[Cell, ...]) -> int:
    """Return how many syllables a source counts, leaving out the ones it elides.

    Args:
        cells: The source's cells.

    Returns:
        The number of cells that carry a position in the scansion.
    """
    return sum(1 for cell in cells if not cell.removed)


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
        f'  status  {record.status}   syllables ours {_counted(record.ours)}'
        f', gold {_counted(record.gold)}, pedecerto {_counted(record.ped or ())}'
    )
    out.append(f'  line    {record.text}')
    if record.status == 'unscannable':
        out.append('  note    no parse exists; the cells below are each word\'s cheapest reading')
    columns = _columns(record.ours, record.gold)
    for name, cells, slot in (('ours', record.ours, 0), ('gold', record.gold, 1)):
        if not cells:
            out.append(f'  {name:<7} (none)')
            continue
        marks, texts = _row(columns, cells, slot, width)
        out.append(f'  {name:<7} {marks}')
        out.append(f'  {"":<7} {texts}')
    out.append(f'  {"vs gold":<7} {_diff(columns, record.ours, record.gold, 1, width)}')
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


def summary(counters: Counter[str], sources: list[str]) -> list[str]:
    """Return the report's opening summary of the whole run.

    Args:
        counters: The counts gathered over every line.
        sources: What the report was built from, one line per source.

    Returns:
        The summary lines.
    """
    lines = counters['lines'] or 1
    out = ['Aeneid gap analysis', '']
    out.extend(sources)
    out.append('')
    out.append(f'  lines {counters["lines"]}, of which the scanner reports')
    for status in ('ok', 'hypermetric', 'partial', 'unscannable'):
        found = counters[f'status:{status}']
        out.append(f'    {status:<12} {found:6d}  {found / lines:8.4%}')
    out.append('')
    out.append('  agreement, counting the line-final anceps as free')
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
        description='Write a text report of where a scan of the Aeneid disagrees with its oracles.'
    )
    parser.add_argument('--scan', type=Path, default=sa.OUT, help='the scanner JSONL')
    parser.add_argument('--artefact', type=Path, default=sa.ARTEFACT)
    parser.add_argument('--pedecerto', type=Path, default=sa.PEDECERTO)
    parser.add_argument('--out', type=Path, default=DEFAULT_REPORT)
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
    args = parser.parse_args(argv)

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
            ours = ''.join(str(word['weights']) for word in record['words'])
            gold = str(record['gold']['marks'])
            second = ped_seq.get(key, '')
            counters['lines'] += 1
            counters[f'status:{record["status"]}'] += 1
            gold_ok = sa.agree(ours, gold)
            ped_ok = bool(second) and sa.agree(ours, second)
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
            elif sa.agree(gold, second):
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
            wanted = key in named if named else {
                'both': not (gold_ok and ped_ok),
                'gold': not gold_ok,
                'ped': not ped_ok,
                'neither': not (gold_ok or ped_ok) and not forgiven,
            }[args.kind]
            if wanted and len(chosen) < room:
                chosen.append(record)

    wanted_keys = {(str(record['book']), str(record['line'])) for record in chosen}
    gold_lines: dict[tuple[str, str], Line] = {}
    with (args.artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            poem = record['poem']
            if (poem['author'], poem['work']) != (sa.AUTHOR, sa.WORK):
                continue
            key = (str(poem.get('subwork') or '').split()[-1], str(record['line']['number']))
            if key in wanted_keys:
                gold_lines[key] = Line.from_dict(record['line'])

    header = [
        f'  scan      {args.scan}  (written {_when(args.scan)})',
        f'  artefact  {args.artefact / "gold.jsonl"}',
        f'  pedecerto {args.pedecerto}',
        f'  counts    {counts_dir if counts is not None else "not read"}',
        f'  names     {names_dir if names is not None else "not read"}',
        f'  kind      {args.kind}, showing {len(chosen)} of the lines that qualify',
    ]
    header.extend(_price_lines(meta, meta_path))
    blocks = summary(counters, header)
    for record in chosen:
        key = (str(record['book']), str(record['line']))
        cells = gold_cells(gold_lines[key])
        ped_here, ped_removed = ped_cells(ped.get(key, ()))
        blocks.extend(
            render(
                Record(
                    book=key[0],
                    number=key[1],
                    text=' '.join(str(word['text']) for word in record['words']),
                    status=str(record['status']),
                    marks=str(record['marks']),
                    ours=ours_cells(record),
                    gold=cells,
                    ped=ped_here if key in ped else None,
                    ped_removed=ped_removed,
                    licences=tuple(record.get('licences') or ()),
                    evidence=evidence_of(record, profiles, counts, names),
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

