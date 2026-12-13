"""What a parse owes for the weights and the roles its structures entail.

A reading that puts a pair of vowel letters inside one syllable chooses a structure, and the
structure entails a weight: a diphthong is heavy, where the same two vowels in two syllables are as
heavy as each of them is. The corpus says how often each weight is right for the pair, and this
module charges the parse for the weight it took, so that the rare reading pays even where the metre
only asked for a light syllable. A role is a structure too: a `v` or `j` at the head of a word is an
onset of one consonant, and a light syllable before it whose coda holds one should be heavy by
position, so a parse that printed the consonant and not the lengthening owes `FAILED`.

The walk reads the roles off the record, where a `u` or `i` the division read as a consonant is
printed `v` or `j`. A pair that prints one of those is not a pair of vowels and pays nothing.

It is a walk over an assembled parse rather than over a word, because the problem exists only once
the words are laid against positions.

The same walk is the measurement: run it over gold and the share of each weight is the price.

    /Users/ben/venv/py314/bin/python spike/scan_iambics.py --shape epode

"""

from __future__ import annotations

import unicodedata
from dataclasses import replace
from typing import TYPE_CHECKING

from autoscanner import prices
from autoscanner.model import Weight
from autoscanner.text import VOWELS

if TYPE_CHECKING:
    from collections.abc import Sequence

    from decoder import Scan
    from hexameter import Option, Token

    from autoscanner.nuclei import Nuclei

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


def entail(tokens: Sequence[Token], options: Sequence[Option], nuclei: Nuclei) -> int:
    """Return what a parse owes for the weights its vowel pairs took.

    Each syllable is walked for an adjacent pair of printed vowel letters that sits inside it, and
    the pair's weight is charged against the share of the corpus that weighs it the other way. A
    pair with a `v` or `j` in it is not a pair of vowels, because the division that printed one
    read it as a consonant, and a `u` the division read as a consonant is printed `v` by the same
    rule; the `u` of `qu` keeps its spelling and is skipped by the letter before it.

    Args:
        tokens: The line's words, in order.
        options: The reading chosen for each word.
        nuclei: The corpus's record of each pair.

    Returns:
        The charge, zero when no pair takes a weight the corpus rarely gives it.
    """
    total = 0
    for token, option in zip(tokens, options, strict=True):
        letters = _fold(token.text)
        printed = [_letters(text)[0] for text in option.syllables]
        folded = [_fold(text) for text in option.syllables]
        if ''.join(folded) != letters:
            # An elided syllable leaves letters the option no longer prints, so the pair positions
            # cannot be read off the spelling; the word goes uncharged rather than misread.
            continue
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
                if pair[0] == 'u' and absolute and letters[absolute - 1] == 'q':
                    continue
                final = index == last and place + 2 == len(spelt) and option.elision is None
                total += nuclei.weight_cost(pair, final, weight) or 0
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


def failed(options: Sequence[Option]) -> int:
    """Return what a parse owes for consonants it printed that should have closed a syllable.

    A `v` or `j` at the start of a word is an onset of one consonant, and a light syllable before
    it whose own coda holds one is heavy by position once the two are counted: the structure the
    parse printed entails a heavy weight and the parse took a light one. A coda of none leaves a
    single consonant between the vowels, which closes nothing, so that reading owes nothing.

    A word that leaves no syllable behind between the two is passed over, because its own onset
    would stand between them; where it has none, as when a vowel-initial word elides away, the
    printed consonant is adjacent and is counted.

    Args:
        options: The reading chosen for each word.

    Returns:
        The charge, `FAILED` for each light syllable a printed consonant should have closed.
    """
    total = 0
    before: Option | None = None
    between = ''
    for option in options:
        if not option.weights:
            if before is not None and option.elision is not None:
                between += option.elision.onset
            continue
        spelt = _letters(option.syllables[0])[0] if option.syllables else ''
        if before is not None and not between and spelt[:1] in ('v', 'j'):
            last = before.syllables[-1] if before.syllables else ''
            if before.weights[-1] is Weight.SHORT and _coda(last):
                total += FAILED
        before = option
        between = ''
    return total


def rerank(scan: Scan, tokens: Sequence[Token], nuclei: Nuclei) -> Scan:
    """Return the parse of *scan* that costs least once its entailments are paid.

    The parses are the ones the decoder kept, and each is scored as its own cost plus what its
    vowel pairs owe and what the consonants it printed should have closed. The winner becomes the
    scan, with every parse carrying its audited score, so that a report can show what the re-rank
    saw.

    Args:
        scan: The line as the decoder scanned it, with its alternatives.
        tokens: The line's words, in order.
        nuclei: The corpus's record of each pair.

    Returns:
        The scan, re-ranked.
    """
    if not scan.path or not scan.options:
        return scan
    candidates = [scan, *scan.others]
    scored = [
        (item.cost + entail(tokens, item.options, nuclei) + failed(item.options), item)
        for item in candidates
    ]
    scored.sort(key=lambda pair: pair[0])
    winner, rest = scored[0], scored[1:]
    return replace(
        winner[1],
        cost=winner[0],
        others=tuple(replace(item, cost=score) for score, item in rest),
    )
