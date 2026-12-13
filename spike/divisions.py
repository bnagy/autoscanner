"""Divisions the project states outright, and a counts record that answers with them.

Every other table this scanner reads is mined from a corpus or read from a dictionary. This one is
curated: a short list of forms whose syllable count and boundaries the letters leave open and whose
usual tables are silent about, where the corpus divides the form one way everywhere. It exists for
the same reason as `corrections.toml`: a word the mined tables cannot know is better stated in one
small reviewable file than inferred by a rule that would then apply to every other word like it.

The statement is a whole form, not a reading, because that is the shape the scanner consults: a
count and the division it belongs to. An entry replaces whatever the counts artefact said about the
form, so a form named here has one reading rather than two.
"""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from autoscanner.counts import Count, Counts, cuts_of


class DivisionsError(Exception):
    """A divisions file states something the readers cannot use."""


@dataclass(frozen=True, slots=True)
class StatedDivision:
    """One form, the syllables the project divides it into, and where that statement comes from."""

    letters: str
    syllables: tuple[str, ...]
    tokens: int
    source: str

    @property
    def count(self) -> Count:
        """Return the statement in the shape the reader consults.

        Returns:
            A count resting wholly on the stated division, with the token count it was written with.
        """
        return Count(
            key=self.letters,
            syllables=len(self.syllables),
            tokens=self.tokens,
            share=1.0,
            division='|'.join(self.syllables),
        )


@dataclass(frozen=True, slots=True)
class Divisions:
    """The forms the project divides outright."""

    entries: Mapping[str, StatedDivision]

    def of(self, key: str) -> StatedDivision | None:
        """Return the statement this file makes about a form.

        Args:
            key: The word's normalised letters.

        Returns:
            The statement, or None when the form is not named here.
        """
        return self.entries.get(key)

    @classmethod
    def load(cls, path: Path) -> Divisions:
        """Return the divisions a file states.

        Args:
            path: The TOML file to read.

        Returns:
            The divisions, empty when the file is not there.

        Raises:
            DivisionsError: If an entry has no letters, no division, no token count or no source, or
                if its division does not describe the letters it is filed under.
        """
        if not path.exists():
            return cls(entries={})
        with path.open('rb') as handle:
            document = tomllib.load(handle)
        entries: dict[str, StatedDivision] = {}
        for raw in document.get('division', []):
            letters = str(raw.get('letters', ''))
            source = str(raw.get('source', ''))
            syllables = tuple(str(part) for part in str(raw.get('division', '')).split('|') if part)
            tokens = int(raw.get('tokens', 0))
            if not letters or not syllables or not tokens or not source:
                raise DivisionsError(
                    f'{path}: an entry needs letters, a division, a token count and a source'
                )
            joined = '|'.join(syllables)
            if cuts_of(joined, letters) is None:
                raise DivisionsError(f'{path}: {joined} is not a division of {letters}')
            entries[letters] = StatedDivision(
                letters=letters, syllables=syllables, tokens=tokens, source=source
            )
        return cls(entries=entries)


@dataclass(frozen=True, slots=True)
class StatedDivisions:
    """A counts record that answers with the project's own statement for the forms it names."""

    counts: Counts
    divisions: Divisions

    @property
    def entries(self) -> Mapping[str, Count]:
        """Return the counts record's own entries, for a caller that wants what was mined.

        Returns:
            The entries the counts artefact holds, unchanged.
        """
        return self.counts.entries

    def of(self, key: str) -> Count | None:
        """Return the count a form is read with.

        Args:
            key: The form's normalised letters.

        Returns:
            The project's own count when the form is named in the divisions file, and the counts
            artefact's count otherwise.
        """
        stated = self.divisions.of(key)
        return stated.count if stated is not None else self.counts.of(key)
