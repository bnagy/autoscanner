"""Readings the project states outright, and a lexicon that answers with them instead.

Every other table in this directory is mined from the corpus or read from a dictionary. This one is
curated: a short list of forms whose quantity the sources we build from get wrong, or state twice,
where a verse makes the answer plain. It exists because the dictionaries are not authoritative for
every closed-class word — `non` never scans short, and the exclamation `ō` is not the letter — and
because correcting a dictionary by hand in one small file is easier to review than teaching the
builder which of its sources to distrust.

A form named here replaces the lexicon's readings rather than joining them, because a correction
that only adds a reading leaves the metre free to choose the wrong one at an anceps position.
"""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from autoscanner.quantity import Length, Lexicon, Reading


class CorrectionsError(Exception):
    """A corrections file states something the readers cannot use."""


@dataclass(frozen=True, slots=True)
class Correction:
    """One form, the lengths the project states for it, and where that statement comes from."""

    letters: str
    lengths: tuple[Length, ...]
    pos: str
    source: str


@dataclass(frozen=True, slots=True)
class Corrections:
    """The forms the project states outright."""

    entries: Mapping[str, Correction]

    def of(self, key: str) -> Correction | None:
        """Return the correction for a form.

        Args:
            key: The word's normalised letters.

        Returns:
            The correction, or None when the form is not named here.
        """
        return self.entries.get(key)

    @classmethod
    def load(cls, path: Path) -> Corrections:
        """Return the corrections a file states.

        Args:
            path: The TOML file to read.

        Returns:
            The corrections, empty when the file is not there.

        Raises:
            CorrectionsError: If an entry has no letters, an unknown length, or no source.
        """
        if not path.exists():
            return cls(entries={})
        with path.open('rb') as handle:
            document = tomllib.load(handle)
        entries: dict[str, Correction] = {}
        for raw in document.get('reading', []):
            lengths = tuple(Length(str(name)) for name in raw.get('lengths', ()))
            letters = str(raw.get('letters', ''))
            source = str(raw.get('source', ''))
            if not letters or not lengths or not source:
                raise CorrectionsError(f'{path}: an entry needs letters, a length and a source')
            entries[letters] = Correction(
                letters=letters,
                lengths=lengths,
                pos=str(raw.get('pos', '')),
                source=source,
            )
        return cls(entries=entries)


@dataclass(frozen=True, slots=True)
class CorrectedLexicon:
    """A lexicon that answers with the project's own statement for the forms it names."""

    lexicon: Lexicon
    corrections: Corrections

    @property
    def entries(self) -> Mapping[str, tuple[Reading, ...]]:
        """Return the lexicon's own entries, for the enclitic index.

        Returns:
            The lexicon's entries, unchanged.
        """
        return self.lexicon.entries

    def readings(self, key: str) -> tuple[Reading, ...]:
        """Return the readings that apply to a form.

        Args:
            key: The word's normalised letters.

        Returns:
            The project's own reading when the form is named in the corrections file, and the
            lexicon's readings otherwise.
        """
        correction = self.corrections.of(key)
        if correction is None:
            return self.lexicon.readings(key)
        return (
            Reading(
                lemma=key,
                pos=correction.pos,
                tags=(),
                lengths=correction.lengths,
                source='corrections',
                evidence=correction.source,
            ),
        )
