"""Positions the project states outright, against the general position rules.

The position table states the general rule; a handful of forms have a light syllable where that
rule would make it heavy. Those exceptions are curated in `knowledge/exceptions.toml` rather than
weakened in the general table, so the rule remains correct everywhere else.
"""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from autoscanner.model import Weight
from autoscanner.quantity import Syllable, Weighting


class PositionsError(Exception):
    """A position exception states something the reader cannot use."""


@dataclass(frozen=True, slots=True)
class StatedPosition:
    """One syllable of one form whose weight the project states outright."""

    letters: str
    syllable: str
    weight: Weight
    source: str


@dataclass(frozen=True, slots=True)
class Positions:
    """The position exceptions the project states outright."""

    entries: Mapping[str, StatedPosition]

    def of(self, key: str) -> StatedPosition | None:
        """Return the stated position for a form.

        Args:
            key: The word's normalised letters.

        Returns:
            The exception, or None when the form is not named here.
        """
        return self.entries.get(key)

    def override(self, key: str, weighting: Weighting) -> Weighting:
        """Apply a stated position to one weighting of *key*.

        Args:
            key: The word's normalised letters.
            weighting: The weighting whose syllables are being read.

        Returns:
            The weighting with the stated syllable's weight replaced, or the original when the form
            has no exception.

        Raises:
            PositionsError: If a stated syllable is not a syllable of the weighting.
        """
        entry = self.of(key)
        if entry is None:
            return weighting
        hits = [
            index
            for index, syllable in enumerate(weighting.syllables)
            if _syllable_text(syllable) == entry.syllable
        ]
        if not hits:
            return weighting
        if len(hits) != 1:
            raise PositionsError(
                f'{key}: stated syllable {entry.syllable!r} occurs {len(hits)} times'
            )
        syllables = list(weighting.syllables)
        index = hits[0]
        syllables[index] = replace(
            syllables[index],
            weight=entry.weight,
            rules=(*syllables[index].rules, 'stated-position'),
        )
        return replace(weighting, syllables=tuple(syllables))

    @classmethod
    def load(cls, path: Path) -> Positions:
        """Return the position exceptions a file states.

        Args:
            path: The TOML file to read.

        Returns:
            The exceptions, empty when the file is not there.

        Raises:
            PositionsError: If an entry has no letters, syllable, weight or source, or its weight
                is not a known weight.
        """
        if not path.exists():
            return cls(entries={})
        with path.open('rb') as handle:
            document = tomllib.load(handle)
        entries: dict[str, StatedPosition] = {}
        for raw in document.get('position', []):
            letters = str(raw.get('letters', ''))
            syllable = str(raw.get('syllable', ''))
            source = str(raw.get('source', ''))
            raw_weight = str(raw.get('weight', ''))
            try:
                weight = Weight(raw_weight)
            except ValueError as error:
                raise PositionsError(f'{path}: unknown weight {raw_weight!r}') from error
            if not letters or not syllable or not source:
                raise PositionsError(
                    f'{path}: an entry needs letters, a syllable, a weight and a source'
                )
            entries[letters] = StatedPosition(
                letters=letters, syllable=syllable, weight=weight, source=source
            )
        return cls(entries=entries)


def _syllable_text(syllable: Syllable) -> str:
    """Return the letters a syllable spells.

    Args:
        syllable: The syllable to spell.

    Returns:
        Its onset, nucleus and coda joined.
    """
    return f'{syllable.onset}{syllable.nucleus.letters}{syllable.coda}'
