"""Vowel length, and the syllable weight that follows from it.

A vowel is long or short; a syllable is heavy or light (ADR 0003). This module turns the first into
the second: it takes a word, one of its divisions and the evidence the lexicon holds, and returns
the weightings that division can carry, each with its cost and the rules that justify it.

Two rules govern everything here. A vowel's length comes from evidence — a lexicon reading, one of
Allen's lengthening classes, the script for Greek, or a printed macron as the weakest source — and
never from the weight of the syllable it sits in. And no weight is stated without the division that
induces it, because the division decides which consonants close the syllable: `pat|ris` is heavy and
`pa|tris` is light, on the same short vowel.

The last syllable of a word is left unweighted. Its weight depends on the first consonant of the
word that follows, which this module cannot see; the lattice and `phonology` settle it at M3.
"""

from __future__ import annotations

import json
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise, product
from pathlib import Path

from autoscanner.model import Weight
from autoscanner.orthography import NormalisedWord
from autoscanner.syllabify import Division
from autoscanner.text import VOWELS, decompose, is_greek_letter

#: Vowel pairs that stand as one nucleus, mirroring the cost-0 nuclei of the committed profiles.
DIPHTHONGS = frozenset({'ae', 'au', 'oe', 'ai', 'ei', 'oi', 'ou', 'eu'})

#: The letters that count as consonants when a syllable is closed or a class is tested.
CONSONANTS = frozenset('bcdfghjklmnpqrstvwxz')

#: Consonants that close a syllable before a following consonant opens the next one.
STOPS = frozenset('bcdfgpt')
LIQUIDS = frozenset('lr')

#: What each source of evidence costs. Cost ranks evidence and never removes a reading.
LEWIS_SHORT_COST = 0
WIKTIONARY_COST = 1
MORPHOLOGY_COST = 2
RULE_COST = 2
TEXT_COST = 3
GOLD_COST = 3
UNKNOWN_COST = 4

#: The largest set of weightings any division may produce, as M1 bounds its own lattice.
MAX_WEIGHTINGS = 64

#: Greek letters whose length the script states outright. Alpha, iota and upsilon are dichronous.
GREEK_LONG = frozenset('ηωΗΩ')
GREEK_SHORT = frozenset('εοΕΟ')


class QuantityError(Exception):
    """A rules file omits something the loader refuses to guess."""


class Length(StrEnum):
    """The length of a vowel, which belongs to the word rather than to the metre."""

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
        counts once, and `h` counts not at all.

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


@dataclass(frozen=True, slots=True)
class Weighting:
    """One way of weighting a division, with what it cost and what justified it."""

    lengths: tuple[Length, ...]
    weights: tuple[Weight, ...]
    cost: int
    rules: tuple[str, ...]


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
        },
        single_sounds={
            'qu': _integer(head, 'qu_counts_as', 'the position table'),
            'gu': _integer(head, 'gu_counts_as', 'the position table'),
        },
        stop_plus_liquid=_text(head, 'stop_plus_liquid', 'the position table'),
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


def _vowel_positions(word: NormalisedWord) -> tuple[int, ...]:
    """Return the letter indices that are vowels, with the `u` of `qu` excluded.

    Args:
        word: The normalised word.

    Returns:
        The vowel letters' positions, ascending.
    """
    out: list[int] = []
    for index, letter in enumerate(word.letters):
        if letter.char not in VOWELS:
            continue
        if letter.source.lower() in ('v', 'j'):
            continue
        if letter.char == 'u' and index and word.letters[index - 1].char == 'q':
            continue
        out.append(index)
    return tuple(out)


def _nuclei(
    letters: str, spans: tuple[tuple[int, int], ...], vowels: tuple[int, ...]
) -> tuple[tuple[int, bool], ...] | None:
    """Return each syllable's nucleus, as its place among the vowels and whether it is a diphthong.

    Args:
        letters: The word's normalised letters.
        spans: Each syllable's letter span.
        vowels: The vowel letters' positions.

    Returns:
        One pair per syllable, or None when a syllable holds no vowel.
    """
    out: list[tuple[int, bool]] = []
    for start, end in spans:
        inside = [place for place, index in enumerate(vowels) if start <= index < end]
        if not inside:
            return None
        last = inside[-1]
        diphthong = False
        if len(inside) >= 2:
            first, second = vowels[inside[-2]], vowels[last]
            if second == first + 1 and letters[first : second + 1] in DIPHTHONGS:
                diphthong = True
        out.append((last, diphthong))
    return tuple(out)


def _coda_and_onset(
    letters: str,
    spans: tuple[tuple[int, int], ...],
    vowels: tuple[int, ...],
    nucleus: int,
    place: int,
) -> tuple[str, str]:
    """Return the consonants that follow a syllable's nucleus and those that open the next.

    Args:
        letters: The word's normalised letters.
        spans: Each syllable's letter span.
        vowels: The vowel letters' positions.
        nucleus: The place of this syllable's nucleus among the vowels.
        place: Which syllable is being weighted.

    Returns:
        The coda and the following onset, either of which may be empty.
    """
    _, end = spans[place]
    coda = letters[vowels[nucleus] + 1 : end]
    onset = ''
    if place + 1 < len(spans):
        start, stop = spans[place + 1]
        head = letters[start:stop]
        cut = 0
        while cut < len(head) and head[cut] not in VOWELS:
            cut += 1
        onset = head[:cut]
    return coda, onset


def _stop_plus_liquid(onset: str) -> bool:
    """Return whether *onset* is a plosive followed by a liquid, the group Allen leaves open.

    Args:
        onset: The consonants that open a syllable.

    Returns:
        True if the first two consonants are a plosive and a liquid.
    """
    return len(onset) >= 2 and onset[0] in STOPS and onset[1] in LIQUIDS



def rank_of(reading: Reading) -> int:
    """Return the rank of the source that licenses *reading*.

    A lower number outranks a higher one, and the rank is also what the reading costs, so that a
    better source is always the cheaper candidate. Wiktionary outranks Lewis & Short because it
    indexes inflected forms, and the dictionary is a gap-filler: its headwords are lemmas, and it is
    silent on the forms Wiktionary knows (ADR 0005).

    Args:
        reading: The reading in question.

    Returns:
        The rank: Wiktionary 0, and Lewis & Short 1.
    """
    return LEWIS_SHORT_COST if reading.source != 'lewis-short' else WIKTIONARY_COST


def _reading_lengths(
    reading: Reading, nuclei: tuple[tuple[int, bool], ...], vowels: int, cost: int
) -> tuple[tuple[Length, ...], int, tuple[str, ...]] | None:
    """Return a reading's lengths per syllable, or None when it does not fit the word.

    Args:
        reading: The reading to convert.
        nuclei: Each syllable's nucleus: its vowel place, and whether it is a diphthong.
        vowels: How many vowel letters the word has.
        cost: What the source of the reading costs.

    Returns:
        The lengths per syllable, the cost and a tag naming the reading.
    """
    if len(reading.lengths) != vowels:
        return None
    lengths = tuple(
        Length.LONG if diphthong else reading.lengths[place] for place, diphthong in nuclei
    )
    return lengths, cost, (f'{reading.lemma}:{reading.pos}',)


def _rule_lengths(
    word: NormalisedWord,
    letters: str,
    vowels: tuple[int, ...],
    nuclei: tuple[tuple[int, bool], ...],
    rules: PositionRules,
) -> tuple[tuple[Length, ...], int, tuple[str, ...]]:
    """Return the lengths the rules can state without a lexicon, and what each cost.

    Args:
        word: The normalised word, whose letters keep the character that was printed.
        letters: The word's normalised letters.
        vowels: The vowel letters' positions.
        nuclei: Each syllable's nucleus: its vowel place, and whether it is a diphthong.
        rules: The position rules in force.

    Returns:
        The lengths per syllable, the cost and the rules used.
    """
    per_vowel: list[Length] = []
    tags: list[str] = []
    cost = 0
    for index in vowels:
        found = rules.class_length(letters, index)
        if found is not None:
            per_vowel.append(found[0])
            tags.append(found[1])
            cost += RULE_COST
            continue
        source, _ = decompose(word.letters[index].source.lower())
        if is_greek_letter(source):
            if source in GREEK_LONG:
                per_vowel.append(Length.LONG)
                tags.append('greek-letter')
                cost += RULE_COST
                continue
            if source in GREEK_SHORT:
                per_vowel.append(Length.SHORT)
                tags.append('greek-letter')
                cost += RULE_COST
                continue
        if word.letters[index].long:
            per_vowel.append(Length.LONG)
            tags.append('macron')
            cost += TEXT_COST
            continue
        per_vowel.append(Length.UNKNOWN)
        tags.append('unknown')
        cost += UNKNOWN_COST
    lengths = tuple(Length.LONG if diphthong else per_vowel[place] for place, diphthong in nuclei)
    return lengths, cost, tuple(tags)



def _options(
    length: Length, coda: str, onset: str, final: bool, rules: PositionRules
) -> tuple[tuple[Weight, int, str], ...]:
    """Return the weights a syllable may carry, with the cost of each reading.

    Args:
        length: The length of the syllable's vowel.
        coda: The consonants that close the syllable.
        onset: The consonants that open the next syllable.
        final: Whether this is the word's last syllable, whose weight is deferred.
        rules: The position rules in force.

    Returns:
        Each weight with its cost and a tag naming the rule used.
    """
    if final:
        return ((Weight.UNKNOWN, 0, 'final-syllable'),)
    if rules.closing(coda) >= 1:
        return ((Weight.LONG, 0, 'closed'),)
    if rules.closing(onset) >= 2:
        if _stop_plus_liquid(onset):
            if length is Length.LONG:
                return ((Weight.LONG, 0, 'long-vowel'),)
            return ((Weight.SHORT, 0, 'muta-cum-liquida'), (Weight.LONG, 1, 'position'))
        return ((Weight.LONG, 0, 'position'),)
    if length is Length.LONG:
        return ((Weight.LONG, 0, 'long-vowel'),)
    if length is Length.SHORT:
        return ((Weight.SHORT, 0, 'short-vowel'),)
    return (
        (Weight.LONG, UNKNOWN_COST, 'unknown-vowel'),
        (Weight.SHORT, UNKNOWN_COST, 'unknown-vowel'),
    )



def weightings(
    word: NormalisedWord,
    division: Division,
    lexicon: Lexicon,
    rules: PositionRules,
    morphology: Morphology | None = None,
) -> tuple[Weighting, ...]:
    """Return every way of weighting *division*, cheapest first.

    A vowel's length comes from the lexicon, then from the morphology, then from one of Allen's
    classes, then from the Greek script, then from a printed macron, and otherwise it is unknown.
    Each assignment becomes a weighting, and every syllable's weight follows from its vowel and its
    letters. The last syllable is left unweighted, since its weight depends on what follows.

    Args:
        word: The normalised word.
        division: One of the word's divisions.
        lexicon: The readings the lexicon holds for the word.
        rules: The position rules in force.
        morphology: The morphology, when one is in use.

    Returns:
        The weightings, cheapest first; empty when a syllable has no vowel to weight.
    """
    letters = word.normalised
    spans = _slices(division, len(word.letters))
    vowels = _vowel_positions(word)
    if not vowels:
        return ()
    nuclei = _nuclei(letters, spans, vowels)
    if nuclei is None:
        return ()
    candidates: list[tuple[tuple[Length, ...], int, tuple[str, ...]]] = []
    for reading in lexicon.readings(letters):
        built = _reading_lengths(reading, nuclei, len(vowels), rank_of(reading))
        if built is not None:
            candidates.append(built)
    if morphology is not None:
        for reading in morphology.readings(letters):
            built = _reading_lengths(reading, nuclei, len(vowels), MORPHOLOGY_COST)
            if built is not None:
                candidates.append(built)
    candidates.append(_rule_lengths(word, letters, vowels, nuclei, rules))
    found: dict[tuple[tuple[Length, ...], tuple[Weight, ...]], tuple[int, tuple[str, ...]]] = {}
    for lengths, cost, tags in candidates:
        per_syllable = []
        for place, (nucleus, _) in enumerate(nuclei):
            coda, onset = _coda_and_onset(letters, spans, vowels, nucleus, place)
            per_syllable.append(
                _options(lengths[place], coda, onset, place == len(nuclei) - 1, rules)
            )
        for choice in product(*per_syllable):
            weights = tuple(option[0] for option in choice)
            marks = (*tags, *(option[2] for option in choice))
            total = cost + sum(option[1] for option in choice)
            known = found.get((lengths, weights))
            if known is None or total < known[0]:
                found[(lengths, weights)] = (total, marks)
    ordered = sorted(found.items(), key=lambda item: (item[1][0], item[0][0], item[0][1]))
    return tuple(
        Weighting(lengths=pair[0], weights=pair[1], cost=value[0], rules=value[1])
        for pair, value in ordered[:MAX_WEIGHTINGS]
    )

