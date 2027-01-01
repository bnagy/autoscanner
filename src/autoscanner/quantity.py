"""Vowel length, and the syllable weight that follows from it.

A vowel is long or short; a syllable is heavy or light (ADR 0003). This module turns the first into
the second: it takes a word, one of its divisions and the evidence the lexicon holds, and returns
the weightings that division can carry, each with its cost and the rules that justify it.

Two rules govern everything here. A vowel's length comes from evidence — a lexicon reading, one of
Allen's lengthening classes, the script for Greek, or a printed macron as the weakest source — and
never from the weight of the syllable it sits in. And no weight is stated without the division that
induces it, because the division decides which consonants close the syllable: `pat|ris` is heavy and
`pa|tris` is light, on the same short vowel.

The last syllable of a word is left unweighted, because the onset of the word that follows is not
known here: a consonant there can make the syllable heavy, and where position does not apply the
vowel's length decides. The lattice and `phonology` settle it at M3.
"""

from __future__ import annotations

import json
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from itertools import pairwise, product
from pathlib import Path

from autoscanner import prices
from autoscanner.model import Weight
from autoscanner.orthography import NormalisedWord
from autoscanner.syllabify import Division
from autoscanner.text import VOWELS, decompose, is_greek_letter

#: The letters that count as consonants when a syllable is closed or a class is tested.
CONSONANTS = frozenset('bcdfghjklmnpqrstvwxz')

#: The consonants that are continuants, whose position a strict pentameter may read through.
CONTINUANTS = frozenset('fslrvj')

#: The stops, with the liquids below, whose group Allen leaves open (p. 64 n. 1).
STOPS = frozenset('bcdfgpt')
LIQUIDS = frozenset('lr')

#: What each source of evidence costs. Cost ranks evidence and never removes a reading. The
#: bundled sources rank Wiktionary first and Lewis & Short second (ADR 0005); the live Collatinus
#: source joins them at 3 (ADR 0015).
WIKTIONARY_RANK = 0
LEWIS_SHORT_RANK = 1
COLLATINUS_RANK = 3
MORPHOLOGY_COST = 2
RULE_COST = 2
TEXT_COST = 3
GOLD_COST = 3
UNKNOWN_COST = 4

#: A mined name scansion ranks below every lexicon reading: the corpus's own scansion of a name is
#: the standard, and a dictionary's reading of it is the fallback.
SCANSION_COST = -1

#: The largest set of weightings any division may produce, as M1 bounds its own lattice.
MAX_WEIGHTINGS = 64

#: Greek letters whose length the script states outright. Alpha, iota and upsilon are dichronous.
GREEK_LONG = frozenset('ηωΗΩ')
GREEK_SHORT = frozenset('εοΕΟ')


class QuantityError(Exception):
    """A rules file omits something the loader refuses to guess."""


class Length(StrEnum):
    """The length of a vowel, which belongs to the word rather than to the meter."""

    LONG = 'long'
    SHORT = 'short'
    UNKNOWN = 'unk'


@dataclass(frozen=True, slots=True)
class Lengthening:
    """A class of vowels that Allen states are long, whatever the word."""

    before: str
    length: Length
    evidence: str
    then_consonant: bool = False
    word_final: bool = False

    def applies(self, letters: str, index: int) -> bool:
        """Return whether the vowel at *index* falls in this class.

        Args:
            letters: The word's normalised letters.
            index: The position of the vowel being decided.

        Returns:
            True if the letters that follow the vowel match the class.
        """
        following = letters[index + 1 :]
        if not following.startswith(self.before):
            return False
        rest = following[len(self.before) :]
        if self.word_final:
            return rest == ''
        if self.then_consonant:
            return bool(rest) and rest[0] in CONSONANTS
        return True


@dataclass(frozen=True, slots=True)
class PositionRules:
    """What makes a syllable heavy, and which vowels are long by class."""

    h_makes_position: bool
    doubles: Mapping[str, int]
    single_sounds: Mapping[str, int]
    stop_plus_liquid: str
    stop_plus_liquid_except: frozenset[str]
    stop_plus_nasal: frozenset[str]
    lengthenings: tuple[Lengthening, ...]
    evidence: Mapping[str, str]

    def class_length(self, letters: str, index: int) -> tuple[Length, str] | None:
        """Return the length one of Allen's classes gives the vowel at *index*.

        Args:
            letters: The word's normalised letters.
            index: The position of the vowel being decided.

        Returns:
            The length and a tag naming the class, or None when no class applies.
        """
        for lengthening in self.lengthenings:
            if lengthening.applies(letters, index):
                return lengthening.length, f'before:{lengthening.before}'
        return None

    def closing(self, run: str) -> int:
        """Return how many consonants *run* contributes to closing a syllable.

        A letter that stands for two consonants counts twice, a digraph that stands for one sound
        counts once, and `h` counts not at all. The written `i` of the intervocalic double counts
        twice, as `x` and medial `z` do (Allen, Vox Latina, 2nd edn, 2004, pp. 38-39 and pp. 45-46).

        Args:
            run: A run of letters, either a coda or the head of the next syllable.

        Returns:
            The number of consonants the run contributes.
        """
        total = 0
        index = 0
        while index < len(run):
            pair = run[index : index + 2]
            if len(pair) == 2 and pair in self.single_sounds:
                total += self.single_sounds[pair]
                index += 2
                continue
            char = run[index]
            if char == 'h' and not self.h_makes_position:
                index += 1
                continue
            total += self.doubles.get(char, 1)
            index += 1
        return total

    def opening(self, run: str) -> int:
        """Return how many consonants *run* contributes when it opens a syllable.

        A doubled letter closes the syllable it sits in and heads the next one, and `x` is never an
        onset in the orthography, so the syllable it closes is heavy (`ax|is`). Medial `z` is never
        an onset either: the syllable it closes is heavy, and a word-initial `z` leaves the syllable
        before it light (`nemorōsa Zacynthos` is light on `sa`, 0 tokens of 12 weighing it heavy
        before a word-initial `z`). If a run begins with `x`, its `k` is still in the coda and its
        `s` opens the next, so the run counts two and that syllable is heavy; a word-initial `z`
        counts one. A digraph counts once, since it is one sound written twice, and `h` counts not
        at all.

        Args:
            run: The consonants that open a syllable, in this word or the next.

        Returns:
            The number of consonants the run contributes.
        """
        total = 0
        index = 0
        while index < len(run):
            pair = run[index : index + 2]
            if len(pair) == 2 and pair in self.single_sounds:
                total += 1
                index += 2
                continue
            char = run[index]
            if char == 'h' and not self.h_makes_position:
                index += 1
                continue
            if char == 'x':
                total += self.doubles.get(char, 2)
            else:
                total += 1
            index += 1
        return total


@dataclass(frozen=True, slots=True)
class Morphology:
    """Readings for regular forms the lexicon does not hold.

    The paradigm data arrives with the lexicon artefact. Until it does, this holds nothing, and a
    form it cannot derive falls through to Allen's classes and then to unknown.
    """

    entries: Mapping[str, tuple[Reading, ...]]

    def readings(self, key: str) -> tuple[Reading, ...]:
        """Return the readings a paradigm licenses for *key*.

        Args:
            key: The canonical key of a word.

        Returns:
            The readings; empty when the morphology knows nothing about the key.
        """
        return self.entries.get(key, ())

    @classmethod
    def empty(cls) -> Morphology:
        """Return a morphology that derives nothing yet.

        Returns:
            A morphology with no entries.
        """
        return cls(entries={})

    @classmethod
    def load(cls, path: Path) -> Morphology:
        """Read a morphology artefact.

        Args:
            path: The JSONL file to read.

        Returns:
            The morphology it describes.

        Raises:
            QuantityError: If a record has no key or holds no readings.
        """
        entries: dict[str, tuple[Reading, ...]] = {}
        with path.open(encoding='utf-8') as handle:
            for number, raw in enumerate(handle, start=1):
                record = json.loads(raw)
                key = str(record.get('key', ''))
                if not key:
                    raise QuantityError(f'{path}:{number} has no key')
                readings = tuple(
                    Reading(
                        lemma=str(reading['lemma']),
                        pos=str(reading['pos']),
                        tags=tuple(str(tag) for tag in reading.get('tags', ())),
                        lengths=tuple(Length(value) for value in reading['lengths']),
                        source=str(reading.get('source', '')),
                        evidence=str(reading.get('evidence', '')),
                        provisional=bool(reading.get('provisional', False)),
                    )
                    for reading in record['readings']
                )
                if not readings:
                    raise QuantityError(f'{path}:{number} holds no readings')
                entries[key] = readings
        return cls(entries=entries)


@dataclass(frozen=True, slots=True)
class Reading:
    """One licensed set of vowel lengths, with the reading that licenses it."""

    lemma: str
    pos: str
    tags: tuple[str, ...]
    lengths: tuple[Length, ...]
    source: str = ''
    evidence: str = ''
    provisional: bool = False
    #: What this reading pays beyond its source's rank, for a caller that has a reason.
    cost: float = 0


@dataclass(frozen=True, slots=True)
class WeightReading:
    """One source's stated syllable weights for a form, after its own prosodic rules."""

    lemma: str
    pos: str
    tags: tuple[str, ...]
    weights: tuple[Weight, ...]
    source: str = ''
    evidence: str = ''
    provisional: bool = False
    #: What this reading pays beyond its source's rank, for a caller that has a reason.
    cost: float = 0
    #: The syllable boundaries the source states, or None when it states no division.
    cuts: tuple[int, ...] | None = None


class NucleusKind(StrEnum):
    """What kind of nucleus a syllable has."""

    VOWEL = 'vowel'          # one vowel letter
    DIPHTHONG = 'diphthong'  # two letters that are long as a unit


@dataclass(frozen=True, slots=True)
class Nucleus:
    """The nucleus of one syllable, with the quantity that belongs to it."""

    letters: str                 # normalised, e.g. 'a' or 'ae'
    places: tuple[int, ...]      # letter indices in the word
    ordinals: tuple[int, ...]    # each letter's place among the word's vowels
    kind: NucleusKind
    length: Length
    evidence: str


@dataclass(frozen=True, slots=True)
class Syllable:
    """One syllable of a division, with its parts and its weight."""

    onset: str                   # may be empty
    nucleus: Nucleus
    coda: str                    # may be empty
    weight: Weight
    cost: float
    rules: tuple[str, ...]       # what the nucleus's length and the weight rest on


@dataclass(frozen=True, slots=True)
class Weighting:
    """One way of weighting a division, with what it cost and what justified it."""

    syllables: tuple[Syllable, ...]
    cost: float
    rules: tuple[str, ...]

    @property
    def lengths(self) -> tuple[Length, ...]:
        """Return the length of each syllable's nucleus.

        Returns:
            One length per syllable, in order.
        """
        return tuple(syllable.nucleus.length for syllable in self.syllables)

    @property
    def weights(self) -> tuple[Weight, ...]:
        """Return the weight of each syllable.

        Returns:
            One weight per syllable, in order.
        """
        return tuple(syllable.weight for syllable in self.syllables)


@dataclass(frozen=True, slots=True)
class Lexicon:
    """A form key mapped to the readings that license a length for each of its vowels."""

    entries: Mapping[str, tuple[Reading, ...]]

    def readings(self, key: str) -> tuple[Reading, ...]:
        """Return every reading the lexicon holds for *key*.

        Args:
            key: The canonical key of a word.

        Returns:
            The readings, in the order the artefact holds them; empty when the key is absent.
        """
        return self.entries.get(key, ())

    @classmethod
    def empty(cls) -> Lexicon:
        """Return a lexicon that knows nothing.

        Returns:
            A lexicon with no entries, which leaves every vowel to the rules.
        """
        return cls(entries={})

    @classmethod
    def load(cls, path: Path) -> Lexicon:
        """Read a lexicon artefact.

        The artefact is JSONL, one record per key, since it is generated rather than authored and
        may hold a hundred thousand entries. It is never committed; its manifest is.

        Args:
            path: The JSONL file to read.

        Returns:
            The lexicon it describes.

        Raises:
            QuantityError: If a record has no key or holds no readings.
        """
        entries: dict[str, tuple[Reading, ...]] = {}
        with path.open(encoding='utf-8') as handle:
            for number, raw in enumerate(handle, start=1):
                record = json.loads(raw)
                key = str(record.get('key', ''))
                if not key:
                    raise QuantityError(f'{path}:{number} has no key')
                readings = tuple(
                    Reading(
                        lemma=str(reading['lemma']),
                        pos=str(reading['pos']),
                        tags=tuple(str(tag) for tag in reading.get('tags', ())),
                        lengths=tuple(Length(value) for value in reading['lengths']),
                        source=str(reading.get('source', '')),
                        evidence=str(reading.get('evidence', '')),
                        provisional=bool(reading.get('provisional', False)),
                    )
                    for reading in record['readings']
                )
                if not readings:
                    raise QuantityError(f'{path}:{number} holds no readings')
                entries[key] = readings
        return cls(entries=entries)


def _text(entry: Mapping[str, object], key: str, where: str) -> str:
    """Return *entry[key]* as text, or raise.

    Args:
        entry: One table from the rules file.
        key: The field that must be present.
        where: A description of the table, for the error message.

    Returns:
        The value of the field.

    Raises:
        QuantityError: If the field is missing.
    """
    if key not in entry:
        raise QuantityError(f'{where} has no {key!r}')
    return str(entry[key])


def _texts(entry: Mapping[str, object], key: str, where: str) -> frozenset[str]:
    """Return *entry[key]* as a set of strings, or raise.

    Args:
        entry: One table from the rules file.
        key: The field that must be present.
        where: A description of the table, for the error message.

    Returns:
        The strings of the field.

    Raises:
        QuantityError: If the field is missing or is not a list of strings.
    """
    if key not in entry:
        raise QuantityError(f'{where} has no {key!r}')
    value = entry[key]
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise QuantityError(f'{where} has a non-text list {key!r}: {value!r}')
    return frozenset(str(item) for item in value)


def _integer(entry: Mapping[str, object], key: str, where: str) -> int:
    """Return *entry[key]* as an integer, or raise.

    Args:
        entry: One table from the rules file.
        key: The field that must be present and integral.
        where: A description of the table, for the error message.

    Returns:
        The value of the field.

    Raises:
        QuantityError: If the field is missing or is not an integer.
    """
    if key not in entry:
        raise QuantityError(f'{where} has no {key!r}')
    value = entry[key]
    if not isinstance(value, int) or isinstance(value, bool):
        raise QuantityError(f'{where} has a non-integer {key!r}: {value!r}')
    return value


def _flag(entry: Mapping[str, object], key: str) -> bool:
    """Return *entry[key]* as a flag, false when absent.

    Args:
        entry: One table from the rules file.
        key: The field to read.

    Returns:
        The flag, defaulting to False.
    """
    return bool(entry.get(key, False))


def load_position_rules(path: Path) -> PositionRules:
    """Read the rules that make a syllable heavy and the classes that make a vowel long.

    Every entry carries the page it comes from, because these are statements about the language and
    not counts over a corpus.

    Args:
        path: The TOML file to read.

    Returns:
        The rules it describes.

    Raises:
        QuantityError: If a table is missing a required field.
    """
    data = tomllib.loads(path.read_text(encoding='utf-8'))
    head: Mapping[str, object] = data.get('position', {})
    if not head:
        raise QuantityError(f'{path} has no [position] table')
    lengthenings = tuple(
        Lengthening(
            before=_text(entry, 'before', 'a lengthening'),
            length=Length(_text(entry, 'length', 'a lengthening')),
            evidence=_text(entry, 'source', 'a lengthening'),
            then_consonant=_flag(entry, 'then_consonant'),
            word_final=_flag(entry, 'word_final'),
        )
        for entry in data.get('lengthening', [])
    )
    return PositionRules(
        h_makes_position=_flag(head, 'h_makes_position'),
        doubles={
            'x': _integer(head, 'x_counts_as', 'the position table'),
            'z': _integer(head, 'z_counts_as', 'the position table'),
            'i': _integer(head, 'i_counts_as', 'the position table'),
        },
        single_sounds={
            'qu': _integer(head, 'qu_counts_as', 'the position table'),
            'gu': _integer(head, 'gu_counts_as', 'the position table'),
        },
        stop_plus_liquid=_text(head, 'stop_plus_liquid', 'the position table'),
        stop_plus_liquid_except=_texts(head, 'stop_plus_liquid_except', 'the position table'),
        stop_plus_nasal=(
            _texts(head, 'stop_plus_nasal', 'the position table')
            if 'stop_plus_nasal' in head
            else frozenset()
        ),
        lengthenings=lengthenings,
        evidence={'position': _text(head, 'source', 'the position table')},
    )



def _slices(division: Division, total: int) -> tuple[tuple[int, int], ...]:
    """Return the letter span of each syllable of *division*.

    Args:
        division: The division whose cuts to use.
        total: The number of letters in the word.

    Returns:
        One ``(start, end)`` pair per syllable.
    """
    return tuple(pairwise((0, *division.cuts, total)))


def _vowel_letters(letters: str, consonants: frozenset[int] = frozenset()) -> tuple[int, ...]:
    """Return the positions of the letters that can be nuclei, the `u` of `qu` excluded.

    A letter that was printed as a consonant still occupies a slot here, because a reading
    states one length per normalised vowel letter and the division decides which of them are
    nuclei. *consonants* names the positions where something outside the spelling has settled
    that question already: an enclitic split knows that the `u` of `-ve` is a consonant, and a
    slot counted for it would ask every reading of the word for a length that does not exist.

    Args:
        letters: The word's normalised letters.
        consonants: Positions known to be consonants whatever the letter is.

    Returns:
        The vowel letters' positions, ascending.
    """
    return tuple(
        index
        for index, char in enumerate(letters)
        if char in VOWELS
        and not (char == 'u' and index and letters[index - 1] == 'q')
        and index not in consonants
    )


def _fitting_lengths(
    reading: Reading, letters: str, consonants: frozenset[int]
) -> tuple[Length, ...] | None:
    """Return a reading's lengths with *consonants* slots removed, or None if it cannot fit.

    A lexicon reading states one slot per written vowel letter, including a letter that a caller
    has settled as a consonant. Those slots are removed so the remaining lengths line up with the
    nuclei; a reading that already omits the consonantal slots is accepted as it stands.

    Args:
        reading: The reading whose lengths are aligned.
        letters: The word's normalised letters.
        consonants: Positions known to be consonants whatever the letter is.

    Returns:
        The aligned lengths, or None when the slot count fits neither convention.
    """
    all_slots = _vowel_letters(letters)
    kept = _vowel_letters(letters, consonants)
    lengths = reading.lengths
    if len(lengths) == len(all_slots):
        kept_positions = set(kept)
        return tuple(
            length
            for index, length in zip(all_slots, lengths, strict=True)
            if index in kept_positions
        )
    if len(lengths) == len(kept):
        return lengths
    return None


def parts_of(text: str) -> tuple[str, str, str] | None:
    """Return a syllable's normalised letters split into onset, nucleus and coda.

    The `u` of `qu` belongs to the onset, and a nucleus is one vowel letter or two that stand
    together. A span with no vowel has no nucleus, and one whose vowels are separated by a
    consonant, or which holds more than two, is not a syllable at all.

    Args:
        text: One syllable, as normalised letters.

    Returns:
        The onset, the nucleus and the coda, or None when the text is not a syllable.
    """
    places = [
        index
        for index, char in enumerate(text)
        if char in VOWELS and not (char == 'u' and index and text[index - 1] == 'q')
    ]
    if not places:
        return None
    first, last = places[0], places[-1]
    nucleus = text[first : last + 1]
    if len(places) > 2 or any(char not in VOWELS for char in nucleus):
        return None
    return text[:first], nucleus, text[last + 1 :]


def kind_of(nucleus: str) -> NucleusKind:
    """Return the kind a nucleus written with *nucleus* letters has.

    Args:
        nucleus: The nucleus's letters, one or two.

    Returns:
        A diphthong when there are two letters, a vowel when there is one.
    """
    return NucleusKind.DIPHTHONG if len(nucleus) == 2 else NucleusKind.VOWEL


def structure(
    word: NormalisedWord,
    division: Division,
    lengths: Sequence[tuple[Length, str, float]],
    rules: PositionRules,
    consonants: frozenset[int] = frozenset(),
    soft_position: int = 0,
) -> tuple[tuple[Syllable, ...], ...]:
    """Return every way of building *division* into syllables under one assignment of lengths.

    Each syllable's nucleus is what the division put between its consonants. A nucleus of two
    adjacent vowel letters is one heavy syllable: a diphthong, or a true synizesis, is never made
    light. A consonantal `i` or `u` is part of the onset and leaves a one-vowel nucleus, so a glide
    syllable remains free to be light. A single vowel takes the length the assignment states for
    it. A syllable whose weight is open offers more than one reading, so the result is one syllable
    sequence per combination.

    Args:
        word: The normalised word.
        division: One of the word's divisions.
        lengths: One ``(length, evidence, cost)`` triple per vowel letter of the word.
        rules: The position rules in force.
        consonants: Positions known to be consonants whatever the letter is, which are not slots
            a length is stated for.
        soft_position: What a strict shape pays to read through a position one of whose consonants
            is a continuant, or 0 to forbid the reading.

    Returns:
        The syllable sequences, in the order the weight options were tried; empty when the
        division does not describe syllables.
    """
    letters = word.normalised
    roles = division.roles
    spans = _slices(division, len(word.letters))
    if len(roles) != len(letters):
        return ()
    vowels = _vowel_letters(letters, consonants)
    if not vowels:
        return ()
    ordinals = {index: ordinal for ordinal, index in enumerate(vowels)}
    built: list[list[tuple[str, Nucleus, str, float, str]]] = []
    for start, end in spans:
        inside = [
            index
            for index in vowels
            if start <= index < end and roles[index] in ('vowel', 'vocalic')
        ]
        if not inside:
            return ()
        places = tuple(inside)
        text = ''.join(letters[index] for index in places)
        licensed = f'licence:{text}' in division.rules
        if not licensed and (len(inside) > 2 or inside[-1] - inside[0] != len(inside) - 1):
            return ()
        onset_text = letters[start : places[0]]
        coda_text = letters[places[-1] + 1 : end]
        variants: list[tuple[str, Nucleus, str, float, str]] = []
        if len(inside) > 2:
            # A licensed run the ordinary rules cannot reach: a preverb's vowel and the vowel that
            # begins the stem are one heavy syllable, and the licence that admitted the run is what
            # sets the weight.
            nucleus = Nucleus(
                letters=text,
                places=places,
                ordinals=tuple(ordinals[index] for index in places),
                kind=NucleusKind.VOWEL,
                length=Length.LONG,
                evidence='licence',
            )
            variants.append((onset_text, nucleus, coda_text, 0, 'licence'))
        elif kind_of(text) is NucleusKind.DIPHTHONG:
            heavy = Nucleus(
                letters=text,
                places=places,
                ordinals=tuple(ordinals[index] for index in places),
                kind=NucleusKind.DIPHTHONG,
                length=Length.LONG,
                evidence='diphthong',
            )
            variants.append((onset_text, heavy, coda_text, 0, 'diphthong'))
        else:
            # A joined pair takes the strongest length any of its vowels states: a long vowel
            # anywhere in the syllable makes it heavy, and a synizesis may not turn `ce|ās` into
            # a light `ceas`. Any two-vowel nucleus is heavy; the glides are consonant roles with
            # one-vowel nuclei, not joined pairs.
            if len(places) > 1:
                length, evidence, cost = max(
                    (lengths[ordinals[place]] for place in places),
                    key=lambda item: (
                        item[0] is Length.LONG,
                        item[0] is Length.UNKNOWN,
                    ),
                )
            else:
                length, evidence, cost = lengths[ordinals[places[0]]]
            nucleus = Nucleus(
                letters=text,
                places=places,
                ordinals=tuple(ordinals[index] for index in places),
                kind=NucleusKind.VOWEL,
                length=length,
                evidence=evidence,
            )
            variants.append((onset_text, nucleus, coda_text, cost, evidence))
        built.append(variants)
    boundary_tags = [
        tag
        for tag in division.rules
        if tag.startswith(('closed:', 'onset:', 'split:', 'coda:', 'coda_first:'))
    ]
    if len(boundary_tags) != len(spans) - 1:
        boundary_tags = []
    choices: list[
        list[tuple[tuple[str, Nucleus, str, float, str], tuple[Weight, int, str]]]
    ] = []
    for place, variants in enumerate(built):
        following = built[place + 1][0][0] if place + 1 < len(built) else ''
        final = place == len(built) - 1
        closed = place < len(boundary_tags) and boundary_tags[place].startswith('closed:')
        choices.append(
            [
                (variant, option)
                for variant in variants
                for option in weight_options(
                    variant[1],
                    variant[2] + ('j' if variant[2] else 'jj') if closed else variant[2],
                    following,
                    final,
                    rules,
                    soft_position=soft_position,
                )
            ]
        )
    out: list[tuple[Syllable, ...]] = []
    for choice in product(*choices):
        syllables = []
        for variant, (weight, extra, weight_tag) in choice:
            onset, nucleus, coda, cost, evidence = variant
            syllables.append(
                Syllable(
                    onset=onset,
                    nucleus=nucleus,
                    coda=coda,
                    weight=weight,
                    cost=cost + extra,
                    rules=tuple(tag for tag in (evidence, weight_tag) if tag),
                )
            )
        out.append(tuple(syllables))
    return tuple(out)



def _onset_consonants(onset: str) -> list[str]:
    """Return the consonants of an onset, with `h` left out of the count."""
    return [char for char in onset if char != 'h']


def _stop_plus_liquid(onset: str, excepted: frozenset[str] = frozenset()) -> bool:
    """Return whether *onset* is a plosive followed by a liquid, the group Allen leaves open.

    `h` is not a consonant for position, so it is skipped when the liquid is looked for: `thr`,
    `phr` and `chr` are a plosive and a liquid, `th` and `ph` and `ch` being single sounds, and a
    reading that made `ra` in `barathrī` heavy before `thr` would break a line gold scans. The
    position table names the groups it excepts from the choice, such as `gl`, whose preceding
    syllable the corpus weighs heavy without a light alternative.

    Args:
        onset: The consonants that open a syllable.
        excepted: Groups the position table does not treat as a stop plus liquid.

    Returns:
        True if the first two consonants are a plosive and a liquid not in *excepted*.
    """
    consonants = _onset_consonants(onset)
    if len(consonants) < 2 or consonants[0] not in STOPS or consonants[1] not in LIQUIDS:
        return False
    return f'{consonants[0]}{consonants[1]}' not in excepted


def _stop_plus_nasal(onset: str, licensed: frozenset[str]) -> bool:
    """Return whether *onset* begins with a licensed stop-plus-nasal group.

    Args:
        onset: The consonants that open a syllable.
        licensed: The stop-plus-nasal groups the position table permits in the onset.

    Returns:
        True if the first two consonants after any `h` form a licensed group.
    """
    consonants = _onset_consonants(onset)
    if len(consonants) < 2:
        return False
    return f'{consonants[0]}{consonants[1]}' in licensed


def rank_of(reading: Reading | WeightReading) -> int:
    """Return the rank of the source that licenses *reading*.

    A lower number outranks a higher one, and the rank is also what the reading costs, so that a
    better source is always the cheaper candidate. Wiktionary outranks Lewis & Short because it
    indexes inflected forms, and the dictionary is a gap-filler: its headwords are lemmas, and it is
    silent on the forms Wiktionary knows (ADR 0005). Live Collatinus weight readings rank behind
    both at 3, because they supplement the bundled sources without displacing them (ADR 0015).

    Args:
        reading: The length or weight reading in question.

    Returns:
        The rank: Wiktionary 0, Lewis & Short 1, Collatinus 3, and 0 for other evidence.
    """
    if reading.source == 'lewis-short':
        return LEWIS_SHORT_RANK
    if reading.source == 'collatinus':
        return COLLATINUS_RANK
    return WIKTIONARY_RANK


def _reading_lengths(
    reading: Reading, vowels: int, cost: float
) -> tuple[tuple[tuple[Length, str, float], ...], tuple[str, ...]] | None:
    """Return a reading's lengths per vowel letter, or None when it does not fit the word.

    Args:
        reading: The reading to convert.
        vowels: How many vowel letters the word has.
        cost: What the source of the reading costs.

    Returns:
        The lengths per vowel letter, and a tag naming the reading.
    """
    if len(reading.lengths) != vowels:
        return None
    lengths = tuple(
        (length, '', cost if index == 0 else 0) for index, length in enumerate(reading.lengths)
    )
    tags = [f'{reading.lemma}:{reading.pos}']
    if any(
        'nominative' in tag.split('+') and 'singular' in tag.split('+') for tag in reading.tags
    ):
        tags.append('form:nominative-singular')
    return lengths, tuple(tags)


def _stem_fallback(
    word: NormalisedWord,
    vowels: tuple[int, ...],
    reading: Reading,
    aligned: tuple[Length, ...],
    stems: Mapping[str, str],
    rules: PositionRules,
) -> tuple[tuple[Length, str, float], ...] | None:
    """Return a fallback assignment that keeps a known stem's vowel lengths.

    The stem comes from the lemma's inflection table, and only its stated vowel lengths are kept;
    the ending keeps the rule lengths, so a short ending can still take the weight the line
    requires. A reading whose stem has no known length is not returned.

    Args:
        word: The normalised word being weighted.
        vowels: The word's vowel letter positions.
        reading: The lexicon reading whose stem is being preserved.
        aligned: The reading's lengths for *vowels*.
        stems: Stem prefixes keyed by lowercased lemma and part of speech.
        rules: The position rules in force.

    Returns:
        The per-vowel lengths with the stem's stated lengths, and the source's cost on the
        first preserved vowel, or None when no stem can be preserved.
    """
    stem = stems.get(f'{reading.lemma.lower()}|{reading.pos.lower()}')
    if not stem or not word.normalised.startswith(stem):
        return None
    stem_slots = sum(1 for position in vowels if position < len(stem))
    if stem_slots == 0 or stem_slots >= len(vowels):
        return None
    lengths = list(_rule_lengths(word, vowels, rules))
    source_cost = rank_of(reading) + reading.cost
    charged = False
    for ordinal in range(stem_slots):
        length = aligned[ordinal]
        if length is Length.UNKNOWN:
            continue
        lengths[ordinal] = (
            length,
            f'stem:{reading.lemma}:{reading.pos}',
            source_cost if not charged else 0.0,
        )
        charged = True
    if not charged:
        return None
    return tuple(lengths)


def _rule_lengths(
    word: NormalisedWord, vowels: tuple[int, ...], rules: PositionRules
) -> tuple[tuple[Length, str, float], ...]:
    """Return the lengths the rules can state without a lexicon, and what each cost.

    Args:
        word: The normalised word, whose letters keep the character that was printed.
        vowels: The vowel letters' positions.
        rules: The position rules in force.

    Returns:
        One ``(length, evidence, cost)`` triple per vowel letter.
    """
    letters = word.normalised
    out: list[tuple[Length, str, int]] = []
    for index in vowels:
        found = rules.class_length(letters, index)
        if found is not None:
            out.append((found[0], found[1], RULE_COST))
            continue
        source, _ = decompose(word.letters[index].source.lower())
        if is_greek_letter(source) and source in GREEK_LONG:
            out.append((Length.LONG, 'greek-letter', RULE_COST))
            continue
        if is_greek_letter(source) and source in GREEK_SHORT:
            out.append((Length.SHORT, 'greek-letter', RULE_COST))
            continue
        if word.letters[index].long:
            out.append((Length.LONG, 'macron', TEXT_COST))
            continue
        out.append((Length.UNKNOWN, 'unknown', UNKNOWN_COST))
    return tuple(out)



def weight_options(
    nucleus: Nucleus,
    coda: str,
    next_onset: str,
    final: bool,
    rules: PositionRules,
    break_after: bool = False,
    soft_position: int = 0,
) -> tuple[tuple[Weight, int, str], ...]:
    """Return the weights a syllable may carry, with the cost of each reading.

    A diphthong is long by nature, so where a long nucleus licenses a heavy syllable the tag names
    the diphthong rather than a vowel length. A syllable is heavy by position when the consonants
    that close it and those that open the next amount to two between them: a coda of one with no
    consonant after it does not make position and the vowel's length decides, which is what `adhūc`
    shows, since `h` neither closes a syllable nor counts towards position.

    The coda is counted by its sounds: `x` stands for `k` in the coda and `s` in the onset of the
    next syllable, so `ax|is` is heavy, and an `x` run before a vowel counts two as well; medial `z`
    is pronounced double and is never an onset, while a word-initial `z` counts one, so `nemorōsa`
    is light on its `a` before the `Z` of `Zacynthos`.

    *break_after* says that the run which follows begins the next word, and then it is one consonant
    at most however many stand there: no combination at a word-initial position counts for more than
    a single consonant would, so `pōnite spēs` is light on `te` before the two of `sp`, and a
    word-final short vowel is never made heavy by a word-initial cluster. The one consonant still
    counts, because a coda of one and an onset of one amount to two; where position does not apply,
    the vowel's length decides.

    Args:
        nucleus: The syllable's nucleus, with its length.
        coda: The consonants that close the syllable.
        next_onset: The consonants that open the next syllable, in this word or the next.
        final: Whether this is the word's last syllable, whose weight is deferred.
        rules: The position rules in force.
        break_after: Whether *next_onset* begins the next word.
        soft_position: What a strict shape pays to read through a position one of whose consonants
            is a continuant, or 0 to forbid the reading.

    Returns:
        Each weight with its cost and a tag naming what decided it.
    """
    if final:
        return ((Weight.UNKNOWN, 0, 'final-syllable'),)
    following = rules.opening(next_onset)
    if break_after:
        following = min(following, 1)
    closed = rules.closing(coda)
    if closed >= 1 and closed + following >= 2:
        if soft_position and any(char in CONTINUANTS for char in coda + next_onset):
            return (
                (Weight.LONG, 0, 'closed'),
                (Weight.SHORT, soft_position, 'soft-position'),
            )
        return ((Weight.LONG, 0, 'closed'),)
    tag = 'diphthong' if nucleus.kind is NucleusKind.DIPHTHONG else 'long-vowel'
    if following >= 2:
        if _stop_plus_liquid(next_onset, rules.stop_plus_liquid_except):
            if nucleus.length is Length.LONG:
                return ((Weight.LONG, 0, tag),)
            return ((Weight.SHORT, 0, 'muta-cum-liquida'), (Weight.LONG, 1, 'position'))
        if _stop_plus_nasal(next_onset, rules.stop_plus_nasal):
            if nucleus.length is Length.LONG:
                return ((Weight.LONG, 0, tag),)
            if prices.STOP_NASAL_COST >= 0:
                return (
                    (Weight.LONG, 0, 'position'),
                    (Weight.SHORT, prices.STOP_NASAL_COST, 'stop-plus-nasal'),
                )
        return ((Weight.LONG, 0, 'position'),)
    if nucleus.length is Length.LONG:
        return ((Weight.LONG, 0, tag),)
    if nucleus.length is Length.SHORT:
        return ((Weight.SHORT, 0, 'short-vowel'),)
    return (
        (Weight.LONG, UNKNOWN_COST + prices.UNSUPPORTED_LONG_COST, 'unknown-vowel'),
        (Weight.SHORT, UNKNOWN_COST, 'unknown-vowel'),
    )



def weightings(
    word: NormalisedWord,
    division: Division,
    lexicon: Lexicon,
    rules: PositionRules,
    morphology: Morphology | None = None,
    consonants: frozenset[int] = frozenset(),
    soft_position: int = 0,
    stems: Mapping[str, str] | None = None,
) -> tuple[Weighting, ...]:
    """Return every way of weighting *division*, cheapest first.

    A vowel's length comes from the lexicon, then from the morphology, then from one of Allen's
    classes, then from the Greek script, then from a printed macron, and otherwise it is unknown.
    Each assignment becomes a weighting, and every syllable's weight follows from its vowel and its
    letters; a two-vowel nucleus is always heavy, while a glide consonant leaves a one-vowel
    nucleus that may be light. The last syllable is left unweighted, since the word alone does not
    say what onset follows it in the line. When *stems* names a stem for a reading, a fallback
    keeps the stem's stated vowel lengths and leaves the ending to the rules.

    Args:
        word: The normalised word.
        division: One of the word's divisions.
        lexicon: The readings the lexicon holds for the word.
        rules: The position rules in force.
        morphology: The morphology, when one is in use.
        consonants: Positions known to be consonants whatever the letter is, which are not slots
            a length is stated for.
        soft_position: What a strict shape pays to read through a position one of whose consonants
            is a continuant, or 0 to forbid the reading.
        stems: Stem prefixes keyed by lowercased lemma and part of speech, or None for no stem
            fallback.

    Returns:
        The weightings, cheapest first; empty when a syllable has no vowel to weight.
    """
    letters = word.normalised
    vowels = _vowel_letters(letters, consonants)
    if not vowels:
        return ()
    candidates: list[tuple[tuple[tuple[Length, str, float], ...], float, tuple[str, ...]]] = []
    for reading in lexicon.readings(letters):
        aligned = _fitting_lengths(reading, letters, consonants)
        if aligned is None:
            continue
        stated = replace(reading, lengths=aligned)
        built = _reading_lengths(stated, len(vowels), rank_of(reading) + reading.cost)
        if built is not None:
            candidates.append((built[0], 0, built[1]))
        if stems is not None:
            fallback = _stem_fallback(word, vowels, reading, aligned, stems, rules)
            if fallback is not None:
                candidates.append(
                    (fallback, 0, (f'stem:{reading.lemma}:{reading.pos}',))
                )
    if morphology is not None:
        for reading in morphology.readings(letters):
            aligned = _fitting_lengths(reading, letters, consonants)
            if aligned is None:
                continue
            built = _reading_lengths(
                replace(reading, lengths=aligned), len(vowels), MORPHOLOGY_COST
            )
            if built is not None:
                candidates.append((built[0], 0, built[1]))
    candidates.append((_rule_lengths(word, vowels, rules), 0, ()))
    found: dict[
        tuple[tuple[Length, ...], tuple[Weight, ...]],
        tuple[float, tuple[str, ...], tuple[Syllable, ...]],
    ] = {}
    for lengths, extra, tags in candidates:
        for syllables in structure(
            word, division, lengths, rules, consonants, soft_position
        ):
            key = (
                tuple(syllable.nucleus.length for syllable in syllables),
                tuple(syllable.weight for syllable in syllables),
            )
            total = extra + sum(syllable.cost for syllable in syllables)
            marks = (*tags, *(tag for syllable in syllables for tag in syllable.rules))
            known = found.get(key)
            if known is None or total < known[0]:
                found[key] = (total, marks, syllables)
    ordered = sorted(found.items(), key=lambda item: (item[1][0], item[0][0], item[0][1]))
    return tuple(
        Weighting(syllables=value[2], cost=value[0], rules=value[1])
        for _, value in ordered[:MAX_WEIGHTINGS]
    )

