"""The corpus's record of each pair of adjacent vowels, and what joining one costs.

A pair of vowel letters may stand inside one syllable or be divided between two, and the spelling
does not settle which: `ae` is one syllable in all but a handful of tokens, `io` at the end of a
word is two in all but two tokens in a hundred, and `ui` is genuinely divided. The artefact mined
by `spike/mine_nuclei.py` counts, for each pair and for both positions that matter, inside a word
and at its end, how many tokens put both letters in one syllable against how many put a boundary
between them.

A pair inside one syllable is a diphthong when the syllable is heavy and a two-letter vowel
nucleus when it is light, and the syllable's weight says which the corpus takes it for. The
artefact therefore also records the weight the corpus gives each joined syllable, counted only where
both letters are printed vowels, so that a reading which joins a pair pays for the weight that
choice entails: `ui` is heavy in almost every token where it is one nucleus, so a light `ui` is the
rare reading and costs accordingly.

The table is knowledge about the language rather than a preference about readings, and it is read as
a price: each choice is charged the ceiling in proportion to the share of the corpus that made the
other choice, so a join the corpus never makes costs the whole of it and `ae` costs nothing. It
never forbids a reading, because a line may need one the corpus does not show.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from autoscanner import prices
from autoscanner.text import VOWELS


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


class NucleusChoice(StrEnum):
    """What a reading did with a pair of adjacent vowel letters.

    A join puts both letters inside one syllable and a split puts a boundary between them. A joined
    pair also took a weight, and the two weights are separate choices because the corpus's record of
    them differs: a diphthong is heavy and a light join is a vowel nucleus of two letters.
    """

    JOINED = 'joined'
    SPLIT = 'split'
    HEAVY = 'heavy'
    LIGHT = 'light'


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

    def charge(
        self,
        pair: str,
        final: bool,
        choice: NucleusChoice,
        initial: bool = False,
        after: str = '',
    ) -> int | None:
        """Return what the table charges a reading for the choice it made about a pair.

        Every choice is charged the same way: the ceiling in proportion to how strongly the corpus
        supports the choice the reading did not make. The share that divides a pair prices joining
        it, the share that keeps it whole prices splitting it, and the share of the opposite weight
        prices the weight a join took. One conversion turns that share into a charge, so the choices
        cannot drift apart; the exponent sharpens all of them and is 1.0 at the default.

        A joined pair is a diphthong when its syllable is heavy and a two-letter vowel nucleus when
        it is light, and the corpus's own weights say how often each reading is right: `ui` is
        heavy in almost every token where it is one nucleus, so the light reading is the rare one
        and pays for it. That is the charge a reading owes for the weight its join entails, which
        keeps a light join from being bought merely because it is cheap to make.

        Args:
            pair: The two letters.
            final: Whether the pair ends its word.
            choice: What the reading did: joined, split, joined and heavy, or joined and light.
            initial: Whether the pair opens its word, which the table records separately and which
                a split asks for today.
            after: The letter that follows an initial pair, or an empty string.

        Returns:
            The charge, or None when the corpus has nothing to say about the pair at that position,
            or has weighed no joined syllable for a weight that asks for one.
        """
        entry = self.of(pair, final, initial=initial, after=after)
        if entry is None:
            return None
        if choice is NucleusChoice.JOINED:
            support = 1.0 - entry.share
        elif choice is NucleusChoice.SPLIT:
            support = entry.share
        elif not entry.weighed:
            return None
        else:
            taken = entry.heavy if choice is NucleusChoice.HEAVY else entry.light
            support = 1.0 - taken / entry.weighed
        price: float = prices.NUCLEUS_MAX_COST * support ** prices.NUCLEUS_EXPONENT
        return round(price)

    def light_pairs(self, letters: str, diphthongs: frozenset[str]) -> frozenset[str]:
        """Return the pairs in *letters* whose light reading the corpus can price.

        A joined pair is a two-letter vowel nucleus when its syllable is light, but only a pair
        the spelling does not already settle and the corpus has weighed can be charged for the
        reading. A profile's diphthong is long as a unit and is never offered light, and a pair
        with no weighed token has no charge to pay, so neither is returned.

        Args:
            letters: The word's normalised letters.
            diphthongs: The pairs the profile reads as one nucleus at no cost.

        Returns:
            The adjacent vowel pairs that are joined readings the corpus has weighed light or
            heavy.
        """
        return frozenset(
            pair
            for pair in (letters[index : index + 2] for index in range(len(letters) - 1))
            if pair[0] in VOWELS
            and pair[1] in VOWELS
            and pair not in diphthongs
            and self.charge(pair, False, NucleusChoice.LIGHT) is not None
        )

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
