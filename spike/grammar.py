r"""Price a reading against what a tagger says the word in front of us is.

The lexicon states a part of speech and a lemma for most readings, and cannot say which of them is
the word on this line: `uis` is the noun `uīs` and the verb `uis`, and only the sentence decides.
A tagger reads the sentence and says, and this module turns that into two charges. A reading whose
last vowel's length the corpus's record contradicts for a word of this part of speech, case, number,
and inflection class pays one; a reading whose lemma is not the lemma the tagger gives pays another.

The table is mined over a work other than the one it is used to scan, so it arrives as knowledge of
the language rather than as a memory of the answers, and the parse is read per token, which is the
part a table cannot do: the case of the word on this line, not of the form in general.
"""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path

from autoscanner.quantity import Length, Lexicon, Reading

#: The vowel letters, so that a reading's slot can be named by the letter it states a length for.
VOWELS = frozenset('aeiouy')


def letters(text: str) -> str:
    """Return a word's letters, without case, macra or punctuation.

    Args:
        text: The word as printed.

    Returns:
        The letters the lexicon keys a reading by.
    """
    flat = unicodedata.normalize('NFD', text.lower())
    return ''.join(char for char in flat if char.isalpha() and not unicodedata.combining(char))

#: How many occurrences a key needs before it may price anything, and how much of them must agree.
CASE_ENOUGH = 5
CASE_SHARE = 0.9


@dataclass(frozen=True, slots=True)
class CaseRecord:
    """What the corpus shows for one grammatical situation."""

    length: Length | None
    tokens: int
    share: float


@dataclass(frozen=True, slots=True)
class Cases:
    """The length of a word's last vowel, by what the syntax says the word is."""

    entries: Mapping[tuple[str, ...], CaseRecord]

    def of(self, key: tuple[str, ...]) -> Length | None:
        """Return the length the corpus shows for a key, where it is decisive.

        Args:
            key: The features and the word's final letter, as the artefact states them.

        Returns:
            Long or short, or None where the corpus is silent, thin or split.
        """
        record = self.entries.get(key)
        if record is None or record.tokens < CASE_ENOUGH or record.share < CASE_SHARE:
            return None
        return record.length

    @classmethod
    def load(cls, path: Path) -> Cases:
        """Return the table a directory holds.

        Args:
            path: The directory holding ``case.jsonl``.

        Returns:
            The table, empty when the directory holds no artefact.
        """
        entries: dict[tuple[str, ...], CaseRecord] = {}
        source = path / 'case.jsonl'
        if not source.exists():
            return cls(entries=entries)
        with source.open(encoding='utf-8') as handle:
            for raw in handle:
                record = json.loads(raw)
                key = tuple(str(part) for part in record['key'])
                trials = int(record['tokens'])
                entries[key] = CaseRecord(
                    length=Length(str(record['length'])),
                    tokens=trials,
                    share=float(record['share']),
                )
        return cls(entries=entries)


@dataclass
class Informed:
    """A lexicon that prices a reading against what the syntax says the word is.

    ``hints`` is the line being scanned: for each form on it, the features the tagger gave it. It is
    set by the reader's caller rather than passed through the lexicon, because a lexicon is asked
    about a form and not about a place in a line. A line that uses one form twice, each way, keeps
    the first, which is a limit of this shape rather than a property of the evidence.
    """

    inner: Lexicon
    cases: Cases
    charge: int = 0
    lemma_charge: int = 0
    hints: dict[str, tuple[str, tuple[str, ...]]] = field(default_factory=dict)

    @property
    def entries(self) -> Mapping[str, tuple[Reading, ...]]:
        """Return the lexicon's own entries, for the enclitic index.

        Returns:
            The entries, unchanged.
        """
        return self.inner.entries

    def readings(self, key: str) -> tuple[Reading, ...]:
        """Return the readings, each charged where its last vowel contradicts the syntax.

        Args:
            key: The word's normalised letters.

        Returns:
            The readings, with the charge added to those whose last stated length the record for
            this grammatical situation contradicts. A reading that states no length is left alone,
            and so is every reading where the table is silent.
        """
        told = self.hints.get(key)
        if told is None:
            return self.inner.readings(key)
        lemma, deciding = told
        if not self.charge and not self.lemma_charge:
            return self.inner.readings(key)
        vowels = [char for char in key if char in VOWELS]
        out = []
        for reading in self.inner.readings(key):
            owed = 0
            last = len(reading.lengths) - 1
            if self.charge and 0 <= last < len(vowels):
                stated = self.cases.of((*deciding, vowels[last]))
                if stated is not None and reading.lengths[last] is not stated:
                    owed += self.charge
            if self.lemma_charge and lemma and letters(reading.lemma) != lemma:
                owed += self.lemma_charge
            out.append(replace(reading, cost=reading.cost + owed))
        return tuple(out)
