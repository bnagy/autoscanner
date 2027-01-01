"""A word as the lattice reads it, and the types that reading produces.

The lattice turns a word into the divisions it admits and the weightings of each, and this module
holds that half of the scanner: how a token is read, what may elide, how a syllable's weight is
priced when the lexicon is silent, and the option a chosen reading becomes. It knows nothing about
the meter. The decoder asks it for the options a word offers and composes them against the
template.

Two facts about a word are deliberately kept out of it. Whether the next word leaves a syllable
behind is the line's question, so the last syllable keeps an open weight and the decoder settles it;
and how a word's count compares with the corpus's is a price the decoder charges, not something the
lattice decides.
"""

from __future__ import annotations

import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Literal

from autoscanner import prices
from autoscanner.model import Weight
from autoscanner.orthography import NormalisedWord, OrthographyProfiles, normalise
from autoscanner.quantity import Lexicon, PositionRules, Syllable, WeightReading, weightings
from autoscanner.quantity import Reading as Evidence
from autoscanner.syllabify import WordLattice
from autoscanner.text import VOWELS

#: The vowels a word may end in and still elide. Gold names only these, never ``y`` or a pair.
ELIDABLE = frozenset('aeiou')

#: Words whose final ``-que`` belongs to the headword rather than to an enclitic.
NOT_ENCLITIC = frozenset(
    {'atque', 'neque', 'quoque', 'namque', 'denique', 'itaque', 'usque', 'undique', 'utique'}
)

#: What the word after a silent word must be doing.
NONE = 'none'
OWN = 'own'
PRODELIDED = 'prodelided'
CONSONANT = 'consonant'
VOWEL = 'vowel'

#: What the word after a silent word must be doing, as a type.
Pending = Literal['none', 'own', 'prodelided', 'consonant', 'vowel']


class Elision(StrEnum):
    """Why a syllable left the sequence."""

    STANDARD = 'standard'
    PRODELISION = 'prodelision'
    ENCLITIC = 'enclitic'


@dataclass(frozen=True, slots=True)
class Elided:
    """What a phenomenon took out of the line, and the word break it stood at.

    ``onset`` is what survives the loss and attaches to the next syllable, and ``residual`` is what
    is lost: the nucleus and whatever followed it. Eliding `-se` from `posse` leaves `s` to open the
    next syllable and loses `e`, which is why the surviving letters belong in two places rather than
    one.
    """

    kind: Elision
    onset: str
    residual: str
    break_at: int


@dataclass(frozen=True, slots=True)
class Option:
    """One way a word fills its place in the line."""

    weights: tuple[Weight, ...]
    syllables: tuple[str, ...]
    cost: float
    cuts: tuple[int, ...]
    rules: tuple[str, ...]
    elision: Elided | None = None
    after_silent: bool = False
    #: Whether this reading prodelides the following `est`, which must then leave no syllable.
    prodelides: bool = False
    extra: str = ''
    #: What this reading makes of a word-initial `i` or `u`, when it has one.
    starts: str | None = None
    #: What it requires the next word to make of its own opening `i` or `u`.
    requires: str | None = None

    @property
    def silent(self) -> bool:
        """Return whether the word leaves no syllable behind.

        Returns:
            True when the word contributes nothing to the weight sequence.
        """
        return not self.weights


@dataclass(frozen=True, slots=True)
class Reading:
    """One division and weighting of a word, with the last weight left to the line."""

    syllables: tuple[Syllable, ...]
    cost: float
    cuts: tuple[int, ...]
    rules: tuple[str, ...]
    elidable: bool


@dataclass(frozen=True, slots=True)
class Split:
    """A token read as a host plus an enclitic.

    ``consonants`` holds the positions of the enclitic's letters that are consonants whatever
    letter normalisation left there, and ``syllables`` is how many syllables the enclitic takes,
    which is what separates the host's count from the token's.
    """

    evidence: tuple[Evidence, ...]
    consonants: frozenset[int]
    host: str
    clitic: str
    syllables: int
    weight_readings: tuple[WeightReading, ...] = ()

    @property
    def tag(self) -> str:
        """Return the split as the one tag a reading carries.

        Returns:
            The host and the clitic, joined so a reader of a record can see both.
        """
        return f'{self.host}+{self.clitic}'


@dataclass(frozen=True, slots=True)
class Token:
    """A word of the line, read far enough to place its neighbours around it."""

    text: str
    letters: str
    onset: str
    soft: bool
    elidable: bool
    est: bool




def opens_consonantally(letters: str) -> bool:
    """Return whether a word begins with the consonant an `i` or `u` usually is.

    A word-initial `u` before a vowel is a consonant whatever the vowel: `uir`, `uae`,
    `uocibus`, `uulgus`. A word-initial `i` is a consonant before `a`, `o` and `u` — `iam`,
    `iocus`, `ius` — but before `e` and `i` it is a vowel, which is the shape of the verbs of
    `eo` and `ire`: `ierit` is *i-e-rit*, `iit` is *i-it*. Consonantal `ie-` is rare enough to
    be left to the line rather than assumed.

    Args:
        letters: The word's normalised letters.

    Returns:
        True when the opening letter is to be read as a consonant.
    """
    if len(letters) < 2:
        return False
    first, second = letters[0], letters[1]
    if second not in VOWELS:
        return False
    if first == 'u':
        return True
    return first == 'i' and second in 'aou'


def _spelt_consonant(word: NormalisedWord) -> bool:
    """Return whether the corpus spells the word's first letter as a consonant.

    The corpus prints `j` for a consonantal `i` and `v` for a consonantal `u` (`jam` 9,591 times
    against `iam` 31, measured 2026-12-12), so a word so printed begins with a consonant whatever
    its first letter normalises to. The rules for an `i`-spelled word cannot see this: `jējūnae`
    normalises to `ieiiunae`, whose first letter before `e` is a vowel by the shape of the verbs of
    `eo` and `ire`, and that reading offers an elision before a consonant and a syllable too many.

    Args:
        word: The normalised word, whose letters keep the printed character.

    Returns:
        True when the first printed letter is `j` or `v`.
    """
    return bool(word.letters) and word.letters[0].source.lower() in ('j', 'v')


def onset_of(letters: str, hard: bool = False) -> str:
    """Return the consonants a word begins with, up to its first nucleus.

    A ``u`` or ``i`` that opens a word and is followed by a vowel is read as the consonant it
    usually is, so that ``uirumque`` begins with a consonant and ``iam`` with a consonantal `i`.
    Inside a word the reading belongs to the lattice, which offers both at their own prices:
    ``fuit`` is *fu-it* and its ``u`` is a vowel.

    Args:
        letters: The word's normalised letters.
        hard: Whether the corpus spelled the first letter as a consonant, which settles the letter
            the rules for `i` and `u` would otherwise have to guess at.

    Returns:
        The leading consonants, possibly empty, with the ``u`` of ``qu`` counted as one.
    """
    out = ''
    for index, char in enumerate(letters):
        part_of_qu = char == 'u' and index and letters[index - 1] == 'q'
        if char in VOWELS and not part_of_qu:
            if index == 0 and (hard or opens_consonantally(letters)):
                return out + char
            break
        out += char
    return out


def _elidable_end(letters: str) -> bool:
    """Return whether a word ends in a vowel, or a vowel and ``m``, that may elide.

    Args:
        letters: The word's normalised letters.

    Returns:
        True when the last letter is an elidable vowel, or ``m`` after one.
    """
    return letters[-1] in ELIDABLE or (letters[-1] == 'm' and letters[-2:-1] in ELIDABLE)


def token_of(text: str, profiles: OrthographyProfiles) -> Token:
    """Read one word into the facts its neighbours need.

    Args:
        text: The word as printed.
        profiles: The orthographies to read it in.

    Returns:
        The token, whose letters are empty when the word has none.
    """
    word = normalise(text, profiles.for_text(text))
    letters = word.normalised
    onset = onset_of(letters, hard=_spelt_consonant(word))
    return Token(
        text=text,
        letters=letters,
        onset=onset,
        soft=onset in ('', 'h'),
        elidable=bool(letters) and _elidable_end(letters),
        est=letters in ('est', 'es'),
    )


class LicenceError(Exception):
    """A licensed scansion entry omits or contradicts something the loader needs."""


@dataclass(frozen=True, slots=True)
class Licence:
    """One licensed alternative scansion kept in the knowledge base."""

    syllables: tuple[str, ...]
    weights: tuple[Weight, ...]
    price: str


def load_licences(path: Path) -> dict[str, tuple[Licence, ...]]:
    """Return the licensed alternative scansions the knowledge base records.

    A licence names a word, the syllables and weights it may carry, the price key that sets
    what the reading costs, and the evidence for it. Its reading is offered beside the ordinary
    readings rather than replacing them, so the meter can price the exception against them.

    Args:
        path: The exceptions file.

    Returns:
        Each word's licensed readings, in the order the file states them.

    Raises:
        LicenceError: If an entry lacks a field, has an unknown weight or price, or has a
            different number of weights and syllables.
    """
    marks = {'S': Weight.LONG, 'w': Weight.SHORT, '?': Weight.UNKNOWN}
    data = tomllib.loads(path.read_text(encoding='utf-8'))
    out: dict[str, list[Licence]] = {}
    for entry in data.get('licence', ()):
        missing = [
            field
            for field in ('letters', 'syllables', 'weights', 'price', 'source')
            if field not in entry
        ]
        if missing:
            raise LicenceError(f'{path}: a licence needs {missing[0]!r}')
        letters = str(entry['letters']).lower()
        if not letters or not letters.isalpha():
            raise LicenceError(f'{path}: licence {letters!r} is not a word')
        syllables = tuple(str(item) for item in entry['syllables'])
        if not syllables or any(not item for item in syllables):
            raise LicenceError(f'{path}: licence {letters!r} has no syllables')
        try:
            weights = tuple(marks[mark] for mark in str(entry['weights']))
        except KeyError as error:
            raise LicenceError(f'{path}: licence {letters!r} has an unknown weight') from error
        if len(weights) != len(syllables):
            raise LicenceError(f'{path}: licence {letters!r} states unequal syllables and weights')
        price = str(entry['price']).lower()
        if not price or not hasattr(prices, price.upper()):
            raise LicenceError(f'{path}: licence {letters!r} names an unknown price {price!r}')
        if not str(entry['source']).strip():
            raise LicenceError(f'{path}: licence {letters!r} has no source')
        out.setdefault(letters, []).append(
            Licence(syllables=syllables, weights=weights, price=price)
        )
    return {key: tuple(value) for key, value in out.items()}


def load_compressions(path: Path) -> dict[str, tuple[tuple[str, ...], tuple[Weight, ...]]]:
    """Return the compressions the knowledge base records, keyed by the word's letters.

    A compression is a reading the rules cannot produce, so it carries its own syllables and weights
    rather than being derived, and it names the count that supports it.

    Args:
        path: The compressions file.

    Returns:
        Each word's syllables and weights.

    Raises:
        KeyError: If an entry names a weight that does not exist.
    """
    marks = {'S': Weight.LONG, 'w': Weight.SHORT, '?': Weight.UNKNOWN}
    data = tomllib.loads(path.read_text(encoding='utf-8'))
    out = {}
    for entry in data.get('compression', ()):
        weights = tuple(marks[mark] for mark in entry['weights'])
        out[entry['letters']] = (tuple(entry['syllables']), weights)
    return out




@dataclass(frozen=True, slots=True)
class _OneWord:
    """A lexicon view that answers every key with the readings of one word.

    A token whose enclitic has been split off is not a key the lexicon holds, but its host's
    readings are what the reader needs, and `weightings` asks for them by key. This answers with
    them whatever key it is asked, which keeps the split out of every caller but this one.
    """

    known: tuple[Evidence, ...]

    def readings(self, key: str) -> tuple[Evidence, ...]:
        """Return the readings this view holds.

        Args:
            key: The key asked for, which this view ignores.

        Returns:
            The readings of the one word this view stands for.
        """
        return self.known


def _vowel_slots(letters: str) -> int:
    """Return how many vowel slots a form has, the `u` of `qu` excluded.

    Args:
        letters: The form's normalised letters.

    Returns:
        The number of vowels a reading must state a length for.
    """
    return sum(
        1
        for index, char in enumerate(letters)
        if char in VOWELS and not (char == 'u' and index and letters[index - 1] == 'q')
    )


def _silence(syllables: Sequence[Syllable]) -> int:
    """Return what an evidence ladder charged for the vowels it could not speak about.

    An unknown vowel is charged twice: once for the length nothing states, and once for the choice
    of weight that follows from it. Both are refunded so that the silence can be charged once for
    the word, because a charge that scales with the syllable count decides how long the word is.

    Args:
        syllables: The syllables of one weighting.

    Returns:
        The charge to refund, zero when every vowel was spoken for.
    """
    charge = 0
    for syllable in syllables:
        if syllable.nucleus.evidence == 'unknown':
            charge += prices.UNKNOWN_VOWEL_COST
        if 'unknown-vowel' in syllable.rules:
            charge += prices.UNKNOWN_VOWEL_COST
    return charge


def _silence_owed(
    word: NormalisedWord,
    lattice: WordLattice,
    view: Lexicon,
    rules: PositionRules,
    stems: Mapping[str, str] | None = None,
) -> int:
    """Return the flat charge the word owes for a vowel its best evidence leaves unsettled.

    The charge is judged on the word's widest division, in which every vowel the word writes is a
    syllable of its own, so that no division can escape it by merging the vowel away. When even the
    cheapest weighting there is silent about a vowel, the word owes the flat charge whether or not a
    narrower division contrives to describe it, and a consonantal i or u, or a diphthong, that
    swallows the vowel
    buys nothing.

    Args:
        word: The normalised word.
        lattice: The word's divisions.
        view: The evidence the word answers to.
        rules: The position rules in force.
        stems: Stem prefixes by lemma and part of speech for fallback readings, or None.

    Returns:
        `SILENT_WORD_COST` when the word's best evidence is silent, and zero when it is not.
    """
    if not lattice.divisions:
        return 0
    widest = lattice.divisions[0]
    options = weightings(word, widest, view, rules, stems=stems)
    if not options:
        return 0
    return prices.SILENT_WORD_COST if min(_silence(option.syllables) for option in options) else 0


def _weights(syllables: Sequence[Syllable]) -> tuple[Weight, ...]:
    """Return the weights of syllables the division and the vowel already decided.

    Args:
        syllables: The syllables of one reading, the last of which may be open.

    Returns:
        One weight per syllable.
    """
    return tuple(syllable.weight for syllable in syllables)


def _texts(syllables: Sequence[Syllable]) -> tuple[str, ...]:
    """Return each syllable spelled as its parts spell it.

    Args:
        syllables: The syllables of one reading.

    Returns:
        One string per syllable, of normalised letters.
    """
    return tuple(_text(syllable, syllable.coda) for syllable in syllables)


def _spelt(letters: str) -> str:
    """Return consonants spelled as the role they were read with.

    A `u` or `i` of an onset or a coda is a consonant by the time a syllable has one. An `i` is
    printed `j`, and a `u` is printed `v`, except after `q` or `g`, where the `u` belongs to the
    labiovelar and is spelled with it: `qu` and the `ngu` of `sanguis` keep their `u`. No other
    consonant takes a consonantal `u`, so `su` or `hu` in an onset cannot be a consonant plus
    `/w/`: `suauis` and `huic` take their `u` into the nucleus, and a syllable that tried to read
    one as a consonant would print `sv` or `hv`, which is what the record should show it did.

    Args:
        letters: An onset or a coda, as normalised letters.

    Returns:
        The same letters, with `i` written `j` and a consonant `u` written `v` unless the `q` or
        `g` before it takes the `u`.
    """
    out: list[str] = []
    for index, char in enumerate(letters):
        if char == 'u' and index and letters[index - 1] in 'qg':
            out.append('u')
        else:
            out.append('j' if char == 'i' else 'v' if char == 'u' else char)
    return ''.join(out)


def _text(syllable: Syllable, coda: str) -> str:
    """Return one syllable's letters, with its coda possibly extended by a neighbour.

    Args:
        syllable: The syllable.
        coda: The consonants closing it, which may include letters of a syllable that elided.

    Returns:
        The onset, the nucleus and the coda, as normalised letters, with the consonants printed
        `v` or `j` where the division read a `u` or `i` as one.
    """
    return _spelt(syllable.onset) + syllable.nucleus.letters + _spelt(coda)


def _elidable(syllable: Syllable, diphthongs: frozenset[str] = frozenset()) -> bool:
    """Return whether a word's last syllable may be elided.

    A diphthong elides as readily as a single vowel, which gold confirms: `quae` before `in` loses
    its syllable in *Aeneid* 1.109. A joined pair that is not one of the orthography's diphthongs
    is not a single elidable nucleus, so `om|nia` cannot lose its `ia` in one elision.

    Args:
        syllable: The word's last syllable.
        diphthongs: The pairs the orthography reads as one long nucleus.

    Returns:
        True when the nucleus is one elidable vowel or a diphthong, and nothing but ``m`` follows.
    """
    letters = syllable.nucleus.letters
    return (
        (len(letters) == 1 and letters in ELIDABLE) or letters in diphthongs
    ) and syllable.coda in ('', 'm')


def _kind(token: Token) -> Elision:
    """Return which of the three phenomena an elision of this word's last syllable is.

    Args:
        token: The word being elided.

    Returns:
        ``enclitic`` when a host stands before the ``-que`` inside the word, else ``standard``.
    """
    letters = token.letters
    if (
        letters.endswith('que')
        and letters not in NOT_ENCLITIC
        and any(char in ELIDABLE for char in letters[:-3])
    ):
        return Elision.ENCLITIC
    return Elision.STANDARD


def _fits(option: Option, pending: Pending) -> bool:
    """Return whether an option satisfies what the word before it required.

    ``none`` is the absence of a requirement, not a demand that the word be heard: a word may
    elide entirely of its own accord, and only the word before it has an opinion about whether it
    does.

    Args:
        option: The option being considered for a word.
        pending: What that word must be doing, from :func:`_pending_for`.

    Returns:
        True if the option is compatible.
    """
    if option.elision is not None and option.elision.kind is Elision.PRODELISION:
        return pending == PRODELIDED and option.silent
    if pending == NONE:
        return True
    if pending in (CONSONANT, VOWEL):
        # A word that leaves no syllable behind cannot contradict what the word before it
        # required of the letter it would have begun with.
        return option.starts == pending if option.starts is not None else option.silent
    if option.elision is None:
        return False
    if pending == OWN:
        return option.silent and option.elision.kind is not Elision.PRODELISION
    return option.silent and option.elision.kind is Elision.PRODELISION


def _pending_for(option: Option) -> Pending:
    """Return what the word after *option* must be doing.

    Args:
        option: The option chosen for a word.

    Returns:
        ``prodelided`` after a word that prodelided, ``own`` after one that assumed its neighbour
        leaves no syllable, and ``none`` otherwise.
    """
    if option.requires is not None:
        return option.requires  # type: ignore[return-value]
    if option.prodelides:
        return PRODELIDED
    return OWN if option.after_silent else NONE


def _following(tokens: Sequence[Token], index: int, silent: bool) -> str:
    """Return the consonants that follow one word of the line.

    Args:
        tokens: The line's words.
        index: The word whose last syllable is being weighted.
        silent: Whether the word after it is expected to leave no syllable behind, in which case
            its own consonants still stand and the word after it follows them.

    Returns:
        The consonant run, possibly empty.
    """
    if index + 1 >= len(tokens):
        return ''
    run = tokens[index + 1].onset
    if silent and index + 2 < len(tokens):
        run += tokens[index + 2].onset
    return run


def _runs(tokens: Sequence[Token], index: int, silent: bool) -> list[tuple[str, str | None]]:
    """Return the consonant runs that may follow a word, one per reading of what follows it.

    The consonants after a word weight its last syllable, and a word beginning with `i` or `u`
    begins with a letter the position rules count as a consonant until that word's own reading says
    otherwise. `iit` is two syllables, `i|it`, so `men` in `nōmen iit` has a coda of one, position
    does not apply, and its short `e` makes it light; the run that keeps the `i` as a consonant
    supplies the second consonant and makes it heavy. Both are offered and the decoder chooses,
    which is what keeps the last weight of a word a question about the next word's reading rather
    than about its spelling.

    Args:
        tokens: The line's words.
        index: The word whose last syllable is being weighted.
        silent: Whether the word after it is expected to leave no syllable behind.

    Returns:
        The runs, the letter-based one first, each with what it says the next word's
        opening letter is: a consonant, or a vowel the word itself must then read.
    """
    run = _following(tokens, index, silent)
    if run[:1] in ('i', 'u'):
        return [(run, CONSONANT), (run[1:], VOWEL)]
    return [(run, None)]


