"""What the corpus says about a word's final syllable, and a lexicon that listens to it.

The table is mined by `spike/mine_finals.py` from the occurrences where position cannot be doing the
work, so an entry is evidence about the word's own final vowel rather than about the line. It
is read in the order the table was written: the form's own counts first, and the ending behind
them for a form the corpus barely shows.

A form with enough observations and a clear majority settles the vowel; a form that the corpus shows
both ways leaves both lengths standing, so the metre chooses and nothing is invented.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from autoscanner.quantity import Length, Lexicon, Reading

#: How many observations a key needs before it may settle a length on its own.
ENOUGH = 3

#: The share one length must hold for the other to be dropped.
DECISIVE = 0.9

#: The vowels, so that a form's slots can be counted without the `u` of `qu`.
VOWELS = frozenset('aeiouy')


@dataclass(frozen=True, slots=True)
class FinalsEntry:
    """What the corpus says about one form's or one ending's final syllable."""

    key: str
    light: int
    heavy: int

    @property
    def tokens(self) -> int:
        """Return how many occurrences the entry rests on.

        Returns:
            The number of clean occurrences counted.
        """
        return self.light + self.heavy

    @property
    def light_share(self) -> float:
        """Return the share of the occurrences that are light.

        Returns:
            The share, or zero when the corpus has nothing for the key.
        """
        return self.light / self.tokens if self.tokens else 0.0


class FinalsError(Exception):
    """A finals artefact is malformed."""


@dataclass(frozen=True, slots=True)
class Finals:
    """The corpus's record of final syllables, by form and by ending."""

    forms: Mapping[str, FinalsEntry]
    endings: Mapping[str, FinalsEntry]

    def lengths(self, form: str, endings: bool = True) -> tuple[Length, ...]:
        """Return the lengths the corpus licenses for a form's final vowel.

        Args:
            form: The word's normalised letters.
            endings: Whether the ending may answer when the form has no entry of its own.

        Returns:
            One length when a key is decisive, two when the corpus shows the form both ways, and
            none when there is no evidence for the form or its ending.
        """
        entry = self.forms.get(form)
        if entry is None and endings:
            entry = self.endings.get(form[-2:])
        if entry is None:
            return ()
        if entry.tokens >= ENOUGH:
            if entry.light_share >= DECISIVE:
                return (Length.SHORT,)
            if entry.light_share <= 1 - DECISIVE:
                return (Length.LONG,)
        return (Length.SHORT, Length.LONG)

    @classmethod
    def load(cls, path: Path) -> Finals:
        """Return the table an artefact directory holds.

        Args:
            path: The directory holding ``finals.jsonl``.

        Returns:
            The table, empty when the directory holds no artefact.

        Raises:
            FinalsError: If a record is malformed or a key repeats.
        """
        forms: dict[str, FinalsEntry] = {}
        endings: dict[str, FinalsEntry] = {}
        source = path / 'finals.jsonl'
        if not source.exists():
            return cls(forms={}, endings={})
        with source.open(encoding='utf-8') as handle:
            for number, raw in enumerate(handle, start=1):
                record = json.loads(raw)
                try:
                    entry = FinalsEntry(
                        key=str(record['key']),
                        light=int(record['light']),
                        heavy=int(record['heavy']),
                    )
                    kind = str(record['kind'])
                except (KeyError, TypeError, ValueError) as error:
                    raise FinalsError(f'{source}:{number} is malformed: {raw!r}') from error
                table = forms if kind == 'form' else endings
                if entry.key in table:
                    raise FinalsError(f'{source}:{number} repeats {entry.key!r}')
                table[entry.key] = entry
        return cls(forms=forms, endings=endings)


def _slots(letters: str) -> int:
    """Return how many vowel slots a form has, the `u` of `qu` excluded.

    Args:
        letters: The form's normalised letters.

    Returns:
        The number of vowels a reading must state a length for.
    """
    return sum(
        1
        for index, char in enumerate(letters)
        if char in VOWELS and not (char == 'u' and index and letters[index - 1] == 'q')
    )


@dataclass(frozen=True, slots=True)
class FinalsLexicon:
    """A lexicon that also answers with the corpus's evidence about a word's final vowel."""

    lexicon: Lexicon
    finals: Finals

    @property
    def entries(self) -> Mapping[str, tuple[Reading, ...]]:
        """Return the lexicon's own entries, for the enclitic index.

        Returns:
            The lexicon's entries, unchanged.
        """
        return self.lexicon.entries

    def readings(self, key: str) -> tuple[Reading, ...]:
        """Return the lexicon's readings and the ones the final-syllable table licenses.

        Args:
            key: The word's normalised letters.

        Returns:
            The lexicon's own readings, and a reading built from the final-syllable table when
            the lexicon has nothing for the word at all.
        """
        base = self.lexicon.readings(key)
        if base:
            return base
        lengths = self.finals.lengths(key, endings=False)
        slots = _slots(key)
        if len(lengths) != 1 or not slots:
            return base
        return tuple(
            Reading(
                lemma='',
                pos='',
                tags=(),
                lengths=(*[Length.UNKNOWN] * (slots - 1), length),
                evidence='final',
                provisional=True,
            )
            for length in lengths
        )

