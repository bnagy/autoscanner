"""Reader for the hypotactic JSON gold corpus.

Works nest differently from one another: some carry their poems directly under a work
key, others add a level for the book. Two keys are spelled with the older 'metre' form
and are normalised on the way in. Nothing is dropped: keys the model does not use are
ignored, and marks the model does not use are preserved in each syllable's raw string.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeAlias

from autoscanner.corpus.labels import (
    normalise_label,
    parse_features,
    parse_resolution,
    parse_weight,
)
from autoscanner.model import (
    Line,
    LineFlag,
    Poem,
    Provenance,
    Segment,
    Syllable,
    Word,
)

#: Optional line keys that record position in the work rather than verse content.
STRUCTURE_KEYS: tuple[str, ...] = (
    'stanza', 'prologue', 'chorus', 'scene', 'subchorus', 'distich', 'preface',
)

CONTENT_KEYS: tuple[str, ...] = ('poem content', 'lines', 'content')
METER_KEYS: tuple[str, ...] = ('poem metre', 'poem meter', 'metre', 'meter')

#: A decoded JSON object, before any checking.
Json: TypeAlias = dict[str, Any]


@dataclass(frozen=True, slots=True)
class Document:
    """One source file: an author, their poems, and where the file came from."""

    author: str
    poems: tuple[Poem, ...]
    provenance: Provenance


def sha256_of(path: Path) -> str:
    """Return the SHA-256 digest of a file.

    Args:
        path: The file to digest.

    Returns:
        The digest as lowercase hexadecimal.
    """
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def read_document(path: Path) -> Document:
    """Read one author file into a document.

    Args:
        path: A JSON file from the hypotactic export.

    Returns:
        The author, their poems, and the file's provenance.

    Raises:
        ValueError: If the file does not describe exactly one author.
    """
    data = json.loads(path.read_text(encoding='utf-8'))
    authors = [key for key, value in data.items() if isinstance(value, dict)]
    if len(authors) != 1:
        raise ValueError(f'{path}: expected one author, found {len(authors)}')
    author = authors[0]
    poems: list[Poem] = []
    for work, works in data[author].items():
        poems.extend(_poems_in_work(author, work, works))
    return Document(author, tuple(poems), Provenance(path.name, sha256_of(path)))


def _poems_in_work(author: str, work: str, works: object) -> Iterator[Poem]:
    """Yield the poems of one work, whether or not it nests by book.

    A work either carries its poems directly, or holds one key per book, each of which
    carries them. The inner key becomes the subwork.
    """
    if not isinstance(works, dict):
        return
    if 'poems' in works:
        yield from _poems_from_list(author, work, None, works['poems'])
        return
    for key, value in works.items():
        if isinstance(value, dict) and 'poems' in value:
            yield from _poems_from_list(author, work, str(key), value['poems'])
        elif isinstance(value, list):
            yield from _poems_from_list(author, work, str(key), value)


def _poems_from_list(
    author: str, work: str, subwork: str | None, poems: object
) -> Iterator[Poem]:
    """Yield poems from a list of poem mappings."""
    if not isinstance(poems, list):
        return
    for poem in poems:
        if not isinstance(poem, dict):
            continue
        lines = _content(poem)
        yield Poem(
            author=author,
            work=work,
            subwork=subwork,
            number=str(poem.get('poem number', '')),
            title=str(poem.get('poem title', '') or ''),
            meter=normalise_label(str(_first(poem, METER_KEYS) or '')),
            lines=tuple(
                _line_from_dict(line, index) for index, line in enumerate(lines)
            ),
        )


def _first(data: Json, keys: tuple[str, ...]) -> object:
    """Return the first present value among *keys*."""
    for key in keys:
        if key in data:
            return data[key]
    return None


def _content(poem: Json) -> list[Json]:
    """Return a poem's lines."""
    value = _first(poem, CONTENT_KEYS)
    if not isinstance(value, list):
        return []
    return [line for line in value if isinstance(line, dict)]


def _line_from_dict(data: Json, index: int) -> Line:
    """Build one line from its source mapping."""
    meter = normalise_label(str(_first(data, ('metre', 'meter')) or ''))
    segments = tuple(_segment_from_dict(segment) for segment in data.get('segments', []))
    flags: list[LineFlag] = []
    if meter.startswith('incert'):
        flags.append(LineFlag.INCERTUM)
    if _marked(segments, 'hypermetric'):
        flags.append(LineFlag.HYPERMETRIC)
    if _has_defect(segments):
        flags.append(LineFlag.SOURCE_DEFECT)
    structure = tuple(
        (key, str(data[key])) for key in STRUCTURE_KEYS if key in data
    )
    return Line(
        index=index,
        number=str(data.get('line number', '')),
        meter=meter,
        segments=segments,
        structure=structure,
        flags=tuple(flags),
    )


def _segment_from_dict(data: Json) -> Segment:
    """Build one segment from its source mapping."""
    words = tuple(_word_from_dict(word) for word in data.get('words', []))
    return Segment(speaker=str(data.get('speaker', '') or ''), words=words)


def _word_from_dict(data: Json) -> Word:
    """Build one word from its source mapping."""
    syllables = tuple(_syllable_from_dict(s) for s in data.get('syllables', []))
    return Word(text=str(data.get('text', '')), syllables=syllables)


def _syllable_from_dict(data: Json) -> Syllable:
    """Build one syllable from its source mapping."""
    raw = str(data.get('features', '') or '')
    return Syllable(
        text=str(data.get('text', '')),
        weight=parse_weight(data.get('length', '')),
        resolution=parse_resolution(data.get('resolution', '')),
        features=parse_features(raw),
        raw_features=raw,
    )


def _marked(segments: tuple[Segment, ...], token: str) -> bool:
    """Return whether any syllable carries *token* in its raw feature string."""
    return any(
        token in syllable.raw_features
        for segment in segments
        for word in segment.words
        for syllable in word.syllables
    )


def _letters(text: str) -> str:
    """Return the letters of *text*, case-folded, so spellings can be compared."""
    return ''.join(ch for ch in text if ch.isalpha()).casefold()


def _has_defect(segments: tuple[Segment, ...]) -> bool:
    """Return whether any word's syllables fail to spell that word.

    Punctuation is ignored on both sides, so a word whose syllables simply omit its
    trailing comma is not a defect. A word whose syllables are missing letters, or which
    has letters doubled at a boundary, is: the source has lost or duplicated a syllable,
    and no scanner can recover the right answer from what is recorded.
    """
    for segment in segments:
        for word in segment.words:
            spelled = ''.join(syllable.text for syllable in word.syllables)
            if _letters(word.text) != _letters(spelled):
                return True
    return False
