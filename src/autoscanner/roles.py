"""The corpus's record of the role an `i` or a `u` plays, and what choosing one costs.

The corpus prints a consonantal `i` or `u` as `j` or `v`, so once the spelling is folded the scanner
has to recover the role from evidence. This table counts, for each letter and for both positions
that matter, at the head of a word and inside it, how many tokens print the letter as a consonant
and how many as a vowel, over every occurrence before another vowel. The `u` of `qu` belongs
to the `q` before it and is not a choice of roles; the `u` of `gu` is part of the onset whatever it
prints as.

A price is drawn the same way as the pair table's: the ceiling in proportion to the share that made
the other choice. A consonantal `u` at the head of a word, which the corpus prints that way in
almost every token, costs nothing; an internal `i` read as a consonant, which the corpus avoids in
almost every token, costs nearly the whole ceiling. The ceiling and exponent are the pair table's,
because the two price the same kind of evidence; a separate dial would need a reason.

The table also records the configuration the audit prices at a word boundary: a light syllable whose
coda holds one consonant before a word printed with an opening `v` or `j`. The corpus makes that
syllable heavy almost every time, which is the share the failed-lengthening charge is drawn from. It
lives here because it is the same question, what a letter's role entails, and the same curve prices
it.

The table is opt-in, not the price a run is charged by default. The evidence is not the problem: the
corpus prints a consonantal `i` or `u` as `j` or `v` at the head of a word, inside it and in names —
`Juppiter`, `Jovis`, `Venus` — and the only `I` before a vowel is a Greek name or `iit`. The price
is what the table gets wrong, and two attempts have measured it. With the share over every
occurrence, the Epodes lose four lines of gold agreement (336 to 332), the Aeneid forty-nine (9,799
to 9,750) and Seneca's `ia6g` gains nine (1,431 to 1,440). With the count conditioned on the joined
pair where the role is open, and the ceiling run as a ladder, four gives the Epodes 334, the Aeneid
9,710 and Seneca 1,387; eight gives the Epodes 336, the Aeneid 9,710 and Seneca 1,390.
Neither beats the flat amounts, so the scanner keeps them and the table stays a switch.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from autoscanner import prices


@dataclass(frozen=True, slots=True)
class RoleCounts:
    """What the corpus prints one letter as, at one position in the word."""

    letter: str
    initial: bool
    consonant: int
    vowel: int
    source: str = ''

    @property
    def total(self) -> int:
        """Return how many tokens the counts rest on.

        Returns:
            The sum of the consonantal and vocalic tokens.
        """
        return self.consonant + self.vowel

    @property
    def consonant_share(self) -> float:
        """Return the share of the tokens that print the letter as a consonant.

        Returns:
            The share, or nothing when the corpus has no tokens for the position.
        """
        return self.consonant / self.total if self.total else 0.0


@dataclass(frozen=True, slots=True)
class BoundaryCounts:
    """What the corpus makes of a light syllable before a printed consonant."""

    heavy: int
    light: int
    source: str = ''

    @property
    def total(self) -> int:
        """Return how many tokens the configuration holds in.

        Returns:
            The sum of the heavy and light tokens.
        """
        return self.heavy + self.light

    @property
    def heavy_share(self) -> float:
        """Return the share of the tokens that make the syllable heavy.

        Returns:
            The share, or nothing when the corpus has no such tokens.
        """
        return self.heavy / self.total if self.total else 0.0


class RolesError(Exception):
    """A roles artefact is malformed."""


@dataclass(frozen=True, slots=True)
class Roles:
    """What the corpus says about the role of an `i` or `u`, and what a choice costs."""

    entries: Mapping[tuple[str, bool], RoleCounts]
    boundary: BoundaryCounts | None = None

    def of(self, letter: str, initial: bool) -> RoleCounts | None:
        """Return the corpus's record of a letter at one position.

        Args:
            letter: The letter it folds to, `i` or `u`.
            initial: Whether it opens its word.

        Returns:
            The counts, or None when the corpus has nothing to say.
        """
        return self.entries.get((letter, initial))

    def charge(self, letter: str, initial: bool, consonant: bool) -> int | None:
        """Return what choosing a role for a letter costs, or None when the corpus is silent.

        Args:
            letter: The letter it folds to, `i` or `u`.
            initial: Whether it opens its word.
            consonant: Whether the reading made the letter a consonant.

        Returns:
            The ceiling in proportion to the share of the corpus that printed the other role.
        """
        entry = self.of(letter, initial)
        if entry is None or not entry.total:
            return None
        support = entry.vowel if consonant else entry.consonant
        price: float = prices.NUCLEUS_MAX_COST * (support / entry.total) ** prices.NUCLEUS_EXPONENT
        return round(price)

    def entailed(self) -> int | None:
        """Return what a light syllable before a printed consonant owes for the lengthening.

        Returns:
            The ceiling in proportion to the share of the corpus that made the syllable heavy, or
            None when the corpus has no such configuration.
        """
        if self.boundary is None or not self.boundary.total:
            return None
        price: float = (
            prices.NUCLEUS_MAX_COST * self.boundary.heavy_share ** prices.NUCLEUS_EXPONENT
        )
        return round(price)

    @classmethod
    def load(cls, path: Path) -> Roles:
        """Return the table an artefact directory holds.

        Args:
            path: The directory holding ``roles.jsonl``.

        Returns:
            The table, empty when the directory holds no artefact.

        Raises:
            RolesError: If a record is malformed, a role repeats, or the boundary repeats.
        """
        entries: dict[tuple[str, bool], RoleCounts] = {}
        boundary: BoundaryCounts | None = None
        source = path / 'roles.jsonl'
        if not source.exists():
            return cls(entries={})
        with source.open(encoding='utf-8') as handle:
            for number, raw in enumerate(handle, start=1):
                record = json.loads(raw)
                try:
                    kind = str(record['kind'])
                    if kind == 'role':
                        counts = RoleCounts(
                            letter=str(record['letter']),
                            initial=bool(record['initial']),
                            consonant=int(record['consonant']),
                            vowel=int(record['vowel']),
                            source=str(record.get('source') or ''),
                        )
                        key = (counts.letter, counts.initial)
                        if key in entries:
                            raise RolesError(f'{source}:{number} repeats {key!r}')
                        entries[key] = counts
                    elif kind == 'boundary':
                        if boundary is not None:
                            raise RolesError(f'{source}:{number} repeats the boundary')
                        boundary = BoundaryCounts(
                            heavy=int(record['heavy']),
                            light=int(record['light']),
                            source=str(record.get('source') or ''),
                        )
                    else:
                        raise RolesError(f'{source}:{number} has an unknown kind {kind!r}')
                except (KeyError, TypeError, ValueError) as error:
                    raise RolesError(f'{source}:{number} is malformed: {raw!r}') from error
        return cls(entries=entries, boundary=boundary)
