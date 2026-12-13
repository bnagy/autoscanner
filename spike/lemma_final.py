"""Charge the reading that makes a lone lemma's final vowel long.

A lexicon row is one spelling with every reading either dictionary gave for it, so a form whose
endings differ in length carries both: `turpis` as nominative singular and as accusative plural,
`sēd` the old preposition beside `sĕd` the conjunction, `hīc` the adverb beside the pronoun. The
row states no preference between them, and at a metron's anceps both fit the template at the same
so a scan takes whichever reading the artefact lists first. That is why a scan reads `turpis` heavy
before a vowel-initial word, where the corpus has the nominative, and it is a choice no price in
this project makes: the anceps admits both weights by design.

This view charges the long ending where a form's readings disagree only in the length of the final
vowel. The rule it tests is the one the citation form states: with nothing else to go on, the ending
that is short is the unmarked one, so it is free and the long one pays. That is a preference rather
than evidence, and it is recorded as one.

Three tests decide whether a form's readings are one word, and `RULE` picks between them. The first
counts lemmas, after folding marks (`hīc` with `hic`, `sĕd` with `sēd`) and setting aside the rows
that cannot answer: a row whose lemma is the spelling itself is the dictionary listing an inflected
form as a headword of its own, which is why `tonantis` arrives twice from `tonans` and twice from
`tonantis`, and a row tagged a variant names the same word in an older spelling. No lemma left means
no second word, so that counts as one too. That test reaches 23 of the 28 Epodes forms whose
readings offer both lengths at the final vowel and is worth 11 lines at a charge of 1; the five it
refuses are one true homograph, `mala` from `mālum` and `malus`, and four forms the index attaches
to stems that are not their own — `quālis` under `qualus` and `qualum`, `vēris` under `uer`,
`uerum` and `uerus`, `mollis` under `molle` and `mollio`, `minātus` under `mino` and `minor`. The
second test asks only that the readings agree everywhere but the final slot, which says the same
thing without the lemma field, and is worth 13. The third asks both and is also worth 13, so it is
the one left standing.

The charge is a dial, and the iambic driver charges 1 where the hexameter driver charges
nothing: the rule is kept on the strophe, where it is worth 13 lines at a charge of 1 and the
alternatives were 12 at 2 and 9 at 6, while on the Aeneid it moves 61 line-final syllables and no
line. Measured 2026-12-12 with `spike/scan_iambics.py --lemma-final-charge N`.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, replace

from autoscanner.quantity import Length, Lexicon, Reading

#: Endings whose last two letters are one nucleus, so the last slot is not the syllable's length.
DIPHTHONGS = ('ae', 'au', 'ei', 'eu', 'oe', 'ui')

#: Tags that mark a reading as a spelling variant of another word rather than a second word.
VARIANTS = frozenset({'alternative', 'Old-Latin'})

#: Which test decides that a form's readings are one word: `lemma`, `agree` or `both`.
RULE = 'both'


def _lemma(text: str) -> str:
    """Return a lemma as letters, so that two spellings of one word compare equal.

    The artefact states a lemma the way its source spelled it, so `hīc` and `hic`, `sēd` and
    `sĕd` reach it as different strings and the same word looks like two.

    Args:
        text: The lemma as the artefact records it.

    Returns:
        Its letters, casefolded and with `v` written `u` and `j` written `i`, as the lexicon keys
        are spelled.
    """
    letters = ''.join(
        character.casefold()
        for character in unicodedata.normalize('NFD', text)
        if character.isalpha()
    )
    return letters.replace('v', 'u').replace('j', 'i')


def _tags(reading: Reading) -> set[str]:
    """Return the reading's tags with compound tags split, as the index states them joined by `+`.

    Args:
        reading: The reading to read.

    Returns:
        One entry per tag, so that `adj+alternative` yields `adj` and `alternative`.
    """
    return {part for tag in reading.tags for part in tag.split('+')}


def _heads(readings: tuple[Reading, ...], key: str) -> set[str]:
    """Return the lemmas that name a word other than the form itself.

    A dictionary that lists an inflected form as a headword of its own makes that form the
    lemma, and the artefact keeps those rows beside the ones filed under the word they inflect:
    `tonantis` arrives twice from `tonans` and twice from `tonantis`. A row whose lemma is the
    form, or whose tags call it a variant, therefore says nothing about how many words the
    spelling belongs to.

    Args:
        readings: The readings the lexicon holds for the spelling.
        key: The spelling's normalised letters.

    Returns:
        The distinct lemmas left, which is one when the spelling is one word's.
    """
    out: set[str] = set()
    for reading in readings:
        lemma = _lemma(reading.lemma)
        if not lemma or lemma == key or _tags(reading) & VARIANTS:
            continue
        out.add(lemma)
    return out


@dataclass(frozen=True, slots=True)
class LemmaFinalLexicon:
    """A lexicon that charges a lone lemma's long final vowel and leaves the short one free."""

    inner: Lexicon
    charge: int

    @property
    def entries(self) -> Mapping[str, tuple[Reading, ...]]:
        """Return the lexicon's own entries, for the enclitic index.

        Returns:
            The entries, unchanged: the index wants every form a word may hide in.
        """
        return self.inner.entries

    def readings(self, key: str) -> tuple[Reading, ...]:
        """Return the readings, with the long final vowel charged where one lemma stands behind it.

        Args:
            key: The word's normalised letters.

        Returns:
            The readings, with *charge* added to each reading that makes the final vowel long when a
            reading of the same lemma makes it short. A form whose readings disagree anywhere but
            the last slot, whose readings come from more than one lemma, or whose last two letters
            are one nucleus is returned untouched.
        """
        base = self.inner.readings(key)
        if self.charge <= 0 or len(base) < 2 or key.endswith(DIPHTHONGS):
            return base
        shaped = [reading.lengths for reading in base if reading.lengths]
        if len(shaped) != len(base) or len({len(lengths) for lengths in shaped}) != 1:
            return base
        final = [lengths[-1] for lengths in shaped]
        if Length.LONG not in final or Length.SHORT not in final:
            return base
        agreed = len({lengths[:-1] for lengths in shaped}) == 1
        one = len(_heads(base, key)) <= 1
        if RULE == 'lemma' and not one:
            return base
        if RULE == 'agree' and not agreed:
            return base
        if RULE == 'both' and not (one and agreed):
            return base
        return tuple(
            replace(reading, cost=reading.cost + self.charge)
            if reading.lengths and reading.lengths[-1] is Length.LONG
            else reading
            for reading in base
        )
