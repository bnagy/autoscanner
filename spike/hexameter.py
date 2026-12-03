"""Scan a line of dactylic hexameter, choosing divisions and weights together.

The spike in ``oracle_budget.py`` measured what it costs to choose each word's analysis without
the line; this module chooses them with it. Every word offers the readings its lattice and its
weights allow, the meter states which sequences of weights are legal, and a search composes the
two: it keeps, at each word and each position of the template, only the cheapest way of arriving
there, so the choice of division and the choice of weight are made by one decision.

Three phenomena take a syllable out of the sequence. All three are inferred from the text rather
than read from gold, because gold's marks are one opinion and this project may disagree.

``standard``
    a word-final vowel, or a vowel and ``m``, is lost before a word beginning with a vowel or
    ``h``, and the consonants that stood before it close the preceding syllable.
``prodelision``
    the initial vowel of ``est`` or ``es`` is lost after an elidable word, so the host keeps its
    own vowel and the letters of ``st`` close it.
``enclitic``
    the same loss in a word ending in ``-que``, kept apart because the word break it stands at
    is claimed not to disappear with it.

All 5,405 elisions gold records in the Aeneid are the word's last syllable, whose nucleus is one
of ``a``, ``e``, ``i``, ``o`` and ``u`` optionally followed by ``m``, before a word beginning with
a vowel (5,028) or ``h`` (377); measured 2026-12-01 from the artefact. That is the rule
implemented here, so the three types differ in what they say about the word break rather than in
what they take out of the line.

The one part of the context a word cannot see for itself is the weight of its last syllable, which
depends on the consonants that follow it. A reading therefore leaves the last weight open, and the
search carries whether the word after a word is expected to leave no syllable behind: a word that
elides still hands the preceding syllable its own consonants, and a word fully elided hands on the
consonants that remain.
"""

from __future__ import annotations

import json
import tomllib
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from itertools import product
from pathlib import Path
from typing import Literal

from autoscanner import clitics as enclitics
from autoscanner.counts import Counts
from autoscanner.model import Weight
from autoscanner.orthography import (
    NormalisedWord,
    OrthographyProfile,
    OrthographyProfiles,
    normalise,
)
from autoscanner.quantity import (
    Length,
    Lexicon,
    PositionRules,
    Syllable,
    weight_options,
    weightings,
)
from autoscanner.quantity import (
    Reading as Evidence,
)
from autoscanner.syllabify import (
    Clusters,
    Division,
    SyllableRules,
    WordLattice,
    divisions,
    roles,
)
from autoscanner.text import VOWELS

#: What the decoder charges for a reading the meter would rather not see.
#:
#: A doubled vowel is a disyllable in Latin and a join of one is a contraction: `studiis` is
#: *stu-di-is* in 319 of 356 Aeneid tokens and one syllable in the 37 that are really a long vowel.
#: `ee` runs the other way, because the pair arises at a prefix boundary and the corpus joins it:
#: `deesse` and `deerat` are joined in 45 of 46 instances across the corpus, and `deest` is one
#: syllable in ten of its thirteen, the three exceptions all Statius.
GEMINATE_COST = 10
EE_SPLIT_COST = 6

#: What the decoder charges for a spondaic fifth foot.
#:
#: A dactylic hexameter ends in a dactyl then a spondee, and the exceptions are the spondaic lines a
#: handbook marks as such. The Aeneid has 18 of them, and the scanner chose a spondaic fifth foot on
#: 285 lines before this price existed, so the corpus affords a strong preference here.
SPONDAIC_COST = 10

#: The hexameter: five feet that are a dactyl or a spondee, then a heavy syllable and an anceps.
#: Each alternative carries what it costs the decoder to choose it, so the shape of a line can be
#: preferred without being enforced: a spondaic fifth foot still scans, at a price that names it.
FEET: tuple[tuple[tuple[str, int], ...], ...] = (
    (('Sww', 0), ('SS', 0)),
    (('Sww', 0), ('SS', 0)),
    (('Sww', 0), ('SS', 0)),
    (('Sww', 0), ('SS', 0)),
    (('Sww', 0), ('SS', SPONDAIC_COST)),
    (('Sx', 0),),
)

#: What each position of a template admits.
ADMITS: dict[str, tuple[Weight, ...]] = {
    'S': (Weight.LONG,),
    'w': (Weight.SHORT,),
    'x': (Weight.LONG, Weight.SHORT),
}

#: The set of positions the matcher has reached, one offset per template still alive.
State = frozenset[tuple[int, int]]

#: What it costs to reach for a licence, so that a line which uses one on every foot stands out.
ELISION_COST = 1
PRODELISION_COST = 0
HIATUS_COST = 3

#: The vowels a word may end in and still elide. Gold names only these, never ``y`` or a pair.
ELIDABLE = frozenset('aeiou')

#: What the decoder charges for a glide, by where the letter stands. A ``u`` or ``i`` that opens a
#: word is a consonant in the overwhelming majority of cases — *uērus*, *uentus*, *uia*, *iam* — and
#: one inside the word is a vowel more often than not — *maria*, *Ītaliam*, *fuit* — so the two
#: positions are priced apart. The charges matter because the template admits thirteen syllables as
#: readily as seventeen, so nothing else stops the scanner shrinking a line by calling a vowel a
#: glide: the corpus reads a ``u`` before a vowel as a consonant 4,772 times to 1,121 in the
#: Aeneid and an ``i`` as a vowel 3,217 times to 1,574, measured 2026-12-01.
GLIDE_ONSET_COST = 0
GLIDE_U_COST = 2
GLIDE_I_COST = 2

#: What the decoder charges for joining two vowels the profile does not call a diphthong.
JOIN_COST = 1

#: What the decoder charges for joining a pair of vowels the corpus never joins.
#:
#: The join price was flat, one for any pair the orthography does not call a diphthong, which said
#: only that silence is not evidence for a diphthong. The corpus says much more than that: `ae`
#: stands inside one syllable in 99.82% of the tokens it appears in and `io` in 2.14% at the end of
#: a word, so a flat price cannot separate `siluae` from `subiciō`. The table in
#: `artefacts/nuclei-corpus` records each pair at each position, and a pair is charged in proportion
#: to the share of the corpus that divides it: nothing for `ae`, the whole of `NUCLEUS_MAX_COST` for
#: a pair never joined.
NUCLEUS_MAX_COST = 20


#: What the decoder charges for a reading whose syllable count the corpus contradicts.
#:
#: A count is weaker knowledge than a vowel's length and stronger than any letter-level prior: it
#: says only how many syllables a form is used with, which is exactly the question the letters leave
#: open and exactly the question a line is broken by. The charge is per syllable of difference, so a
#: reading one syllable away stays available and a reading two away is a last resort. It is a price
#: and never a filter, because a form the corpus uses one way may still be used another in a line
#: whose metre leaves no choice. Forty is where the gain stops once the division, the unsupported
#: length and the fragment's break are priced as well: on the Aeneid, ten agrees with gold on 9,738
#: lines, twenty on 9,812, forty on 9,813 and eighty on 9,813, and against pedecerto 9,656, 9,728,
#: 9,730 and 9,730 over the same runs, measured 2026-12-02. Twenty was the figure while the count
#: was the only evidence the decoder read; with the boundary and the length priced too the count can
#: be trusted a little further, and forty recovers the line twenty gives away without losing
#: pedecerto.
COUNT_PENALTY = 40

#: What the decoder refunds for a vowel the evidence never spoke about, and what it charges once
#: for the silence.
#:
#: M2 prices an unknown vowel at four for the missing length and four for the choice of weight, so
#: a word the lexicon does not know costs eight a syllable and a reading with more syllables always
#: costs more. That is a bias about length rather than about Latin, and it decides compounds the
#: dictionaries miss: `studiisque` gives three syllables if its first `i` is a glide and four if it
#: is a vowel, and the difference in silence bought the wrong one. Refunding the silence and
#: charging it once per word leaves the divisions to compete on their own merits.
UNKNOWN_VOWEL_COST = 4
SILENT_WORD_COST = 8

#: What a compression costs when a line cannot be scanned any other way.
#:
#: A compression is a reading the rules cannot produce, such as `dehinc` with one syllable, kept in
#: `knowledge/syllabify/compressions.toml` with the count behind it. It is offered only on a second
#: pass, after the ordinary readings have failed to fill the meter, and priced high enough that it
#: cannot win a line the ordinary readings can scan at all.
COMPRESSION_COST = 40

#: What the decoder charges for drawing a syllable boundary where the corpus draws it elsewhere.
#:
#: Every form the counts artefact holds also carries the division the corpus uses it with, and that
#: division is a statement about where the syllables fall rather than about how the letters are
#: spelled. It is the only phonotactic evidence the project has that was learned from the whole
#: corpus rather than from the work being scanned: `puluis` divides `pul|vis` in thirty of thirty
#: tokens outside the Aeneid, so a reading that makes the ``u`` a vowel and joins it to the ``i`` is
#: contradicted by every use of the form. The charge is per boundary that one side draws and the
#: other does not, because a division that differs in one place is a smaller error than one that
#: differs in two. It is a price and never a filter, for the reason the count price is one: a form
#: the corpus uses one way may still divide another way in a line whose metre leaves no choice.
#:
#: The ladder is short because the evidence decides at any price above nothing: on the Aeneid, gold
#: agreement is 9,767 lines with the price off, 9,774 at four, 9,773 at ten and twenty, and 9,774 at
#: forty, and pedecerto agreement is 9,696, 9,703, 9,703 and 9,702 over the same runs. Four is
#: therefore the price: it is the smallest charge that captures the whole gain, and it leaves the
#: evidence a tie-breaker rather than a throttle. The number of Aeneid tokens whose boundaries
#: disagree with the recorded division falls from 424 to 18 at that price, measured 2026-12-02.
DIVISION_PENALTY = 4

#: What a fragment pays for stopping at the end of a foot rather than inside one.
#:
#: A verse that stops part way stops where a caesura falls more often than at a foot end, and a
#: caesura falls after the arsis of a foot: of the fifty-eight fragments in the Aeneid, gold ends
#: one syllable into a foot forty-eight times, two syllables into one once, and at a foot end eight
#: times. So a break one syllable into a foot is free, a break two syllables into one costs half,
#: and a break at a foot end costs the whole charge. The rule says nothing about any particular
#: verse, which is what keeps it a statement about the meter rather than a patch for the lines it
#: fixes. Four is where the charge stops changing anything: with unsupported length at four, gold
#: agreement is 9,812 lines at four and at ten and 9,806 at twenty, so the ties it decides are all
#: decided by four and twenty begins to override lines the meter had already settled.
CAESURA_COST = 4

#: Words whose final ``-que`` belongs to the headword rather than to an enclitic.
NOT_ENCLITIC = frozenset(
    {'atque', 'neque', 'quoque', 'namque', 'denique', 'itaque', 'usque', 'undique', 'utique'}
)

#: What the word after a silent word must be doing.
NONE = 'none'
OWN = 'own'
PRODELIDED = 'prodelided'
Pending = Literal['none', 'own', 'prodelided']

#: The statuses a line may have, in the order the scanner tries them.
OK = 'ok'
HYPERMETRIC = 'hypermetric'
PARTIAL = 'partial'
UNSCANNABLE = 'unscannable'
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
    cost: int
    cuts: tuple[int, ...]
    rules: tuple[str, ...]
    elision: Elided | None = None
    after_silent: bool = False
    extra: str = ''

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
    cost: int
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

    @property
    def tag(self) -> str:
        """Return the split as the one tag a reading carries.

        Returns:
            The host and the clitic, joined so a reader of a record can see both.
        """
        return f'{self.host}+{self.clitic}'


@dataclass(frozen=True, slots=True)
class NucleusPair:
    """One pair of adjacent vowel letters, as the corpus divides it."""

    letters: str
    final: bool
    tokens: int
    joined: int
    source: str = ''

    @property
    def share(self) -> float:
        """Return the share of the pair's tokens that put both letters in one syllable.

        Returns:
            The share, or nothing when the corpus has no tokens for the pair.
        """
        return self.joined / self.tokens if self.tokens else 0.0


class NucleiError(Exception):
    """A nuclei artefact omits something the loader refuses to guess."""


class Nuclei:
    """What the corpus does with each pair of adjacent vowels, and what joining one costs."""

    def __init__(self, entries: Mapping[tuple[str, bool], NucleusPair]) -> None:
        """Store the table.

        Args:
            entries: One entry per pair, keyed by its letters and whether it ends a word.
        """
        self.entries = dict(entries)

    def of(self, pair: str, final: bool) -> NucleusPair | None:
        """Return the corpus's record of a pair.

        Args:
            pair: The two letters.
            final: Whether the pair ends its word, which is asked for first.

        Returns:
            The entry, or None when the corpus has no tokens for the pair at either position.
        """
        return self.entries.get((pair, final)) or self.entries.get((pair, not final))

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
        return round(NUCLEUS_MAX_COST * (1 - entry.share))

    @classmethod
    def load(cls, path: Path) -> Nuclei:
        """Return the table an artefact directory holds.

        Args:
            path: The directory holding ``nuclei.jsonl``.

        Returns:
            The table.

        Raises:
            NucleiError: If a record is malformed or a pair repeats at one position.
        """
        entries: dict[tuple[str, bool], NucleusPair] = {}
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
                        source=str(record.get('source') or ''),
                    )
                except (KeyError, TypeError, ValueError) as error:
                    raise NucleiError(f'{source}:{number} is malformed: {raw!r}') from error
                key = (pair.letters, pair.final)
                if key in entries:
                    raise NucleiError(f'{source}:{number} repeats {pair.letters!r}')
                entries[key] = pair
        return cls(entries=entries)


@dataclass(frozen=True, slots=True)
class Token:
    """A word of the line, read far enough to place its neighbours around it."""

    text: str
    letters: str
    onset: str
    soft: bool
    elidable: bool
    est: bool


@dataclass(frozen=True, slots=True)
class Scan:
    """What the scanner made of one line.

    ``path`` is false when no parse exists and the options are each word's cheapest reading
    instead: they are a diagnosis of the failure, not a scansion of the line, and nothing may
    read them as one.
    """

    status: str
    cost: int
    options: tuple[Option, ...]
    marks: str = ''
    feet: tuple[int, ...] = ()
    extra: str = ''
    reached: int = 0
    note: str = ''
    path: bool = True
    licences: tuple[str, ...] = ()
    spondaic: bool = False

    @property
    def syllables(self) -> int:
        """Return how many syllables the scan put in the line.

        Returns:
            The length of the weight sequence, after any elision.
        """
        return sum(len(option.weights) for option in self.options)

    @property
    def elisions(self) -> tuple[Elided, ...]:
        """Return the elisions the scan used, in word order.

        Returns:
            One record per syllable that left the sequence.
        """
        return tuple(option.elision for option in self.options if option.elision is not None)


def _fill(alternative: str) -> tuple[str, ...]:
    """Return every concrete sequence one foot's alternative stands for.

    Args:
        alternative: A foot such as ``Sww``, ``SS`` or ``Sx``.

    Returns:
        The alternative with each anceps settled both ways.
    """
    places = [index for index, mark in enumerate(alternative) if mark == 'x']
    out = []
    for choice in product('Sw', repeat=len(places)):
        marks = list(alternative)
        for index, mark in zip(places, choice, strict=True):
            marks[index] = mark
        out.append(''.join(marks))
    return tuple(out)


def _variants() -> tuple[tuple[str, ...], tuple[int, ...]]:
    """Return every weight sequence the hexameter admits, and what each costs.

    Returns:
        The 64 concrete templates, one per reading of the feet, and the price of each.
    """
    pairs: list[tuple[str, int]] = [('', 0)]
    for alternatives in FEET:
        pairs = [
            (prefix + filled, cost + extra)
            for prefix, cost in pairs
            for alternative, extra in alternatives
            for filled in _fill(alternative)
        ]
    return tuple(text for text, _ in pairs), tuple(cost for _, cost in pairs)


VARIANTS, VARIANT_COST = _variants()


def _boundaries(variant: str) -> tuple[int, ...]:
    """Return the offset at which each foot of *variant* ends.

    A concrete template is a concatenation of blocks of two and three positions that reads
    unambiguously from the left, so its feet are recovered by taking two positions where they are
    both heavy and three otherwise.

    Args:
        variant: One concrete template.

    Returns:
        One offset per foot, ascending, the last being the template's length.
    """
    out = []
    offset = 0
    for _ in FEET:
        offset += 2 if variant[offset : offset + 2] == 'SS' else 3
        out.append(offset)
    return tuple(out)


BOUNDARIES = tuple(_boundaries(variant) for variant in VARIANTS)

#: Every state the matcher can begin in: each variant at its first position.
START: State = frozenset((index, 0) for index in range(len(VARIANTS)))


def advance(state: State, weights: Sequence[Weight]) -> State | None:
    """Return the state after consuming *weights*, or None if the template admits no such line.

    Args:
        state: The positions the matcher has reached in each variant still alive.
        weights: The weights the next word contributes.

    Returns:
        The next state, or None when every variant has failed.
    """
    for weight in weights:
        state = frozenset(
            (variant, offset + 1)
            for variant, offset in state
            if offset < len(VARIANTS[variant]) and weight in ADMITS[VARIANTS[variant][offset]]
        )
        if not state:
            return None
    return state


def complete(state: State) -> bool:
    """Return whether the template is filled exactly.

    Args:
        state: The positions the matcher has reached.

    Returns:
        True if some variant has consumed the whole sequence.
    """
    return any(offset == len(VARIANTS[variant]) for variant, offset in state)


def completion_cost(state: State) -> int | None:
    """Return what the cheapest template in *state* costs, or None if none is complete.

    Args:
        state: The positions the matcher has reached.

    Returns:
        The price of the cheapest completed variant, or None when the line is not filled.
    """
    costs = [
        VARIANT_COST[variant]
        for variant, offset in state
        if offset == len(VARIANTS[variant])
    ]
    return min(costs) if costs else None


def feet_filled(state: State) -> int:
    """Return how many whole feet the furthest live variant has filled.

    Args:
        state: The positions the matcher has reached.

    Returns:
        The largest number of complete feet any path still alive has reached.
    """
    return max(
        sum(1 for boundary in BOUNDARIES[variant] if boundary <= offset)
        for variant, offset in state
    )


def onset_of(letters: str) -> str:
    """Return the consonants a word begins with, up to its first nucleus.

    A ``u`` or ``i`` that opens a word and is followed by a vowel is read as the consonant it
    usually is, so that ``uirumque`` begins with a consonant and ``iam`` with a glide. Inside a
    word the reading belongs to the lattice, which offers both at their own prices: ``fuit`` is
    *fu-it* and its ``u`` is a vowel.

    Args:
        letters: The word's normalised letters.

    Returns:
        The leading consonants, possibly empty, with the ``u`` of ``qu`` counted as one.
    """
    out = ''
    for index, char in enumerate(letters):
        following = letters[index + 1 : index + 2]
        part_of_qu = char == 'u' and index and letters[index - 1] == 'q'
        if char in VOWELS and not part_of_qu:
            if index == 0 and char in 'iu' and following in VOWELS:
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
    letters = normalise(text, profiles.for_text(text)).normalised
    onset = onset_of(letters)
    return Token(
        text=text,
        letters=letters,
        onset=onset,
        soft=onset in ('', 'h'),
        elidable=bool(letters) and _elidable_end(letters),
        est=letters in ('est', 'es'),
    )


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


class Reader:
    """Reads words into the options the line allows, caching the part that needs no context."""

    def __init__(
        self,
        profiles: OrthographyProfiles,
        rules: SyllableRules,
        position: PositionRules,
        lexicon: Lexicon,
        counts: Counts | None = None,
        clitics: tuple[enclitics.Clitic, ...] = (),
        compressions: Mapping[str, tuple[tuple[str, ...], tuple[Weight, ...]]] | None = None,
        nuclei: Nuclei | None = None,
        clusters: Clusters | None = None,
    ) -> None:
        """Store the knowledge a reading is built from.

        Args:
            profiles: The orthographies words are read in.
            rules: The syllable rules that produce the divisions.
            position: The rules that make a syllable heavy.
            lexicon: The lexicon whose readings weight a vowel.
            counts: The syllable counts the corpus uses forms with, where it says so plainly.
            clitics: The enclitics a token may be split into, which is how a compound the
                dictionaries miss reaches the form its host owns.
            compressions: The readings kept in the knowledge base for lines nothing else will scan.
            nuclei: The corpus's record of each pair of adjacent vowels, which prices a join.
            clusters: The corpus's record of each run of consonants, which prices a coda.
        """
        self.profiles = profiles
        self.rules = rules
        self.position = position
        self.lexicon = lexicon
        self.counts = counts if counts is not None else Counts.empty()
        self.clitics = clitics
        self.compressions = dict(compressions or {})
        self.nuclei = nuclei
        self.clusters = clusters
        self._index = enclitics.SetIndex(lexicon.entries)
        self._cache: dict[str, tuple[Reading, ...]] = {}

    def readings(self, text: str) -> tuple[Reading, ...]:
        """Return every division and weighting of a word, cheapest first.

        The last syllable of every reading keeps an open weight, because it is the line that
        decides it; what is settled here is the division, the vowels' lengths and every other
        syllable's weight.

        Args:
            text: The word as printed.

        Returns:
            The readings, or nothing when the word has no division at all.
        """
        known = self._cache.get(text)
        if known is not None:
            return known
        profile = self.profiles.for_text(text)
        word: NormalisedWord = normalise(text, profile)
        lattice = divisions(word, profile, self.rules, clusters=self.clusters)
        out: list[Reading] = []
        evidence = self.lexicon.readings(word.normalised)
        split = None if evidence else self._split(word)
        if split is not None:
            evidence = split.evidence
        hard: frozenset[int] = frozenset() if split is None else split.consonants
        view = _OneWord(evidence) if evidence else self.lexicon
        counted = self.counts.of(word.normalised)
        hosted = None if split is None else self.counts.of(split.host)
        recorded = None
        if counted is not None and counted.share >= 0.9:
            recorded = _recorded_cuts(counted.division, word.normalised)
        owed = _silence_owed(word, lattice, view, self.position)
        for division in lattice.divisions:
            if any(division.roles[index] != 'consonant' for index in hard):
                # The enclitic is a known string, so a division that makes a vowel of one of its
                # consonants is not a reading of this token, however cheap it would be.
                continue
            extra = self._licence(word, division, profile)
            for weighting in weightings(word, division, view, self.position, consonants=hard):
                penalty = 0
                charged: tuple[str, ...] = ()
                if counted is not None:
                    penalty = COUNT_PENALTY * abs(len(weighting.syllables) - counted.syllables)
                    if penalty:
                        # The count the corpus uses the form with is named wherever it was spent,
                        # so that a line which contradicts one says so in its record.
                        charged = (f'count:{counted.syllables}',)
                elif hosted is not None and split is not None:
                    # The host is a word in its own right, so the count the corpus uses it with is
                    # evidence about the host and not about the token the enclitic made.
                    host_syllables = len(weighting.syllables) - split.syllables
                    penalty = COUNT_PENALTY * abs(host_syllables - hosted.syllables)
                    if penalty:
                        charged = (f'count:{hosted.syllables}',)
                if recorded is not None:
                    # The division the corpus uses the form with is evidence about the boundaries,
                    # and a boundary one side draws and the other does not is what it costs.
                    penalty += DIVISION_PENALTY * len(set(division.cuts) ^ set(recorded))
                silence = _silence(weighting.syllables)
                # Every weighting of a word whose evidence is silent owes the flat charge, and has
                # its own per-syllable charges taken back, so that silence is paid once for the
                # word and cannot decide how long it is. A weighting that fell back to silence of
                # its own owes the same, since there the per-syllable charge is all there is.
                charge = SILENT_WORD_COST if silence or owed else 0
                rules = (
                    (*weighting.rules, *charged, f'clitic:{split.tag}')
                    if split
                    else (*weighting.rules, *charged)
                )
                out.append(
                    Reading(
                        syllables=weighting.syllables,
                        cost=weighting.cost
                        + division.cost
                        + extra
                        + penalty
                        - silence
                        + charge,
                        cuts=division.cuts,
                        rules=rules,
                        elidable=_elidable(weighting.syllables[-1]),
                    )
                )
        out.sort(key=lambda reading: (reading.cost, len(reading.syllables)))
        self._cache[text] = tuple(out)
        return self._cache[text]

    def _split(self, word: NormalisedWord) -> Split | None:
        """Return the readings a token's host licenses, with its enclitic's lengths appended.

        Latin writes an enclitic into the word before it, so `studiisque` is one token that no
        dictionary holds while `studiis` is one that every dictionary holds. The splitter in
        `clitics` says where the enclitic begins and what evidence supports the reading; this turns
        the best-supported split into readings of the whole token, so that the evidence reaches the
        reader instead of the token being analysed as a word nobody has ever seen.

        The enclitic is a known string, so its own spelling settles which of its letters is a
        consonant. `-ve` prints a `v` that normalisation folds to a vowel letter, and a slot counted
        for it would ask every reading of the token for a length that does not exist, which is why
        that slot is reported back rather than left to the vowel count.

        Args:
            word: The token's normalised letters.

        Returns:
            The split, with the readings of the token, the letters the enclitic makes consonantal
            and how many syllables it takes; `None` when no split is licensed.
        """
        if not self.clitics:
            return None
        slots = _vowel_slots(word.normalised)
        # The splitter works on letters, and a token arrives with whatever punctuation its line
        # carries: `tabulaeque,` is split by it at `tabulaeq` + `ue,` unless the comma goes first.
        for analysis in enclitics.split(word.normalised, self._index, self.clitics):
            if analysis.clitic is None or len(analysis.words) != 2:
                continue
            host, clitic = analysis.words
            found = self.lexicon.readings(host)
            if not found:
                continue
            tail = tuple(Length(value) for value in analysis.clitic.lengths)
            hard = frozenset(
                analysis.host_end + offset
                for offset, (normal, printed) in enumerate(
                    zip(clitic, analysis.clitic.written, strict=False)
                )
                if normal in VOWELS and printed not in VOWELS
            )
            out = []
            for reading in found:
                lengths = (*reading.lengths, *tail)
                if len(lengths) != slots - len(hard):
                    continue
                out.append(
                    Evidence(
                        lemma=reading.lemma,
                        pos=reading.pos,
                        tags=(*reading.tags, 'enclitic'),
                        lengths=lengths,
                        source=reading.source,
                        evidence=f'split:{clitic}',
                        provisional=reading.provisional,
                    )
                )
            if out:
                return Split(
                    evidence=tuple(out),
                    consonants=hard,
                    host=host,
                    clitic=clitic,
                    syllables=len(tail),
                )
        return None

    def _licence(
        self, word: NormalisedWord, division: Division, profile: OrthographyProfile
    ) -> int:
        """Return what the decoder charges for the readings a division takes.

        A vowel pair the profile calls a diphthong is not charged: the lattice already says the two
        letters stand as one nucleus, and the meter has nothing to add. A pair it does not is a
        synizesis, and that is the decoder's to price.

        Args:
            word: The normalised word the division belongs to.
            division: One of the word's divisions, with the rules that produced it.
            profile: The orthography the word is read in.

        Returns:
            The cost of the glides it resolved, the vowels it joined and the doubled ones it split.
        """
        open_roles = roles(word)
        letters = word.normalised
        glides = 0
        for index, (before, after) in enumerate(zip(open_roles, division.roles, strict=True)):
            if before == 'ambiguous' and after == 'consonant':
                following = letters[index + 1 : index + 2]
                price = None
                if self.nuclei is not None and following in VOWELS:
                    pair = letters[index : index + 2]
                    price = self.nuclei.cost(pair, letters.endswith(pair))
                if price is not None:
                    # A consonantal i or u before a vowel is the same merge a join prices, read with
                    # the consonant in the onset, so the corpus's share for the pair is the price of
                    # the merge whichever of the two readings takes it.
                    glides += price
                elif index == 0:
                    glides += GLIDE_ONSET_COST
                else:
                    glides += GLIDE_I_COST if letters[index] == 'i' else GLIDE_U_COST
        joins = 0
        for rule in division.rules:
            if not rule.startswith('join:'):
                continue
            pair = rule[5:]
            if profile.join_cost(pair) == 0:
                continue
            price = None
            if self.nuclei is not None:
                price = self.nuclei.cost(pair, word.normalised.endswith(pair))
            joins += JOIN_COST if price is None else price
        letters = word.normalised
        geminates = sum(
            GEMINATE_COST
            for rule in division.rules
            if rule.startswith('join:') and len(rule) == 7 and rule[5] == rule[6] != 'e'
        )
        splits = sum(
            EE_SPLIT_COST
            for index in range(len(letters) - 1)
            if letters[index] == 'e'
            and letters[index + 1] == 'e'
            and index + 1 in division.cuts
        )
        return glides + joins * JOIN_COST + geminates + splits


    def options(
        self,
        token: Token,
        following: str,
        next_token: Token | None,
        after_silent: bool,
        prodelided: bool = False,
        desperate: bool = False,
    ) -> tuple[Option, ...]:
        """Return every way a word may fill its place, given what follows it.

        Args:
            token: The word.
            following: The consonants that follow the word, which weight its last syllable.
            next_token: The word after it, or None at the end of the line.
            after_silent: Whether *following* assumes the next word leaves no syllable.
            prodelided: Whether the word before it may lose this word's initial vowel, which is
                the one way an ``est`` contributes no syllable of its own.
            desperate: Whether the readings kept for a line nothing else will scan are offered.

        Returns:
            The options, cheapest first.
        """
        soft = next_token is not None and next_token.soft
        tail = next_token.letters[1:] if next_token is not None and next_token.est else ''
        found: dict[tuple[tuple[Weight, ...], str], Option] = {}
        if prodelided:
            self._keep(
                found,
                Option(
                    weights=(),
                    syllables=(),
                    cost=0,
                    cuts=(),
                    rules=('prodelision',),
                    elision=Elided(
                        kind=Elision.PRODELISION,
                        onset='',
                        residual=token.letters[:1],
                        break_at=0,
                    ),
                    after_silent=after_silent,
                ),
            )
        for reading in self.readings(token.text):
            self._plain(found, reading, following, soft, after_silent, next_token is None)
            if soft and reading.elidable:
                self._elided(found, reading, following, token, after_silent)
            if tail and reading.elidable:
                self._prodelided(found, reading, tail, after_silent)
        if desperate:
            licence = self.compressions.get(token.letters)
            if licence is not None:
                syllables, weights = licence
                found[(weights, 'compression')] = Option(
                    weights=weights,
                    syllables=syllables,
                    cost=COMPRESSION_COST,
                    cuts=(),
                    rules=('compression',),
                    after_silent=after_silent,
                )
        return tuple(sorted(found.values(), key=lambda option: option.cost))

    def _keep(self, found: dict[tuple[tuple[Weight, ...], str], Option], option: Option) -> None:
        """Record an option if it is cheaper than the one already known for its shape.

        Args:
            found: The options gathered so far.
            option: The option to record.
        """
        key = (option.weights, option.elision.kind if option.elision else '')
        known = found.get(key)
        if known is None or option.cost < known.cost:
            found[key] = option

    def _plain(
        self,
        found: dict[tuple[tuple[Weight, ...], str], Option],
        reading: Reading,
        following: str,
        soft: bool,
        after_silent: bool,
        line_end: bool = False,
    ) -> None:
        """Record the readings that keep every syllable of the word.

        A word that could have elided and did not stands in hiatus, which costs more than
        eliding does.

        Args:
            found: The options gathered so far.
            reading: The reading to finish.
            following: The consonants that follow the word.
            soft: Whether the next word begins with a vowel or ``h``.
            after_silent: Whether the next word is expected to leave no syllable.
            line_end: Whether the word is the last of its line, so that nothing follows it.
        """
        last = reading.syllables[-1]
        licence = HIATUS_COST if soft and reading.elidable else 0
        if soft and last.coda.endswith('m'):
            # A final -m before a vowel cannot open the next syllable: it elides or, in hiatus, it
            # closes this one. Anything else would make `circum` light before `dea`.
            for weight, extra, tag in _final_m(last):
                self._keep(
                    found,
                    Option(
                        weights=(*_weights(reading.syllables[:-1]), weight),
                        syllables=(*_texts(reading.syllables[:-1]), _text(last, last.coda)),
                        cost=reading.cost + extra + licence,
                        cuts=reading.cuts,
                        rules=(*reading.rules, tag),
                        after_silent=after_silent,
                    ),
                )
            return
        weights = weight_options(last.nucleus, '', last.coda + following, False, self.position)
        if line_end:
            weights = _line_end(last, reading.syllables[:-1], weights, self.position)
        for weight, extra, tag in weights:
            self._keep(
                found,
                Option(
                    weights=(*_weights(reading.syllables[:-1]), weight),
                    syllables=(*_texts(reading.syllables[:-1]), _text(last, last.coda)),
                    cost=reading.cost + extra + licence,
                    cuts=reading.cuts,
                    rules=(*reading.rules, tag),
                    after_silent=after_silent,
                ),
            )

    def _elided(
        self,
        found: dict[tuple[tuple[Weight, ...], str], Option],
        reading: Reading,
        following: str,
        token: Token,
        after_silent: bool,
    ) -> None:
        """Record the readings that elide the word's last syllable.

        The letters the elided syllable began with are still pronounced, so they close the
        syllable before it: ``multum`` losing ``um`` leaves ``mult``, closed by ``lt``.

        Args:
            found: The options gathered so far.
            reading: The reading to elide.
            following: The consonants that follow the word.
            token: The word, whose spelling says whether the elision is an enclitic's.
            after_silent: Whether the next word is expected to leave no syllable.
        """
        last = reading.syllables[-1]
        kept = reading.syllables[:-1]
        kind = _kind(token)
        onset = last.onset
        residual = last.nucleus.letters + last.coda
        if not kept:
            self._keep(
                found,
                Option(
                    weights=(),
                    syllables=(),
                    cost=reading.cost + ELISION_COST,
                    cuts=(),
                    rules=(*reading.rules, 'elision'),
                    elision=Elided(kind=kind, onset=onset, residual=residual, break_at=0),
                    after_silent=after_silent,
                ),
            )
            return
        closing = kept[-1].coda + last.onset
        for weight, extra, tag in weight_options(
            kept[-1].nucleus, '', closing + following, False, self.position
        ):
            self._keep(
                found,
                Option(
                    weights=(*_weights(kept[:-1]), weight),
                    syllables=(*_texts(kept[:-1]), _text(kept[-1], kept[-1].coda)),
                    cost=reading.cost + extra + ELISION_COST,
                    cuts=reading.cuts[:-1],
                    rules=(*reading.rules, tag, 'elision'),
                    elision=Elided(kind=kind, onset=onset, residual=residual, break_at=0),
                    after_silent=after_silent,
                ),
            )

    def _prodelided(
        self,
        found: dict[tuple[tuple[Weight, ...], str], Option],
        reading: Reading,
        tail: str,
        after_silent: bool,
    ) -> None:
        """Record the readings that keep the word and absorb the next word's tail.

        Prodelision runs the other way round from an elision: the host keeps its own vowel and
        the consonants of ``est`` close it, so ``data est`` scans ``da|tast``.

        Args:
            found: The options gathered so far.
            reading: The reading whose last syllable absorbs the tail.
            tail: The letters of the following ``est`` or ``es`` after its initial vowel.
            after_silent: Always true, since the word after is the one losing a syllable.
        """
        last = reading.syllables[-1]
        closing = last.coda + tail
        for weight, extra, tag in weight_options(last.nucleus, '', closing, False, self.position):
            self._keep(
                found,
                Option(
                    weights=(*_weights(reading.syllables[:-1]), weight),
                    syllables=(*_texts(reading.syllables[:-1]), _text(last, closing)),
                    cost=reading.cost + extra + PRODELISION_COST,
                    cuts=reading.cuts,
                    rules=(*reading.rules, tag, 'prodelision'),
                    after_silent=after_silent,
                ),
            )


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


def _recorded_cuts(division: str, letters: str) -> tuple[int, ...] | None:
    """Return the syllable boundaries an artefact records, as offsets in the word's letters.

    The artefact keeps the division as the corpus printed it, so `pul|vis` folds to `pul|uis` and
    the boundary stays where it was. What is read here is where the cut falls and not how the
    letters were spelled, because the corpus writes `v` and `u` both ways and neither spelling is
    evidence about which of them is a vowel.

    Args:
        division: The division as the artefact records it, syllables joined by ``|``.
        letters: The word's normalised letters, which the division must describe.

    Returns:
        The offsets at which every syllable after the first begins, or `None` when the division
        describes a word these letters are not.
    """
    parts = []
    for part in division.split('|'):
        flat = unicodedata.normalize('NFD', part.lower())
        flat = ''.join(char for char in flat if not unicodedata.combining(char))
        clean = ''.join({'v': 'u', 'j': 'i'}.get(char, char) for char in flat if char.isalpha())
        if clean:
            parts.append(clean)
    if not parts or ''.join(parts) != letters:
        return None
    out = []
    offset = 0
    for part in parts[:-1]:
        offset += len(part)
        out.append(offset)
    return tuple(out)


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
            charge += UNKNOWN_VOWEL_COST
        if 'unknown-vowel' in syllable.rules:
            charge += UNKNOWN_VOWEL_COST
    return charge


def _silence_owed(
    word: NormalisedWord,
    lattice: WordLattice,
    view: Lexicon,
    rules: PositionRules,
) -> int:
    """Return the flat charge the word owes for a vowel its best evidence leaves unsettled.

    The charge is judged on the word's widest division, in which every vowel the word writes is a
    syllable of its own, so that no division can escape it by merging the vowel away. When even the
    cheapest weighting there is silent about a vowel, the word owes the flat charge whether or not a
    narrower division contrives to describe it, and a glide or a diphthong that swallows the vowel
    buys nothing.

    Args:
        word: The normalised word.
        lattice: The word's divisions.
        view: The evidence the word answers to.
        rules: The position rules in force.

    Returns:
        `SILENT_WORD_COST` when the word's best evidence is silent, and zero when it is not.
    """
    if not lattice.divisions:
        return 0
    widest = lattice.divisions[0]
    options = weightings(word, widest, view, rules)
    if not options:
        return 0
    return SILENT_WORD_COST if min(_silence(option.syllables) for option in options) else 0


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


def _text(syllable: Syllable, coda: str) -> str:
    """Return one syllable's letters, with its coda possibly extended by a neighbour.

    Args:
        syllable: The syllable.
        coda: The consonants closing it, which may include letters of a syllable that elided.

    Returns:
        The onset, the nucleus and the coda, as normalised letters.
    """
    return syllable.onset + syllable.nucleus.letters + coda


def _final_m(syllable: Syllable) -> tuple[tuple[Weight, int, str], ...]:
    """Return the weights a syllable closed by a word-final ``m`` may carry before a vowel.

    A final ``m`` is a consonant that closes the syllable but never opens the next one, so the
    syllable is heavy. Allen states that it makes position before a consonant and is lost before a
    vowel (p. 30); the reading that keeps it is the hiatus, and it stays heavy there.

    Args:
        syllable: The word's last syllable.

    Returns:
        The weight with its cost and a tag.
    """
    return ((Weight.LONG, 0, 'final-m'),)


def _elidable(syllable: Syllable) -> bool:
    """Return whether a word's last syllable may be elided.

    A diphthong elides as readily as a single vowel, which gold confirms: `quae` before `in` loses
    its syllable in *Aeneid* 1.109.

    Args:
        syllable: The word's last syllable.

    Returns:
        True when every letter of its nucleus is an elidable vowel and nothing but ``m`` follows.
    """
    return all(char in ELIDABLE for char in syllable.nucleus.letters) and syllable.coda in ('', 'm')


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
    if pending == NONE:
        return True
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
    if option.elision is not None and option.elision.kind is Elision.PRODELISION:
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


def _runs(tokens: Sequence[Token], index: int, silent: bool) -> list[str]:
    """Return the consonant runs that may follow a word, one per reading of what follows it.

    The consonants after a word weight its last syllable, and a word beginning with `i` or `u`
    begins with a letter the position rules count as a consonant until that word's own reading says
    otherwise. `iit` is two syllables, `i|it`, so `nōmen iit` leaves the `men` open and light; the
    run that keeps the `i` as a consonant closes it. Both are offered and the decoder chooses,
    which is what keeps the last weight of a word a question about the next word's reading rather
    than about its spelling.

    Args:
        tokens: The line's words.
        index: The word whose last syllable is being weighted.
        silent: Whether the word after it is expected to leave no syllable behind.

    Returns:
        The runs, the letter-based one first.
    """
    run = _following(tokens, index, silent)
    if run[:1] in ('i', 'u'):
        return [run, run[1:]]
    return [run]


def _option_sets(
    tokens: Sequence[Token], reader: Reader, desperate: bool = False
) -> tuple[tuple[Option, ...], ...]:
    """Return every option of every word, cheap answers first.

    A word's last syllable is weighted against what follows it, and what follows differs when the
    next word leaves no syllable behind. Both readings are generated whenever they differ, and
    each option records which one it was built from. *desperate* adds the readings the knowledge
    base keeps for a line nothing else will scan.

    Args:
        tokens: The line's words.
        reader: The reader that turns a word into readings.
        desperate: Whether the readings kept for an unscannable line are offered.

    Returns:
        One tuple of options per word.
    """
    out = []
    for index, token in enumerate(tokens):
        following = tokens[index + 1] if index + 1 < len(tokens) else None
        prodelidable = following is not None and following.est and token.elidable
        prodelided = index > 0 and token.est and tokens[index - 1].elidable
        found: dict[tuple[tuple[Weight, ...], str, bool], Option] = {}
        for after_silent in (False, True):
            for run in _runs(tokens, index, after_silent):
                if after_silent and run == _following(tokens, index, False) and not prodelidable:
                    continue
                for option in reader.options(
                    token, run, following, after_silent, prodelided, desperate
                ):
                    key = (
                        option.weights,
                        option.elision.kind if option.elision else '',
                        option.after_silent,
                    )
                    known = found.get(key)
                    if known is None or option.cost < known.cost:
                        found[key] = option
        out.append(tuple(sorted(found.values(), key=lambda option: option.cost)))
    return tuple(out)


def _solve(
    options: Sequence[Sequence[Option]],
    terminal: Callable[[State], int | None],
) -> tuple[int, tuple[Option, ...]] | None:
    """Return the cheapest way to fill the template, or None when there is none.

    The search keeps, for each word and each position of the template, only the cheapest way of
    arriving there, which is what makes the cost of a line linear in its words. What the template
    itself costs is charged once, at the end, on whichever reading of it the parse completed.

    Args:
        options: One tuple of options per word.
        terminal: What completing the template costs from a state, or None if it cannot be filled.

    Returns:
        The cost of the parse and the option chosen for each word, or None.
    """
    count = len(options)
    memo: dict[tuple[int, State, Pending], tuple[int, tuple[Option, ...]] | None] = {}

    def best(index: int, state: State, pending: Pending) -> tuple[int, tuple[Option, ...]] | None:
        if index == count:
            if pending != NONE:
                return None
            closing = terminal(state)
            return None if closing is None else (closing, ())
        key = (index, state, pending)
        if key in memo:
            return memo[key]
        found: tuple[int, tuple[Option, ...]] | None = None
        for option in options[index]:
            if not _fits(option, pending):
                continue
            following = advance(state, option.weights)
            if following is None:
                continue
            rest = best(index + 1, following, _pending_for(option))
            if rest is None:
                continue
            total = option.cost + rest[0]
            if found is None or total < found[0]:
                found = (total, (option, *rest[1]))
        memo[key] = found
        return found

    return best(0, START, NONE)



def fragment_cost(state: State, ahead: int = 0) -> int:
    """Return what a fragment pays for where it stops.

    A break one syllable into a foot falls after the arsis, which is where a caesura falls, so it is
    free; a break two syllables into a foot is rare and costs half; a break at a foot end is the
    shape gold uses least and costs the whole charge.

    Args:
        state: The positions the matcher has reached.
        ahead: How many syllables the line's last syllable is beyond the state, which a parse that
            leaves it outside the template has not counted.

    Returns:
        The charge, zero when every live variant stops after an arsis.
    """
    found = CAESURA_COST
    for variant, offset in state:
        offset += ahead
        starts = (0, *BOUNDARIES[variant])
        if offset in starts:
            continue
        before = max(start for start in starts if start < offset)
        found = min(found, 0 if offset - before == 1 else CAESURA_COST // 2)
    return found


def _fragment(options: Sequence[Sequence[Option]]) -> tuple[int, tuple[Option, ...]] | None:
    """Return the cheapest parse of a line that is a fragment, or None when none places.

    A fragment is a verse whose words stop before the template is filled, so its last syllable
    stands where the verse stops and nothing follows to settle it. The words before it are still
    held to the template, but the last syllable is left outside it rather than made to carry a
    weight the metre only wants in order to fill a foot: `audierit!` is four syllables, `Swww`, and
    a reading that made `di` and `e` long would fill two spondees, which is a worse account of the
    word than one that leaves its final syllable open. Both placements are tried and the cheaper
    kept, so a fragment the template admits more cheaply whole is scanned exactly as it was.

    Args:
        options: One tuple of options per word.

    Returns:
        The cost of the parse and the option chosen for each word, or None when no parse places.
    """
    whole = _solve(options, fragment_cost)
    head, last = options[:-1], options[-1]
    originals: list[Option] = []
    trimmed: list[Option] = []
    for option in last:
        if len(option.weights) <= 1:
            continue
        originals.append(option)
        trimmed.append(
            replace(option, weights=option.weights[:-1], syllables=option.syllables[:-1])
        )
    open_end = (
        _solve((*head, tuple(trimmed)), lambda state: fragment_cost(state, 1)) if trimmed else None
    )
    if open_end is None:
        return whole
    if whole is not None and whole[0] <= open_end[0]:
        # Placing the last syllable whole costs no more, so the fragment stands as it was.
        return whole
    cost, path = open_end
    for index, option in enumerate(trimmed):
        if option == path[-1]:
            return cost, (*path[:-1], originals[index])
    return cost, path


def _line_end(
    last: Syllable,
    before: Sequence[Syllable],
    options: tuple[tuple[Weight, int, str], ...],
    rules: PositionRules,
) -> tuple[tuple[Weight, int, str], ...]:
    """Return the weights a line's last syllable may carry.

    Nothing follows the line, so a coda consonant cannot open the next syllable: the syllable is
    closed and heavy whatever the letters after it would have done, and `rit` in `audierit!` is
    heavy although its `i` is short and every reading of the word states it short. Where the coda is
    empty the metre still decides, because three light syllables cannot stand in a row — a foot
    after a dactyl begins with an arsis — so a last syllable with two light syllables before it is
    heavy as well. Otherwise the weight is left where the reading had it, undecided, because the
    last position of a verse is an anceps and admits either.

    Args:
        last: The line's last syllable.
        before: The syllables of its word that stand before it, in order.
        options: The weights the reading offered for it.
        rules: The position rules in force.

    Returns:
        The weights it may carry, and what each costs.
    """
    if rules.closing(last.coda) >= 1:
        return ((Weight.LONG, 0, 'closed'),)
    if len(before) >= 2 and all(syllable.weight is Weight.SHORT for syllable in before[-2:]):
        return ((Weight.LONG, 0, 'three-lights'),)
    return options


def _prune(option: Option) -> Option | None:
    """Return the same option with its last syllable left outside the template.

    A line is hypermetric only when its last syllable runs into the first of the next line, which no
    syllable can do unless it ends in a vowel or in ``m``: `fātur:` cannot shed ``tur``, since ``r``
    closes it. The syllable left outside is the one that elides.

    Args:
        option: An option of the line's last word.

    Returns:
        The option with one syllable fewer, or None when it has none to give or the one it could
        give could not elide.
    """
    if len(option.weights) < 2 or not _elidable_end(option.syllables[-1]):
        return None
    return replace(
        option,
        weights=option.weights[:-1],
        syllables=option.syllables[:-1],
        extra=option.syllables[-1],
    )


def _state_of(path: Sequence[Option]) -> State | None:
    """Return the template position a parse leaves the matcher in.

    Args:
        path: The option chosen for each word.

    Returns:
        The state, or None if the parse does not fit the template at all.
    """
    state: State | None = START
    for option in path:
        if state is None:
            return None
        state = advance(state, option.weights)
    return state


def _feet(state: State, count: int) -> tuple[int, ...]:
    """Return the foot each syllable of a filled template falls in.

    Args:
        state: The state left after the last word.
        count: How many syllables the parse used.

    Returns:
        One foot number per syllable, counting from one; empty when no template is filled.
    """
    for variant, offset in state:
        if offset == len(VARIANTS[variant]):
            boundaries = BOUNDARIES[variant]
            return tuple(
                1 + sum(1 for boundary in boundaries if boundary <= place) for place in range(count)
            )
    return ()


def _spondaic(state: State) -> bool:
    """Return whether a filled template ends in a spondaic fifth foot.

    Args:
        state: The state left after the last word.

    Returns:
        True when the template the parse completed has two syllables in its fifth foot.
    """
    for variant, offset in state:
        if offset == len(VARIANTS[variant]):
            boundaries = BOUNDARIES[variant]
            return boundaries[4] - boundaries[3] == 2
    return False


def _survives(options: tuple[Option, ...], index: int) -> bool:
    """Return whether the word break after a word is still a break.

    A standard elision destroys the break it stood at, and so does a prodelision, because in both
    the two words are one stretch of sound. An enclitic elision does not, which is the claim this
    project wants to test rather than assume, so it is recorded as surviving.

    Args:
        options: The option chosen for each word.
        index: Which word the break follows.

    Returns:
        True when the boundary is still a word break.
    """
    if index + 1 >= len(options):
        return True
    mine = options[index].elision
    if mine is not None and mine.kind is Elision.STANDARD:
        return False
    following = options[index + 1].elision
    return not (following is not None and following.kind is Elision.PRODELISION)


def _result(found: tuple[int, tuple[Option, ...]], status: str) -> Scan:
    """Assemble the record of one scanned line.

    Args:
        found: The cost of the parse and the option chosen for each word.
        status: What the line turned out to be.

    Returns:
        The scan.
    """
    cost, path = found
    options = tuple(
        replace(option, elision=replace(option.elision, break_at=index + 1))
        if option.elision is not None
        else option
        for index, option in enumerate(path)
    )
    marks = ''.join(
        ''.join('S' if weight is Weight.LONG else 'w' for weight in option.weights)
        + ('.' if _survives(options, index) else '')
        for index, option in enumerate(options)
    )
    state = _state_of(options)
    count = sum(len(option.weights) for option in options)
    filled = status in (OK, HYPERMETRIC) and state is not None
    return Scan(
        status=status,
        cost=cost,
        options=options,
        marks=marks + '|',
        feet=_feet(state, count) if filled and state is not None else (),
        spondaic=_spondaic(state) if filled and state is not None else False,
        extra=''.join(option.extra for option in options),
        reached=feet_filled(state) if state is not None else 0,
    )


def _licences(tokens: Sequence[Token], path: Sequence[Option]) -> tuple[str, ...]:
    """Return the licences a parse needed, naming the word and the reading that rescued it.

    Args:
        tokens: The line's words.
        path: The option chosen for each word.

    Returns:
        One ``word:licence`` entry per licensed reading, empty when the parse needed none.
    """
    return tuple(
        f'{token.text}:{name}'
        for token, option in zip(tokens, path, strict=False)
        for name in option.rules
        if name == 'compression'
    )


def _stretched(path: Sequence[Option]) -> bool:
    """Return whether a whole-verse parse bought its shape rather than found it.

    Two things can be paid for that a hexameter would rather not do: a spondaic fifth foot, and a
    syllable count the corpus contradicts. Either alone is a price the meter may pay, but a verse
    that pays both has spent its evidence to fill the template, and a fragment that stops short —
    leaving its last syllable outside the template, where nothing follows to settle it — is the
    better account of what the words are: `Dardanis et dīvae Veneris nurus` is a hemistich, and
    reading it as twelve syllables needs a spondaic fifth foot and four syllables in `Veneris`
    against the three the corpus uses it with.

    Args:
        path: The option chosen for each word.

    Returns:
        True when the parse is spondaic and contradicts a count.
    """
    state = _state_of(path)
    return (
        state is not None
        and _spondaic(state)
        and any(rule.startswith('count:') for option in path for rule in option.rules)
    )


def scan_line(tokens: Sequence[Token], reader: Reader) -> Scan:
    """Scan one line, assuming it is a hexameter.

    The line is tried as a whole verse first, then as one syllable more than a verse, then with the
    readings the knowledge base keeps for a line nothing else will scan, then as a fragment of one.
    A line that is none of those is reported as unscannable rather than forced into the nearest
    shape. A line rescued by a kept reading records which word needed it, so that the tricks stay
    countable.

    Args:
        tokens: The line's words, in order.
        reader: The reader that turns a word into readings.

    Returns:
        The scan, whose status is ``ok``, ``hypermetric``, ``partial`` or ``unscannable``.
    """
    if not tokens:
        return Scan(status=UNSCANNABLE, cost=0, options=(), note='no words')
    options = _option_sets(tokens, reader)
    if any(not word for word in options):
        return Scan(status=UNSCANNABLE, cost=0, options=(), note='a word with no reading')
    found = _solve(options, completion_cost)
    if found is not None:
        if _stretched(found[1]):
            # A verse that needed both licences is compared with the fragment it might be: the
            # fragment is a narrower claim about the words, so it is taken only when it is cheaper.
            fragment = _fragment(options)
            if fragment is not None and fragment[0] < found[0]:
                return replace(
                    _result(fragment, PARTIAL),
                    note='a fragment cheaper than a verse that needs a licence',
                )
        return _result(found, OK)
    pruned = (*options[:-1], tuple(item for item in map(_prune, options[-1]) if item is not None))
    if pruned[-1]:
        found = _solve(pruned, completion_cost)
        if found is not None:
            return _result(found, HYPERMETRIC)
    desperate = _solve(_option_sets(tokens, reader, desperate=True), completion_cost)
    if desperate is not None:
        return replace(_result(desperate, OK), licences=_licences(tokens, desperate[1]))
    found = _fragment(options)
    if found is None or sum(len(option.weights) for option in found[1]) < 2:
        return Scan(
            status=UNSCANNABLE,
            cost=0,
            options=tuple(word[0] for word in options),
            note='no prefix of the template',
            path=False,
        )
    return _result(found, PARTIAL)







