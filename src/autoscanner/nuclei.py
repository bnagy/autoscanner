"""The corpus's record of each pair of adjacent vowels, and what joining one costs.

A pair of vowel letters may stand inside one syllable or be divided between two, and the spelling
does not settle which: `ae` is one syllable in all but a handful of tokens, `io` at the end of a
word is two in all but two tokens in a hundred, and `ui` is genuinely divided. The artefact mined
by `spike/mine_nuclei.py` counts, for each pair and for both positions that matter, inside a word
and at its end, how many tokens put both letters in one syllable against how many put a boundary
between them.

A pair inside one syllable is either a diphthong or a vowel with a glide before it, and the
syllable's weight says which: a diphthong is heavy and a glide leaves the vowel's own length. The
artefact therefore also records the weight the corpus gives each joined syllable, counted only where
both letters are printed vowels, so that a reading which joins a pair pays for the weight that
choice entails: `ui` is heavy in almost every token where it is one nucleus, so a light `ui` is the
rare reading and costs accordingly.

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
from autoscanner.model import Weight


@dataclass(frozen=True, slots=True)
class NucleusPair:
    """One pair of adjacent vowel letters, as the corpus divides it."""

    letters: str
    final: bool
    tokens: int
    joined: int
    heavy: int = 0
    light: int = 0
    source: str = ''
    initial: bool = False
    after: str = ''

    @property
    def share(self) -> float:
        """Return the share of the pair's tokens that put both letters in one syllable.

        Returns:
            The share, or nothing when the corpus has no tokens for the pair.
        """
        return self.joined / self.tokens if self.tokens else 0.0

    @property
    def weighed(self) -> int:
        """Return how many joined syllables the corpus weighs heavy or light.

        Returns:
            The count, which is less than :attr:`joined` where the pair's letters include one
            printed as a consonant.
        """
        return self.heavy + self.light


class NucleiError(Exception):
    """A nuclei artefact omits something the loader refuses to guess."""


@dataclass(frozen=True, slots=True)
class Nuclei:
    """What the corpus does with each pair of adjacent vowels, and what joining one costs."""

    entries: Mapping[tuple[str, bool, bool, str], NucleusPair]

    def of(
        self, pair: str, final: bool, initial: bool = False, after: str = ''
    ) -> NucleusPair | None:
        """Return the corpus's record of a pair.

        Args:
            pair: The two letters.
            final: Whether the pair ends its word.
            initial: Whether it opens the word.
            after: The letter that follows an initial pair, or an empty string.

        Returns:
            The entry, or None when the corpus has no tokens for the pair at either position.
        """
        for key in (
            (pair, initial, final, after),
            (pair, initial, final, ''),
            (pair, False, final, ''),
            (pair, False, False, ''),
            (pair, False, not final, ''),
            (pair, True, not final, ''),
        ):
            if key in self.entries:
                return self.entries[key]
        return None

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
        share = float((1 - entry.share) ** prices.NUCLEUS_EXPONENT)
        return round(prices.NUCLEUS_MAX_COST * share)


    def split_cost(self, pair: str, final: bool, after: str = '') -> int | None:
        """Return what dividing *pair* costs where it opens a word.

        A pair the corpus keeps inside one syllable is one a division should not part, and the
        price is the share of the corpus that keeps it whole: `eu` before a consonant is one
        nucleus in every token the corpus has, and `eum` is two syllables in most of them.

        Args:
            pair: The two letters.
            final: Whether the pair ends its word.
            after: The letter that follows the pair, which separates `Eur-` from `eum`.

        Returns:
            The price, in proportion to the share of the corpus that keeps the pair whole, or
            None when the corpus has nothing to say.
        """
        entry = self.of(pair, final, initial=True, after=after)
        if entry is None:
            return None
        return round(prices.NUCLEUS_MAX_COST * entry.share)

    def weight_cost(self, pair: str, final: bool, weight: Weight) -> int | None:
        """Return what joining *pair* with *weight* costs.

        A joined pair is a diphthong when its syllable is heavy and a vowel with a glide before it
        when it is light, and the corpus's own weights say how often each reading is right: `ui` is
        heavy in almost every token where it is one nucleus, so the light reading is the rare one
        and pays for it. This is the charge a reading owes for the weight its join entails, which
        is what keeps a glide from being bought merely because it is cheap to make.

        Args:
            pair: The two letters.
            final: Whether the pair ends its word.
            weight: The weight the reading gives the syllable.

        Returns:
            The price, in proportion to the share of the corpus that weighs the joined syllable the
            other way, or None when the corpus has weighed no such syllable.
        """
        entry = self.of(pair, final)
        if entry is None or not entry.weighed:
            return None
        count = entry.heavy if weight is Weight.LONG else entry.light
        share = count / entry.weighed
        price: float = prices.NUCLEUS_MAX_COST * (1 - share) ** prices.NUCLEUS_EXPONENT
        return round(price)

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
        entries: dict[tuple[str, bool, bool, str], NucleusPair] = {}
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
                        heavy=int(record.get('heavy', 0)),
                        light=int(record.get('light', 0)),
                        source=str(record.get('source') or ''),
                        initial=bool(record.get('initial', False)),
                        after=str(record.get('after') or ''),
                    )
                except (KeyError, TypeError, ValueError) as error:
                    raise NucleiError(f'{source}:{number} is malformed: {raw!r}') from error
                key = (pair.letters, pair.initial, pair.final, pair.after)
                if key in entries:
                    raise NucleiError(f'{source}:{number} repeats {pair.letters!r}')
                entries[key] = pair
        return cls(entries=entries)
