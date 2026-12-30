"""Read noun `-is` genitives as possible archaic `-īs` accusative plurals.

The lexicon sometimes lacks the archaic accusative plural in `-īs`, as it does for `uocis` (the
genitive singular of `vox`), even where a verse scans that `i` long. This view offers the missing
reading at a charge, leaving the lexicon untouched: a noun reading tagged as genitive gains a
counterpart with its final vowel long, tagged `accusative+plural`; a form that already has such a
reading is untouched. The charge is a reader price, priced out of use corpus-wide by
`ACCUSATIVE_IS_COST` and lowered to 16 by Horace's profile.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from wrappers import LexiconView

from autoscanner.quantity import Length, Reading


def _is_genitive(reading: Reading) -> bool:
    """Return whether a reading is a singular genitive of a noun.

    Args:
        reading: The lexicon reading to inspect.

    Returns:
        True when one of its tags names the genitive and none names the plural.
    """
    tags = [tag.split('+') for tag in reading.tags]
    return any('genitive' in parts for parts in tags) and not any(
        'plural' in parts for parts in tags
    )


@dataclass(frozen=True, slots=True)
class AccusativeIsLexicon(LexiconView):
    """A lexicon that adds charged archaic accusative-plural readings to noun `-is` genitives."""

    charge: float

    def readings(self, key: str) -> tuple[Reading, ...]:
        """Return the inner readings plus any charged accusative-plural counterparts.

        Args:
            key: The word's normalised letters.

        Returns:
            The readings, with a final-long counterpart for each noun `-is` genitive that lacks
            one already, charged *charge*.
        """
        base = self.inner.readings(key)
        if self.charge < 0 or not key.endswith('is') or not base:
            return base
        extra: list[Reading] = []
        for reading in base:
            if reading.pos != 'noun' or not reading.lengths or not _is_genitive(reading):
                continue
            if reading.lengths[-1] is Length.LONG:
                continue
            lengths = (*reading.lengths[:-1], Length.LONG)
            if any(
                other.lemma == reading.lemma
                and other.pos == reading.pos
                and other.lengths[:-1] == reading.lengths[:-1]
                and other.lengths[-1] is Length.LONG
                for other in base
            ):
                continue
            extra.append(
                replace(
                    reading,
                    lengths=lengths,
                    tags=(*reading.tags, 'accusative+plural'),
                    evidence=f'{reading.evidence}; archaic -īs accusative plural',
                    cost=reading.cost + self.charge,
                    provisional=True,
                )
            )
        return (*base, *extra)
