"""The corpus's record of each pair of adjacent vowels, and what joining one costs.

A pair of vowel letters may stand inside one syllable or be divided between two, and the spelling
does not settle which: `ae` is one syllable in all but a handful of tokens, `io` at the end of a
word is two in all but two tokens in a hundred, and `ui` is genuinely divided. The artefact mined
by `spike/mine_nuclei.py` counts, for each pair and for both positions that matter, inside a word
and at its end, how many tokens put both letters in one syllable against how many put a boundary
between them.

The table is knowledge about the language rather than a preference about readings, and it is read as
a price: the charge for a join is the ceiling in proportion to the share of the corpus that divides
the pair, so a join the corpus never makes costs the whole of it and `ae` costs nothing. It never
forbids a reading, because a line may need one the corpus does not show.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from autoscanner import prices


@dataclass(frozen=True, slots=True)
class NucleusPair:
    """One pair of adjacent vowel letters, as the corpus divides it."""

    letters: str
    final: bool
    tokens: int
    joined: int
    source: str = ''

    @property
    def share(self) -> float:
        """Return the share of the pair's tokens that put both letters in one syllable.

        Returns:
            The share, or nothing when the corpus has no tokens for the pair.
        """
        return self.joined / self.tokens if self.tokens else 0.0


class NucleiError(Exception):
    """A nuclei artefact omits something the loader refuses to guess."""


@dataclass(frozen=True, slots=True)
class Nuclei:
    """What the corpus does with each pair of adjacent vowels, and what joining one costs."""

    entries: Mapping[tuple[str, bool], NucleusPair]

    def of(self, pair: str, final: bool) -> NucleusPair | None:
        """Return the corpus's record of a pair.

        Args:
            pair: The two letters.
            final: Whether the pair ends its word, which is asked for first.

        Returns:
            The entry, or None when the corpus has no tokens for the pair at either position.
        """
        return self.entries.get((pair, final)) or self.entries.get((pair, not final))

    def cost(self, pair: str, final: bool) -> int | None:
        """Return what joining *pair* costs, or None when the corpus has nothing to say.

        Args:
            pair: The two letters.
            final: Whether the pair ends its word.

        Returns:
            The price, in proportion to the share of the corpus that puts a boundary between the
            two letters.
        """
        entry = self.of(pair, final)
        if entry is None:
            return None
        return round(prices.NUCLEUS_MAX_COST * (1 - entry.share))

    @classmethod
    def load(cls, path: Path) -> Nuclei:
        """Return the table an artefact directory holds.

        Args:
            path: The directory holding ``nuclei.jsonl``.

        Returns:
            The table, empty when the directory holds no artefact.

        Raises:
            NucleiError: If a record is malformed or a pair repeats at one position.
        """
        entries: dict[tuple[str, bool], NucleusPair] = {}
        source = path / 'nuclei.jsonl'
        if not source.exists():
            return cls(entries={})
        with source.open(encoding='utf-8') as handle:
            for number, raw in enumerate(handle, start=1):
                record = json.loads(raw)
                try:
                    pair = NucleusPair(
                        letters=str(record['letters']),
                        final=bool(record['final']),
                        tokens=int(record['tokens']),
                        joined=int(record['joined']),
                        source=str(record.get('source') or ''),
                    )
                except (KeyError, TypeError, ValueError) as error:
                    raise NucleiError(f'{source}:{number} is malformed: {raw!r}') from error
                key = (pair.letters, pair.final)
                if key in entries:
                    raise NucleiError(f'{source}:{number} repeats {pair.letters!r}')
                entries[key] = pair
        return cls(entries=entries)
