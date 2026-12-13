"""Read what the corpus says about each syllable's length, and charge a reading that contradicts it.

The table counts, for every form and every syllable of it, the occurrences where position cannot be
the reason a syllable is heavy, so an entry is a statement about the word's own quantity rather than
about one line's arrangement. It does not need to know which lemma a token is: `tecum` is heavy on
its first syllable 364 times and light never, whatever the text means by it.

The price is deliberately small. It is there to lose a tie against the ordinary word, not to
overturn a reading the dictionaries and the metre agree on, and it only applies where a form's
record is close enough to unanimous to be worth acting on.

It is graded rather than flat. A record that is unanimous pays the whole charge, one that is merely
a majority pays part of it in proportion to how far its minority has fallen below the gate, and one
that is close to even pays nothing, because `mihi` is both long and short in the corpus and a table
that chose between them would be inventing a fact. The old rule, a flat charge for a record that
held 98%, is the top of that range: at the default scale a record at 98% still pays the whole
charge, and the gradation reaches the band between the gate and there, which the flat rule left
free.

One consequence is worth stating because it shows in the figures. The charge applies to a word's
last syllable like any other, and when such a word ends a line the last syllable is an anceps that
gold writes heavy whatever its vowel is. Pricing it settles the vowel, so the scan reports a light
syllable where gold reports a heavy one: over the Aeneid that costs about 370 lines of exact
agreement against gold, and nothing of the tolerant measure the plan quotes. `final` turns the
pricing of that syllable off for a caller who wants to see what it costs, which over the Epodes is
six lines of agreement the other way.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path

from autoscanner.quantity import Length, Lexicon, Reading

#: How many clean occurrences a syllable needs before its record may decide anything.
ENOUGH = 5

#: The minority share a record may carry and still be priced, for the ramp.
#:
#: The ladder, measured 2026-12-11 at a scale of six: the Epodes score 339 lines agreeing with gold
#: at a gate of 0.15, 340 at 0.2, and 341 at 0.25 and above; the Aeneid scores 9,835 tolerantly at
#: 0.15 and at 0.25, and 9,833 at 0.35. A quarter is where both corpora stop improving and where the
#: statement means something: three occurrences in four agree, which is a record worth acting on.
GATE = 0.25

#: What a reading pays for contradicting a unanimous record.
#:
#: The ladder, measured 2026-12-11 at a gate of 0.25: the Epodes score 338 lines agreeing with gold
#: at two, 340 at four, 340 at six and 341 at eight; the Aeneid scores 9,831 tolerantly and 9,074
#: strictly at two, 9,834 and 9,071 at four, 9,835 and 9,058 at six, and 9,834 and 9,054 at eight.
#: Six is where both stop moving in the measure the plan quotes, and the strict figure's fall from
#: 9,432 is a separate finding: the charge settles the vowel of a line-final syllable, which gold
#: writes heavy as an anceps whatever the vowel is, so the strict count loses lines the tolerant
#: count keeps (see `StatedLexicon.readings`).
CHARGE = 6

#: Where the sigmoid's inflection sits, as a share of the better-supported weight.
CENTRE = 0.8

#: How sharply the sigmoid turns at its centre.
STEEPNESS = 14.0

#: The point on the sigmoid's own scale where the charge is taken to be nothing, which is where the
#: shape's floor is: a share of one half for the share, and a ratio of two to one for the excess.
START = 0.5


class Shape(StrEnum):
    """Which curve turns what a record supports into a charge."""

    RAMP = 'ramp'
    SIGMOID = 'sigmoid'


@dataclass(frozen=True, slots=True)
class Curve:
    """The curve a charge is drawn from, and the amounts it is drawn with.

    Two shapes are available and they are not two parameter settings of one thing. The ramp is a
    straight line from nothing at the gate to the whole scale at unanimity, and it says nothing at
    all below the gate. The sigmoid is a logistic, so it is asymptotic at both ends: it pays a
    fraction for a record that is merely a majority, and approaches but never reaches the scale as
    the record approaches unanimity. Its floor is at a share of one half when it is read on the
    share, and at a ratio of two to one when it is read on the excess, `1 - smaller/larger`.
    """

    shape: Shape = Shape.RAMP
    scale: float = CHARGE
    gate: float = GATE
    centre: float = CENTRE
    steepness: float = STEEPNESS
    shifted: bool = False

    def sigmoid(self, point: float) -> float:
        """Return the logistic's rise from its floor, as a fraction of the whole scale.

        Args:
            point: Where the record sits on the curve's own variable.

        Returns:
            The fraction, which is zero at :data:`START` and approaches one above it.
        """
        floor = _logistic(self.steepness * (START - self.centre))
        return (_logistic(self.steepness * (point - self.centre)) - floor) / (1.0 - floor)

    def price(self, share: float, excess: float) -> int:
        """Return what a record this strong costs a reading that contradicts it.

        Args:
            share: The share of clean occurrences the better-supported weight holds.
            excess: How far the two counts lie apart, as ``1 - smaller/larger``.

        Returns:
            The charge in whole units, which is zero where the record supports the reading, where it
            is too mixed for the curve to pay anything, and below the sigmoid's floor.
        """
        if self.shape is Shape.RAMP:
            if self.gate <= 0.0:
                return 0
            drawn = (share - (1.0 - self.gate)) / self.gate
        else:
            drawn = self.sigmoid(excess if self.shifted else share)
        return max(0, math.floor(self.scale * min(1.0, drawn) + 0.5))


def _logistic(value: float) -> float:
    """Return one over one plus e to the minus *value*."""
    return 1.0 / (1.0 + math.exp(-value))


#: The curve a run is charged at unless it asks for another.
DEFAULT_CURVE = Curve()


class QuantitiesError(Exception):
    """A quantities artefact is malformed."""


@dataclass(frozen=True, slots=True)
class QuantityEntry:
    """What the corpus says about one syllable of one form."""

    form: str
    ordinal: int
    light: int
    heavy: int

    @property
    def tokens(self) -> int:
        """Return how many clean occurrences the entry rests on.

        Returns:
            The number of occurrences counted.
        """
        return self.light + self.heavy

    def share(self, length: Length) -> float:
        """Return the share of the clean occurrences that give this syllable this length.

        Args:
            length: The length a reading states.

        Returns:
            The share, which is zero for a length the record never shows, including the unknown
            length, which no occurrence can support.
        """
        if not self.tokens:
            return 0.0
        if length is Length.LONG:
            return self.heavy / self.tokens
        if length is Length.SHORT:
            return self.light / self.tokens
        return 0.0

    @property
    def majority(self) -> float:
        """Return the share the better-supported weight holds.

        Returns:
            The larger of the two shares, and a half where they are equal.
        """
        return max(self.light, self.heavy) / self.tokens if self.tokens else 0.0

    @property
    def excess(self) -> float:
        """Return how far apart the record's two counts lie, as ``1 - smaller/larger``.

        Returns:
            Nothing for a record the two weights split evenly, and one for a unanimous record, which
            is the same distance as a ratio on a scale where even is a half.
        """
        top = max(self.light, self.heavy)
        return (top - min(self.light, self.heavy)) / top if top else 0.0

    def charge(self, length: Length, curve: Curve = DEFAULT_CURVE) -> int:
        """Return what a reading pays for stating a length this syllable's record does not support.

        Args:
            length: The length the reading states for this syllable.
            curve: The curve the charge is drawn from, and the amounts it is drawn with.

        Returns:
            The charge, in whole units, which is zero where the record is too thin to act on, and
            zero where the reading states the length the record prefers.
        """
        if self.tokens < ENOUGH or self.share(length) >= self.majority:
            return 0
        return curve.price(self.majority, self.excess)


@dataclass(frozen=True, slots=True)
class Quantities:
    """The corpus's record of each syllable's length."""

    entries: Mapping[tuple[str, int], QuantityEntry]

    def charge(
        self,
        form: str,
        ordinal: int,
        length: Length,
        curve: Curve = DEFAULT_CURVE,
    ) -> int:
        """Return what a reading pays for a length the corpus contradicts on one syllable.

        Args:
            form: The word's normalised letters.
            ordinal: Which syllable of it, counting from the first.
            length: The length the reading states for that syllable.
            curve: The curve the charge is drawn from, and the amounts it is drawn with.

        Returns:
            The charge, which is zero when the corpus is silent about the syllable, rests on fewer
            than :data:`ENOUGH` occurrences, lies outside what the curve prices, or agrees with the
            reading.
        """
        entry = self.entries.get((form, ordinal))
        return 0 if entry is None else entry.charge(length, curve)

    @classmethod
    def load(cls, path: Path) -> Quantities:
        """Return the table an artefact directory holds.

        Args:
            path: The directory holding ``quantities.jsonl``.

        Returns:
            The table, empty when the directory holds no artefact.

        Raises:
            QuantitiesError: If a record is malformed or a syllable repeats.
        """
        entries: dict[tuple[str, int], QuantityEntry] = {}
        source = path / 'quantities.jsonl'
        if not source.exists():
            return cls(entries={})
        with source.open(encoding='utf-8') as handle:
            for number, raw in enumerate(handle, start=1):
                record = json.loads(raw)
                try:
                    entry = QuantityEntry(
                        form=str(record['form']),
                        ordinal=int(record['ordinal']),
                        light=int(record['light']),
                        heavy=int(record['heavy']),
                    )
                except (KeyError, TypeError, ValueError) as error:
                    raise QuantitiesError(f'{source}:{number} is malformed: {raw!r}') from error
                key = (entry.form, entry.ordinal)
                if key in entries:
                    raise QuantitiesError(f'{source}:{number} repeats {key!r}')
                entries[key] = entry
        return cls(entries=entries)


@dataclass(frozen=True, slots=True)
class StatedLexicon:
    """A lexicon that charges a reading for contradicting the corpus's record of its syllables."""

    inner: Lexicon
    quantities: Quantities
    curve: Curve = DEFAULT_CURVE
    final: bool = True

    @property
    def entries(self) -> Mapping[str, tuple[Reading, ...]]:
        """Return the lexicon's own entries, for the enclitic index.

        Returns:
            The entries, unchanged.
        """
        return self.inner.entries

    def readings(self, key: str) -> tuple[Reading, ...]:
        """Return the readings, each charged where it contradicts the corpus.

        Args:
            key: The word's normalised letters.

        Returns:
            The readings, with the charge added to any that states a length the corpus contradicts
            on a syllable it can price. A reading that contradicts two syllables pays for the worse
            of them once rather than for both, so that the charge stays comparable with a price the
            table states for one thing.

            The last syllable of the word is left unpriced when the caller asks for that, because a
            word's last syllable is the one the metre most often settles by position, and at the end
            of a line it is an anceps the corpus writes heavy whatever the vowel is.
        """
        out = []
        for reading in self.inner.readings(key):
            lengths = reading.lengths if self.final else reading.lengths[:-1]
            owed = max(
                (
                    self.quantities.charge(key, ordinal, length, self.curve)
                    for ordinal, length in enumerate(lengths)
                ),
                default=0,
            )
            out.append(replace(reading, cost=reading.cost + owed))
        return tuple(out)
