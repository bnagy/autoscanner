"""Shared corpus reading, pricing, record and second-oracle helpers.

The poem-driven scanner and the report tools share one implementation of corpus reading, pricing,
record construction and second-oracle comparison.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from decoder import Scan
from lattice import Option, Token, token_of
from reader import slug

from autoscanner import prices
from autoscanner.evaluate import strip_macra
from autoscanner.marks import gold_marks, marks_of
from autoscanner.model import Line, Weight, canonical_title
from autoscanner.oracles import PedecertoWord, agree, load_pedecerto

__all__ = [
    'ARTEFACT',
    'AUTHOR',
    'PEDECERTO',
    'PRICE_NAMES',
    'STRIP_MACRA',
    'WORK',
    'agree',
    'align',
    'book_of',
    'default_pedecerto',
    'gold_marks',
    'gold_words',
    'input_text',
    'is_work',
    'load_pedecerto',
    'marks_of',
    'poem_title',
    'price_table',
    'read_lines',
    'scan_path',
    'slug',
    'token_of',
]

#: The default work the original experiment ran on.
AUTHOR, WORK = 'Vergil', 'Aeneid'
ARTEFACT = Path('artefacts/gold')
PEDECERTO = Path('datasets/allpedecertoscans/VERG-aene.xml')


def is_work(poem: Mapping[str, object], author: str, work: str) -> bool:
    """Return whether a poem belongs to the work asked for.

    The corpus files a long work two ways. Vergil's *Aeneid* is one work carrying numbered
    subworks, and Juvenal's *Satires* is sixteen works whose names carry the number, so a work
    asked for by name also claims the works filed under that name with a number after it.

    Args:
        poem: The poem record's ``poem`` field.
        author: The author asked for.
        work: The work asked for, as the corpus names it.

    Returns:
        True when the poem belongs to that author and work.
    """
    if str(poem.get('author') or '') != author:
        return False
    named = str(poem.get('work') or '')
    return named == work or named.startswith(f'{work} ')


def book_of(poem: Mapping[str, object]) -> str:
    """Return the book a poem belongs to, as the corpus files it.

    The number sits in the subwork where the work carries one and in the work's own name where it
    does not, so the book is the last word of whichever field holds it. A work of many poems files
    every poem under the work's own name and restarts the line numbers at each, so where neither
    field carries a number the poem's own number is the book the records key on.

    Args:
        poem: The poem record's ``poem`` field.

    Returns:
        The book's label, which is the last word of the field that carries the number, or the
        poem's number where that field is the work's bare name.
    """
    label = str(poem.get('subwork') or poem.get('work') or '')
    words = label.split()
    book = words[-1] if words else ''
    if not poem.get('subwork') and book == str(poem.get('work') or '') and poem.get('number'):
        return str(poem['number'])
    return book


def poem_title(poem: Mapping[str, object]) -> str:
    """Return the canonical title of a poem record.

    The book number is read from the subwork when the corpus gives one, and otherwise from a
    numeric suffix on the work name, as ``canonical_title`` states. The register keys a poem by its
    author and this title, so the two books of Odes or the two sections of Epodes 16 no longer
    collide.

    Args:
        poem: The poem record's ``poem`` field.

    Returns:
        The canonical title, such as ``Odes 1.1`` or ``Epodes 16``.
    """
    subwork = str(poem.get('subwork') or '').strip()
    words = subwork.split()
    book = words[-1] if words else ''
    return canonical_title(
        str(poem.get('work') or ''),
        book or None,
        str(poem.get('number') or ''),
        str(poem.get('title') or ''),
    )


def scan_path(work: str) -> Path:
    """Return where a scan of *work* is written.

    Args:
        work: The work, as the gold corpus names it.

    Returns:
        The path under `artefacts/`, which is gitignored because a scan quotes its oracle.
    """
    return Path('artefacts') / f'{slug(work)}-scan.jsonl'


def default_pedecerto(author: str, work: str) -> Path | None:
    """Return the second oracle for a work, or nothing when the caller has to name one.

    Pedecerto stems its files by its own author abbreviations, `VERG-aene` for Vergil's *Aeneid*
    and `IVV-satu` for Juvenal's *Satires*, which do not follow from the names the gold corpus
    files a work under. So only the default work has a known oracle, and anything else says which.

    Args:
        author: The author the gold artefact files the work under.
        work: The work, as the corpus names it.

    Returns:
        The pedecerto file this experiment was built on, or None for another work.
    """
    return PEDECERTO if (author, work) == (AUTHOR, WORK) else None


OUT = scan_path(WORK)

#: Whether the text a run scans is stripped of its macra before a word is read.
#:
#: The corpora print macra on half their words and a verse scanned in earnest will not have them, so
#: a figure taken with them is a figure about a text nobody has. They are used to compile corpus
#: statistics, where the corpus's own marks are evidence about the language, and never to scan with:
#: the mark is stripped here and the flag exists only so that the ablation can be measured.
STRIP_MACRA = True


def input_text(text: str) -> str:
    """Return a word as a run is to read it, which is without its macra unless asked otherwise.

    Args:
        text: The word as the corpus prints it.

    Returns:
        The same letters, with a long vowel written plain.
    """
    return strip_macra(text) if STRIP_MACRA else text

#: The prices the decoder charged, under the names the module holds them. A price is neither
#: evidence nor code: it says how much a reading the meter would rather not see costs, so two runs
#: at different prices are two experiments, and the records have to say which one they belong to.
#: `--count-penalty` sets one of these from the command line, which is exactly why the artefact
#: records all of them rather than the ones that were passed.
PRICE_NAMES: tuple[str, ...] = (
    'SPONDAIC_COST',
    'ELISION_COST',
    'HIATUS_COST',
    'CORREPTION_COST',
    'CONSONANTAL_ONSET_COST',
    'CONSONANTAL_U_COST',
    'CONSONANTAL_I_COST',
    'JOIN_COST',
    'SYNIZESIS_COST',
    'VHV_SYNIZESIS_COST',
    'NONIDENTICAL_H_SYNIZESIS_COST',
    'IONIC_MINORE_COST',
    'SYNCOPATED_COST',
    'COUNT_PENALTY',
    'DIVISION_PENALTY',
    'UNSUPPORTED_LONG_COST',
    'CAESURA_COST',
    'THIRD_FOOT_CAESURA',
    'SOFT_POSITION_COST',
    'COMPRESSION_COST',
    'HYPERMETRIC_COST',
    'HYPERMETRIC_OTHER_COST',
    'FRAGMENT_COST',
    'LEMMA_SHARE_COST',
    'SAPPHIC_LIGHT_FOURTH_COST',
)


def price_table() -> dict[str, int]:
    """Return the price table a run is charged at.

    Returns:
        Every price the scanner applies to a reading, keyed by the constant that holds it.
    """
    return {
        name: int(getattr(prices, name)) for name in PRICE_NAMES
    }


def gold_words(line: Line) -> list[tuple[str, ...]]:
    """Return each word's weights as gold gives them, with elided syllables dropped.

    Args:
        line: The verse.

    Returns:
        One string of ``S`` and ``w`` per word.
    """
    return [
        ''.join(
            'S' if syllable.weight is Weight.LONG else 'w'
            for syllable in word.syllables
            if syllable.weight in (Weight.LONG, Weight.SHORT)
        )
        for word in line.words
    ]


def align(ours: list[str], theirs: list[str]) -> list[tuple[int, int]]:
    """Return the pairs of words two lines spell the same way.

    Pedecerto prints its own orthography, so a word is aligned only when its letters match
    exactly; anything else is left out of the comparison rather than guessed at.

    Args:
        ours: The letters of the artefact's words.
        theirs: The letters of pedecerto's words.

    Returns:
        ``(index in ours, index in theirs)`` for each word that matches.
    """
    import difflib

    pairs = []
    matcher = difflib.SequenceMatcher(a=ours, b=theirs, autojunk=False)
    for block in matcher.get_matching_blocks():
        for offset in range(block.size):
            pairs.append((block.a + offset, block.b + offset))
    return pairs


def _compare(ours: str, theirs: str) -> tuple[int, int, bool]:
    """Compare two weight strings for one word.

    Args:
        ours: The scanned weights of the word.
        theirs: The oracle's weights, in which ``x`` accepts either reading.

    Returns:
        The agreeing positions, the disagreeing ones, and whether the counts matched at all.
    """
    if len(ours) != len(theirs):
        return 0, 0, False
    same = sum(1 for left, right in zip(ours, theirs, strict=True) if right == 'x' or left == right)
    return same, len(ours) - same, True


def _clitic(rules: Sequence[str]) -> dict[str, str] | None:
    """Return the enclitic split a reading records, if it records one.

    A token that carries an enclitic is read as two words, and the reading says which two so that
    the record carries the split rather than only the lengths it produced.

    Args:
        rules: The tags the chosen reading carries.

    Returns:
        The host and the clitic it was read with, or None when the token was read whole.
    """
    for rule in rules:
        if rule.startswith('clitic:'):
            host, _, clitic = rule[len('clitic:') :].partition('+')
            return {'host': host, 'clitic': clitic}
    return None


def _word(token: Token, option: Option | None, chosen: bool) -> dict[str, Any]:
    """Return one word of a line's record.

    Args:
        token: The word as the scanner read it.
        option: The reading chosen for it, or None when the line has none.
        chosen: Whether *option* belongs to a parse of the line. When it does not, it is the
            word's cheapest reading and the record says so rather than passing it off as a
            scansion.

    Returns:
        The word's record, ready to serialise. A syllable text spells a consonantal `i` or `u`
        `j` or `v`, as the corpus spells them, so the record states the role the division chose.
    """
    if option is None:
        return {
            'text': token.text,
            'chosen': False,
            'syllables': '',
            'weights': '',
            'cost': 0,
            'elision': None,
            'clitic': None,
        }
    elision = option.elision
    return {
        'text': token.text,
        'chosen': chosen,
        'syllables': '|'.join(option.syllables),
        'weights': marks_of(option.weights),
        'cost': option.cost,
        'clitic': _clitic(option.rules),
        'elision': None
        if elision is None
        else {
            'kind': elision.kind.value,
            'onset': elision.onset,
            'residual': elision.residual,
            'break': elision.break_at,
        },
    }


def _record(
    book: str,
    line: Line,
    scan: Scan,
    tokens: list[Token],
    ped: tuple[PedecertoWord, ...] | None,
) -> dict[str, Any]:
    """Build the JSON record of one scanned line.

    Args:
        book: The book the line belongs to.
        line: The verse.
        scan: What the scanner made of it.
        tokens: The line's words, as the scanner read them.
        ped: Pedecerto's words for the line, or None when it has none.

    Returns:
        The record, ready to serialise.
    """
    ours_words = [marks_of(option.weights) for option in scan.options]
    if len(ours_words) != len(tokens):
        ours_words = [''] * len(tokens)
    gold = gold_words(line)
    record: dict[str, Any] = {
        'book': book,
        'line': line.number,
        'status': scan.status,
        'note': scan.note,
        'licences': list(scan.licences),
        'path': scan.path,
        'spondaic': scan.spondaic,
        'cost': scan.cost,
        'syllables': scan.syllables,
        'marks': scan.marks,
        'extra': scan.extra,
        'feet': list(scan.feet),
        'metra': list(scan.metra),
        'reached': scan.reached,
        'words': [
            _word(token, scan.options[index] if index < len(scan.options) else None, scan.path)
            for index, token in enumerate(tokens)
        ],
        'gold': {
            'marks': gold_marks(line),
            'words': gold,
            'same_length': len(ours_words) == len(gold),
        },
        'pedecerto': None,
    }
    if scan.others:
        record['alternatives'] = [
            {
                'cost': other.cost,
                'marks': other.marks,
                'words': [
                    _word(token, other.options[index] if index < len(other.options) else None, True)
                    for index, token in enumerate(tokens)
                ],
            }
            for other in scan.others
        ]
    if ped is None:
        return record
    pairs = align([token.letters for token in tokens], [word.letters for word in ped])
    same_marks = different_marks = mismatch = 0
    both = ours_only = ped_only = 0
    for mine, theirs in pairs:
        same, different, matched = _compare(ours_words[mine], ped[theirs].marks)
        if not matched:
            mismatch += 1
        else:
            same_marks += same
            different_marks += different
        elided = (
            mine < len(scan.options) and scan.options[mine].elision is not None
        )
        figure = ped[theirs].mf
        if elided and figure in ('SY', 'PE'):
            both += 1
        elif elided:
            ours_only += 1
        elif figure in ('SY', 'PE'):
            ped_only += 1
    record['pedecerto'] = {
        'marks': ''.join(word.marks for word in ped),
        'words': len(pairs),
        'agree': same_marks,
        'disagree': different_marks,
        'count_mismatch': mismatch,
        'elision_both': both,
        'elision_ours_only': ours_only,
        'elision_ped_only': ped_only,
    }
    return record


def read_lines(
    artefact: Path, limit: int, book: str | None, author: str, work: str
) -> list[tuple[str, Line]]:
    """Read the verses of one work from the gold artefact.

    Args:
        artefact: The directory holding ``gold.jsonl``.
        limit: How many lines to read, or 0 for all of them.
        book: A book number to restrict the run to, or None for every book.
        author: The author the work is filed under.
        work: The work to read, as the corpus names it.

    Returns:
        Each verse with the book it belongs to, in artefact order.
    """
    out: list[tuple[str, Line]] = []
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            poem = record['poem']
            if not is_work(poem, author, work):
                continue
            number = book_of(poem)
            if book is not None and number != book:
                continue
            out.append((number, Line.from_dict(record['line'])))
            if limit and len(out) >= limit:
                break
    return out
