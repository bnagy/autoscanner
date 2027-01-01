"""What a parse owes for the weights and the roles its structures entail.

A reading that puts a pair of vowel letters inside one syllable chooses a structure, and the
structure entails a weight: a diphthong is heavy, where the same two vowels in two syllables are as
heavy as each of them is. The corpus says how often each weight is right for the pair, and this
module charges the parse for the weight it took, so that the rare reading pays even where the meter
only asked for a light syllable. A role is a structure too: a `v` or `j` at the head of a word is an
onset of one consonant, and a light syllable before it whose coda holds one should be heavy by
position, so a parse that printed the consonant and not the lengthening owes `FAILED`.

The walk reads the roles off the record, where a `u` or `i` the division read as a consonant is
printed `v` or `j`. A pair that prints one of those is not a pair of vowels and pays nothing.

The failure exists once a reading is chosen and the words are laid beside one another, not once they
are laid against positions, so the checks are paid where those choices are made. The walk below
scores an assembled parse, which is what the re-rank and a report read.

The same walk is the measurement: run it over gold and the share of each weight is the price.

The charges are paid in the search by default, the pair charge when a reading is built and the
boundary charge when two readings meet, so the decoder optimises them. Measured 2026-12-13, that
chooses the same weights as re-ranking the three cheapest parses over the Epodes and the Aeneid, and
the same tallies over Seneca's `ia6g`, so the re-rank is kept as a comparison rather than as the
runtime.

"""

from __future__ import annotations

import unicodedata
from dataclasses import replace
from typing import TYPE_CHECKING

from decoder import START_BEFORE

from autoscanner import prices
from autoscanner.model import Weight
from autoscanner.nuclei import NucleusChoice
from autoscanner.text import VOWELS

if TYPE_CHECKING:
    from collections.abc import Sequence

    from decoder import Before, Boundary, Scan
    from lattice import Option, Token

    from autoscanner.nuclei import Nuclei
    from autoscanner.roles import Roles

#: What a parse pays for a consonant it printed that should have closed the syllable before it.
#: Measured over the corpus 2026-12-12: a light syllable whose coda holds one, before a word the
#: corpus spells with an opening `v` or `j`, occurs 24,010 times outside comedy and is heavy 24,006
#: of them, the four exceptions three in Lucretius and one in the Appendix, so the minority share
#: rounds to the top of the scale the pair prices come from.
FAILED = prices.NUCLEUS_MAX_COST


def _letters(text: str) -> tuple[str, str]:
    """Return a word's or syllable's letters, as printed and as normalised.

    Args:
        text: The text as printed.

    Returns:
        The letters without marks, and the same letters with `v` folded to `u` and `j` to `i`.
    """
    printed: list[str] = []
    for char in unicodedata.normalize('NFD', text.lower()):
        if unicodedata.combining(char) or not char.isalpha():
            continue
        printed.append(char)
    spelt = ''.join(printed)
    return spelt, spelt.translate(str.maketrans('vj', 'ui'))


def _fold(text: str) -> str:
    """Return a syllable's letters, normalised and without marks.

    Args:
        text: The syllable as printed.

    Returns:
        Its letters, with `v` folded to `u` and `j` to `i`.
    """
    return _letters(text)[1]


def pair_cost(token: Token, option: Option, nuclei: Nuclei) -> int:
    """Return what one word's reading owes for the weights its vowel pairs took.

    Each syllable is walked for an adjacent pair of printed vowel letters that sits inside it, and
    the pair's weight is charged against the share of the corpus that weighs it the other way. A
    pair with a `v` or `j` in it is not a pair of vowels, because the division that printed one
    read it as a consonant, and a `u` the division read as a consonant is printed `v` by the same
    rule; the `u` of `qu` and the `u` of the labiovelar `ngu` keep their spelling and are skipped
    by the letters before them.

    Args:
        token: The word as printed.
        option: The reading chosen for it.
        nuclei: The corpus's record of each pair.

    Returns:
        The charge, zero when no pair takes a weight the corpus rarely gives it, and zero when the
        reading no longer spells the word because one of its syllables elided.
    """
    letters = _fold(token.text)
    printed = [_letters(text)[0] for text in option.syllables]
    folded = [_fold(text) for text in option.syllables]
    if ''.join(folded) != letters:
        # An elided syllable leaves letters the option no longer prints, so the pair positions
        # cannot be read off the spelling; the word goes uncharged rather than misread.
        return 0
    total = 0
    offset = 0
    last = len(printed) - 1
    for index, (spelt, weight) in enumerate(zip(printed, option.weights, strict=True)):
        if weight is Weight.UNKNOWN:
            offset += len(spelt)
            continue
        for place in range(len(spelt) - 1):
            pair = spelt[place : place + 2]
            if pair[0] not in VOWELS or pair[1] not in VOWELS:
                continue
            absolute = offset + place
            if pair[0] == 'u' and absolute:
                before = letters[absolute - 1]
                if before == 'q':
                    continue
                if (
                    before == 'g'
                    and absolute >= 2
                    and letters[absolute - 2] == 'n'
                    and absolute + 1 < len(letters)
                    and letters[absolute + 1] in VOWELS
                ):
                    # The `u` of the labiovelar `ngu` is the onset's +round feature, not a vowel
                    # that forms a pair with the nucleus after it.
                    continue
            final = index == last and place + 2 == len(spelt) and option.elision is None
            if final and 'correption' in option.rules:
                # A shortened final diphthong is the hiatus licence, not a light reading of the
                # diphthong, so the pair table does not charge it a second time.
                continue
            chosen = NucleusChoice.HEAVY if weight is Weight.LONG else NucleusChoice.LIGHT
            total += nuclei.charge(pair, final, chosen) or 0
        offset += len(spelt)
    return total


def _coda(text: str) -> str:
    """Return the consonants a printed syllable ends with.

    The syllable is an onset, a nucleus and a coda, so the coda is the run of non-vowels at its
    end; `h` is not a consonant for position and is not counted.

    Args:
        text: The syllable as printed.

    Returns:
        Its trailing consonants, possibly empty.
    """
    spelt = _letters(text)[0]
    tail = len(spelt)
    while tail and spelt[tail - 1] not in VOWELS and spelt[tail - 1] != 'h':
        tail -= 1
    return spelt[tail:]


def advance(before: Before, option: Option, failed: int = FAILED) -> tuple[int, Before]:
    """Return the charge one word's left boundary owes, and the state the word leaves.

    A `v` or `j` at the start of a word is an onset of one consonant, and a light syllable before it
    whose own coda holds one is heavy by position once the two are counted: the structure the parse
    printed entails a heavy weight and the parse took a light one. A coda of none leaves a single
    consonant between the vowels, which closes nothing, so that reading owes nothing. A word that
    leaves no syllable behind is passed over, because its own onset would stand between them; where
    it has none, as when a vowel-initial word elides away, the printed consonant is adjacent and is
    counted.

    Args:
        before: What the words before have left: whether a live word was seen, whether its last
            syllable is light with a coda, and the onsets silent words have left in between.
        option: The word's reading about to be placed.
        failed: What the configuration pays when the lengthening is not taken.

    Returns:
        The charge, and the state the option leaves.
    """
    seen, willing, between = before
    if not option.weights:
        gap = option.elision.onset if option.elision is not None else ''
        return 0, (seen, willing, between + gap if seen else between)
    spelt = _letters(option.syllables[0])[0] if option.syllables else ''
    charge = failed if seen and willing and not between and spelt[:1] in ('v', 'j') else 0
    last = option.syllables[-1] if option.syllables else ''
    return charge, (True, option.weights[-1] is Weight.SHORT and bool(_coda(last)), '')


def score(
    tokens: Sequence[Token],
    options: Sequence[Option],
    nuclei: Nuclei,
    failed: int = FAILED,
) -> int:
    """Return everything a parse owes for the weights and roles its structures entail.

    This is the walk the re-rank and the inline search share: one pass over the words for the vowel
    pairs, and one boundary fold for the consonants that should have closed the syllable before.

    Args:
        tokens: The line's words, in order.
        options: The reading chosen for each word.
        nuclei: The corpus's record of each pair.
        failed: What a missing lengthening pays.

    Returns:
        The charge, zero when no structure entails a weight the parse did not take.
    """
    total = sum(
        pair_cost(token, option, nuclei)
        for token, option in zip(tokens, options, strict=True)
    )
    before = START_BEFORE
    for option in options:
        charge, before = advance(before, option, failed)
        total += charge
    return total


def boundary(roles: Roles | None = None) -> Boundary:
    """Return the boundary price a run is charged at.

    Args:
        roles: The role table, whose share prices a missing lengthening, or None for the constant.

    Returns:
        The callable the decoder asks for the price of moving from one word to the next.
    """
    failed = FAILED if roles is None else (roles.entailed() or FAILED)

    def charge(before: Before, option: Option) -> tuple[int, Before]:
        """Return the charge for one word's left boundary and the state it leaves."""
        return advance(before, option, failed)

    return charge


def rerank(
    scan: Scan,
    tokens: Sequence[Token],
    nuclei: Nuclei,
    roles: Roles | None = None,
) -> Scan:
    """Return the parse of *scan* that costs least once its entailments are paid.

    The parses are the ones the decoder kept, and each is scored as its own cost plus what its
    structures entail. The winner becomes the scan, with every parse carrying its audited score, so
    that a report can show what the re-rank saw.

    Args:
        scan: The line as the decoder scanned it, with its alternatives.
        tokens: The line's words, in order.
        nuclei: The corpus's record of each pair.
        roles: The role table, whose share prices a missing lengthening, or None for the constant.

    Returns:
        The scan, re-ranked.
    """
    if not scan.path or not scan.options:
        return scan
    failed = FAILED if roles is None else (roles.entailed() or FAILED)
    candidates = [scan, *scan.others]
    scored = [
        (item.cost + score(tokens, item.options, nuclei, failed), item) for item in candidates
    ]
    scored.sort(key=lambda pair: pair[0])
    winner, rest = scored[0], scored[1:]
    return replace(
        winner[1],
        cost=winner[0],
        others=tuple(replace(item, cost=score) for score, item in rest),
    )
