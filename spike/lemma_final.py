"""Charge the reading that makes a lone lemma's final vowel long.

A lexicon row is one spelling with every reading either dictionary gave for it, so a form whose
endings differ in length carries both: `turpis` as nominative singular and as accusative plural,
`sēd` the old preposition beside `sĕd` the conjunction, `hīc` the adverb beside the pronoun. The
row states no preference between them. At a metron's anceps both fit the template at the same cost,
so a scan takes whichever reading the artefact lists first unless a price breaks the tie. The
epode shapes price the heavy reading at each anceps, which is the meter's tiebreak; this view is the
other kind, a lexical preference for the short ending, and it is off by default because the
metrical price already settles the choice.

This view charges the long ending where a form's readings from one source agree on every vowel
before the final one and differ in the final vowel's length. Each source is judged on its own, so a
live source whose penult differs cannot switch off the preference for the bundled source's pair;
`tonantis` is the case, where Collatinus offers a long penult beside Wiktionary's short one. The
rule it tests is the one the citation form states: with nothing else to go on, the ending that is
short is the unmarked one, so it is free and the long one pays. That is a preference rather than
evidence, and it is recorded as one.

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
the one left standing. Those counts are from the plain `metron` shapes, where no anceps price
competes.

The charge is a dial; from 2026-12-15 the drivers default to half a point, so it breaks literal ties
only. On the plain `metron` shapes the rule is worth 13 lines at a charge of 1 (324 against 311) and
the alternatives were 12 at 2 and 9 at 6. On the epode shapes, whose anceps price is the general
tiebreak, a charge of 1 gives 337 against 338 at 0, so the view is not used there. On the Aeneid it
moves 61 line-final syllables and no line. Measured 2026-12-13 on the Epodes and the Aeneid.

When the lexicon row holds more than one lemma, the mined lemma-share table can choose between them:
if one `(lemma, pos)` holds more than `lemma_shares.SHARE` of the parse cache's tokens for the form
and the form has at least `lemma_shares.ENOUGH` tokens, only its readings are considered. Where the
chosen readings are a tie the rule can settle — they agree before the final vowel and offer both
lengths there — their long reading pays; where they offer only one final length the chosen analysis
is kept only when every other reading belongs to the same lemma or is tagged a spelling variant
(`<alternative>` or `<Old-Latin>`). A genuine homograph with another lemma, as `hoc` beside `hic`,
is therefore left untouched rather than pruned to the tagger's majority, which can be wrong about a
pronoun form. Measured 2026-12-15 with the table enabled and the drivers at half a point: Catullus'
glycpher rises from 243 to 250 of 259 (61.1, 61.17, 61.73, 61.107, 61.162, 61.178 and 61.228; the
glyconic base exclusion lifts this to 251 with 61.103 and the hypermetric comparison to 252 with
61.122), the hendecasyllables from 536 to 539 (9.8, 45.8, 45.17 and 45.25 gained, 28.5 lost where
gold reads the masculine vocative `vappā` long), and the elegiacs, Catullus 64, the hexameter set
and the Aeneid keep their line counts. With the same-lemma/variant condition the scazon's `sed`
reads short (the long `sēd`/`se` readings are variants or same-lemma), the Aeneid gains 12.185 and
12.772 with no loss, Catullus' hexameter set gains eight `Hymen` lines against pedecerto's opposite
verdict, and low-support forms (`mulio`, three tokens; `prurigo`, one) are left untouched.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, replace

from lemma_shares import LemmaShares
from wrappers import LexiconView

from autoscanner.quantity import Length, Reading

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
class LemmaSupportLexicon(LexiconView):
    """A lexicon that charges readings supported only by an overwhelmingly rare lemma."""

    shares: LemmaShares
    charge: float

    def readings(self, key: str) -> tuple[Reading, ...]:
        """Return the inner readings, charging an overwhelmingly rare lemma's readings.

        Args:
            key: The word's normalised letters.

        Returns:
            The readings, with *charge* added to a reading whose lemma is at least 100:1 less
            frequent than another lemma of the same form.
        """
        base = self.inner.readings(key)
        if self.charge <= 0:
            return base
        return tuple(
            replace(reading, cost=reading.cost + self.charge)
            if self.shares.overwhelmingly_rare(key, reading.lemma)
            else reading
            for reading in base
        )


def _charge_final(
    base: tuple[Reading, ...],
    key: str,
    charge: float,
    shares: LemmaShares | None,
) -> tuple[Reading, ...]:
    """Return one source's readings with its long final vowels charged where the rule applies.

    Args:
        base: One source's readings for the spelling.
        key: The spelling's normalised letters.
        charge: What a qualifying long final vowel pays.
        shares: The lemma-share table, or None.

    Returns:
        The source's readings, with the qualifying long finals charged.
    """
    if len(base) < 2:
        return base
    readings = base
    chosen = False
    family = True
    if shares is not None:
        dominant = shares.dominant(key)
        if dominant is not None:
            mine = tuple(
                reading
                for reading in base
                if _lemma(reading.lemma) == dominant.lemma and reading.pos == dominant.pos
            )
            if mine:
                readings = mine
                chosen = True
                family = all(
                    _lemma(reading.lemma) == dominant.lemma or _tags(reading) & VARIANTS
                    for reading in base
                )
    shaped = [reading.lengths for reading in readings if reading.lengths]
    if len(shaped) != len(readings) or len({len(lengths) for lengths in shaped}) != 1:
        return readings if chosen and family else base
    final = [lengths[-1] for lengths in shaped]
    if Length.LONG not in final or Length.SHORT not in final:
        return readings if chosen and family else base
    agreed = len({lengths[:-1] for lengths in shaped}) == 1
    one = chosen or len(_heads(base, key)) <= 1
    if RULE == 'lemma' and not one:
        return base
    if RULE == 'agree' and not agreed:
        return base
    if RULE == 'both' and not (one and agreed):
        return base
    return tuple(
        replace(reading, cost=reading.cost + charge)
        if reading.lengths and reading.lengths[-1] is Length.LONG
        else reading
        for reading in readings
    )


@dataclass(frozen=True, slots=True)
class LemmaFinalLexicon(LexiconView):
    """A lexicon that charges a lone lemma's long final vowel and leaves the short one free."""

    charge: float
    shares: LemmaShares | None = None

    def readings(self, key: str) -> tuple[Reading, ...]:
        """Return the readings, with long final vowels charged one source at a time.

        Each source's readings are judged on their own, so a live source whose earlier vowel
        differs cannot switch off the preference for the bundled source's short-final pair. A
        source whose readings lack lengths, disagree on how many vowels they hold, disagree
        before the final vowel or name more than one lemma is left untouched; where *shares*
        names a dominant analysis, that analysis supplies the readings the rule considers.

        Args:
            key: The word's normalised letters.

        Returns:
            The readings, with *charge* added to each reading that makes the final vowel long
            where the same source offers a short final reading of the same one word.
        """
        base = self.inner.readings(key)
        if self.charge <= 0 or len(base) < 2 or key.endswith(DIPHTHONGS):
            return base
        groups: dict[str, list[Reading]] = {}
        for reading in base:
            groups.setdefault(reading.source, []).append(reading)
        out: list[Reading] = []
        for group in groups.values():
            out.extend(_charge_final(tuple(group), key, self.charge, self.shares))
        return tuple(out)
