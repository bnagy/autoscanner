"""Typed domain model for gold scansion data.

The model is immutable and lossless. Every field the project uses is represented
explicitly, and anything the project does not model is preserved verbatim, so that a
reader can be corrected without going back to the corpus.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any


def canonical_title(work: str, book: str | None, number: str, title: str = "") -> str:
    """Return the standard title of a poem, as the syntax-danger corpus names it.

    The title is the work, then the book number when the work has one, then the poem number
    separated by a full stop when both are present. A work whose name carries its book number
    (``Satires 1``) is split into work and book, so the result is ``Satires 1.1``. With no number,
    a book title or the corpus poem title is used; with none of them, the work alone is returned.

    Args:
        work: The work's name in the corpus.
        book: The book number, or None when the work has no book division.
        number: The poem number within the work or book, or the empty string.
        title: The corpus poem title, used only when there is no number or book.

    Returns:
        A canonical title such as ``Odes 1.1``, ``Poems 64`` or ``AETNA``.
    """
    work = str(work or "").strip()
    book_text = str(book or "").strip()
    number_text = str(number or "").strip()
    title_text = str(title or "").strip()
    if not book_text:
        parts = work.rsplit(" ", 1)
        if len(parts) == 2 and parts[1].isdigit():
            work, book_text = parts[0].strip(), parts[1]
    if number_text:
        if book_text:
            return f"{work} {book_text}.{number_text}"
        return f"{work} {number_text}"
    if book_text:
        return f"{work} {book_text}"
    if title_text:
        return title_text
    return work


class Weight(StrEnum):
    """How a syllable is scanned."""

    LONG = "long"
    SHORT = "short"
    ELIDED = "elided"
    UNKNOWN = "unk"


class Resolution(StrEnum):
    """Whether a syllable is one half of a resolved pair."""

    NONE = ""
    FIRST = "1"
    SECOND = "2"


class Feature(StrEnum):
    """Marked departures from the expected treatment of a syllable.

    Only marks that change the analysis are modelled. Tokens that explain *why* a
    syllable has its weight are kept in ``Syllable.raw_features`` instead.
    """

    SYNIZESIS = "synizesis"
    HIATUS = "hiatus"
    BREVIS_BREVIANS = "brevis_brevians"
    SYSTOLE = "systole"
    DIASTOLE = "diastole"
    CORREPTION = "correption"


class LineFlag(StrEnum):
    """Verse-level conditions separated out in evaluation."""

    INCERTUM = "incertum"
    HYPERMETRIC = "hypermetric"
    SOURCE_DEFECT = "source_defect"


@dataclass(frozen=True, slots=True)
class Syllable:
    """One syllable of a word, with its weight and its marks."""

    text: str
    weight: Weight
    resolution: Resolution = Resolution.NONE
    features: tuple[Feature, ...] = ()
    raw_features: str = ""

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-ready mapping of this syllable.

        Returns:
            A mapping with string keys, ready to serialise.
        """
        return {
            "text": self.text,
            "weight": self.weight.value,
            "resolution": self.resolution.value,
            "features": [feature.value for feature in self.features],
            "raw_features": self.raw_features,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Syllable:
        """Build a syllable from its mapping form.

        Args:
            data: A mapping in the form produced by :meth:`as_dict`.

        Returns:
            The syllable that mapping describes.
        """
        return cls(
            text=data["text"],
            weight=Weight(data["weight"]),
            resolution=Resolution(data["resolution"]),
            features=tuple(Feature(name) for name in data["features"]),
            raw_features=data["raw_features"],
        )


@dataclass(frozen=True, slots=True)
class Word:
    """A word as the source spells it, with its syllables."""

    text: str
    syllables: tuple[Syllable, ...]

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-ready mapping of this word.

        Returns:
            A mapping with string keys, ready to serialise.
        """
        return {"text": self.text, "syllables": [s.as_dict() for s in self.syllables]}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Word:
        """Build a word from its mapping form.

        Args:
            data: A mapping in the form produced by :meth:`as_dict`.

        Returns:
            The word that mapping describes.
        """
        return cls(
            text=data["text"],
            syllables=tuple(Syllable.from_dict(s) for s in data["syllables"]),
        )


@dataclass(frozen=True, slots=True)
class Segment:
    """A stretch of verse attributed to one speaker within a line."""

    speaker: str
    words: tuple[Word, ...]

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-ready mapping of this segment.

        Returns:
            A mapping with string keys, ready to serialise.
        """
        return {"speaker": self.speaker, "words": [w.as_dict() for w in self.words]}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Segment:
        """Build a segment from its mapping form.

        Args:
            data: A mapping in the form produced by :meth:`as_dict`.

        Returns:
            The segment that mapping describes.
        """
        return cls(
            speaker=data["speaker"],
            words=tuple(Word.from_dict(w) for w in data["words"]),
        )


@dataclass(frozen=True, slots=True)
class Line:
    """One verse.

    ``index`` is the identity: source line numbers repeat within a poem and may carry
    letters, so they are labels rather than keys.
    """

    index: int
    number: str
    meter: str
    segments: tuple[Segment, ...]
    structure: tuple[tuple[str, str], ...] = ()
    flags: tuple[LineFlag, ...] = ()

    @property
    def words(self) -> tuple[Word, ...]:
        """Return every word of the line, in order, across its segments.

        Returns:
            The words of all segments, concatenated.
        """
        return tuple(word for segment in self.segments for word in segment.words)

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-ready mapping of this line.

        Returns:
            A mapping with string keys, ready to serialise.
        """
        return {
            "index": self.index,
            "number": self.number,
            "meter": self.meter,
            "segments": [s.as_dict() for s in self.segments],
            "structure": [[name, value] for name, value in self.structure],
            "flags": [flag.value for flag in self.flags],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Line:
        """Build a line from its mapping form.

        Args:
            data: A mapping in the form produced by :meth:`as_dict`.

        Returns:
            The line that mapping describes.
        """
        return cls(
            index=int(data["index"]),
            number=str(data["number"]),
            meter=str(data["meter"]),
            segments=tuple(Segment.from_dict(s) for s in data["segments"]),
            structure=tuple((str(name), str(value)) for name, value in data["structure"]),
            flags=tuple(LineFlag(name) for name in data["flags"]),
        )


@dataclass(frozen=True, slots=True)
class Poem:
    """A poem, or the whole of a short work.

    ``meter`` is the label the poem carries, which may be a group label such as
    ``elegy``; ``Line.meter`` is the label for an individual verse.
    """

    author: str
    work: str
    number: str
    title: str
    meter: str
    lines: tuple[Line, ...]
    subwork: str | None = None

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-ready mapping of this poem.

        Returns:
            A mapping with string keys, ready to serialise.
        """
        return {
            "author": self.author,
            "work": self.work,
            "subwork": self.subwork,
            "number": self.number,
            "title": self.title,
            "meter": self.meter,
            "lines": [line.as_dict() for line in self.lines],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Poem:
        """Build a poem from its mapping form.

        Args:
            data: A mapping in the form produced by :meth:`as_dict`.

        Returns:
            The poem that mapping describes.
        """
        return cls(
            author=str(data["author"]),
            work=str(data["work"]),
            subwork=data.get("subwork"),
            number=str(data["number"]),
            title=str(data["title"]),
            meter=str(data["meter"]),
            lines=tuple(Line.from_dict(line) for line in data["lines"]),
        )


@dataclass(frozen=True, slots=True)
class Provenance:
    """Where a poem came from, so that an artefact can be audited."""

    source_file: str
    source_sha256: str

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-ready mapping of this provenance record.

        Returns:
            A mapping with the source file name and its digest.
        """
        return {"source_file": self.source_file, "source_sha256": self.source_sha256}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Provenance:
        """Build a provenance record from its mapping form.

        Args:
            data: A mapping in the form produced by :meth:`as_dict`.

        Returns:
            The provenance record that mapping describes.
        """
        return cls(
            source_file=str(data["source_file"]),
            source_sha256=str(data["source_sha256"]),
        )
