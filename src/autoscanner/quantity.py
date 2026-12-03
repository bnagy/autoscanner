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
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise, product
from pathlib import Path

from autoscanner.model import Weight
from autoscanner.orthography import NormalisedWord
from autoscanner.syllabify import Division
from autoscanner.text import VOWELS, decompose, is_greek_letter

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

#: What the decoder charges for making a vowel long whose length nothing states.
#:
#: Silence is not evidence for length, so a vowel whose length no source gives is short, and a
#: reading that makes it long is a decision that has to be paid for. Without the charge the two
#: choices cost the same and the metre decides, which in a fragment means declaring every unknown
#: vowel long to fill a foot: `Dardanidae` has four syllables and only `Dar` is settled, by
#: position, so `SSSS` and `SwwS` cost the same and the template took the one that fills two
#: spondees. A run of four long syllables on no evidence is not a reading Latin offers, and the
#: price says so without naming any word. It survives the refund that pays silence once per word,
#: because it prices a decision rather than an absence. Four is where the gain stops: with the count
#: at forty and the division at four, gold agreement is 9,783 lines with this price off, 9,810 at
#: two, 9,813 at four, 9,812 at six and 9,812 at eight, so the whole gain arrives by four and beyond
#: it the decoder begins to prefer heavies the corpus would not, measured 2026-12-02.
UNSUPPORTED_LONG_COST = 4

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

    def opening(self, run: str) -> int:
        """Return how many consonants *run* contributes when it opens a syllable.

        A letter is one consonant however many sounds it stands for. A doubled letter closes the
        syllable it sits in and heads the next one, but it does not reach back any further than a
        single consonant would: `a|xis` is light on the corpus's practice in the tokens the lexicon
        leaves short, where `ax|is` is heavy because `x` stands in the coda of the syllable before
        it, which is what any coda consonant does and no more. `nemorōsa Zacynthos` is light on `sa`
        for the same reason, 0 tokens of 12 weighing it heavy before a word-initial `z`. A digraph
        counts once, since it is one sound written twice, and `h` counts not at all.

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
    cost: int
    rules: tuple[str, ...]       # what the nucleus's length and the weight rest on


@dataclass(frozen=True, slots=True)
class Weighting:
    """One way of weighting a division, with what it cost and what justified it."""

    syllables: tuple[Syllable, ...]
    cost: int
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
    lengths: Sequence[tuple[Length, str, int]],
    rules: PositionRules,
    consonants: frozenset[int] = frozenset(),
) -> tuple[tuple[Syllable, ...], ...]:
    """Return every way of building *division* into syllables under one assignment of lengths.

    Each syllable's nucleus is what the division put between its consonants, so a nucleus of two
    adjacent vowel letters is a diphthong because the division joined them, whatever the profile
    charged for the join. A diphthong is long by nature; a single vowel takes the length the
    assignment states for it. A syllable whose weight is open offers more than one reading, so the
    result is one syllable sequence per combination.

    Args:
        word: The normalised word.
        division: One of the word's divisions.
        lengths: One ``(length, evidence, cost)`` triple per vowel letter of the word.
        rules: The position rules in force.
        consonants: Positions known to be consonants whatever the letter is, which are not slots
            a length is stated for.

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
    built: list[tuple[str, Nucleus, str, int, str]] = []
    for start, end in spans:
        inside = [index for index in vowels if start <= index < end and roles[index] == 'vowel']
        if not inside:
            return ()
        if len(inside) > 2 or inside[-1] - inside[0] != len(inside) - 1:
            return ()
        places = tuple(inside)
        text = ''.join(letters[index] for index in places)
        if kind_of(text) is NucleusKind.DIPHTHONG:
            nucleus = Nucleus(
                letters=text,
                places=places,
                ordinals=tuple(ordinals[index] for index in places),
                kind=NucleusKind.DIPHTHONG,
                length=Length.LONG,
                evidence='diphthong',
            )
            cost, evidence = 0, 'diphthong'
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
        built.append(
            (
                letters[start : places[0]],
                nucleus,
                letters[places[-1] + 1 : end],
                cost,
                evidence,
            )
        )
    per_syllable = []
    for place, (_, nucleus, coda, _, _) in enumerate(built):
        following = built[place + 1][0] if place + 1 < len(built) else ''
        per_syllable.append(
            weight_options(nucleus, coda, following, place == len(built) - 1, rules)
        )
    out: list[tuple[Syllable, ...]] = []
    for choice in product(*per_syllable):
        syllables = []
        for place, (weight, extra, weight_tag) in enumerate(choice):
            onset, nucleus, coda, cost, evidence = built[place]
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



def _stop_plus_liquid(onset: str) -> bool:
    """Return whether *onset* is a plosive followed by a liquid, the group Allen leaves open.

    `h` is not a consonant for position, so it is skipped when the liquid is looked for: `thr`,
    `phr` and `chr` are a plosive and a liquid, `th` and `ph` and `ch` being single sounds, and a
    reading that made `ra` in `barathrī` heavy before `thr` would break a line gold scans.

    Args:
        onset: The consonants that open a syllable.

    Returns:
        True if the first two consonants are a plosive and a liquid.
    """
    consonants = [char for char in onset if char != 'h']
    return len(consonants) >= 2 and consonants[0] in STOPS and consonants[1] in LIQUIDS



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
    reading: Reading, vowels: int, cost: int
) -> tuple[tuple[tuple[Length, str, int], ...], tuple[str, ...]] | None:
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
    return lengths, (f'{reading.lemma}:{reading.pos}',)


def _rule_lengths(
    word: NormalisedWord, vowels: tuple[int, ...], rules: PositionRules
) -> tuple[tuple[Length, str, int], ...]:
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
) -> tuple[tuple[Weight, int, str], ...]:
    """Return the weights a syllable may carry, with the cost of each reading.

    A diphthong is long by nature, so where a long nucleus licenses a heavy syllable the tag names
    the diphthong rather than a vowel length. A syllable is heavy by position when the consonants
    that close it and those that open the next amount to two between them: one consonant in the coda
    and nothing after it leaves the vowel short, which is what `adhūc` shows, since `h` neither
    closes a syllable nor counts towards position.

    The coda is counted by its sounds and the onset that follows by its letters: a doubled letter
    closes the syllable it stands in and heads the next one, where it is one consonant and reaches
    back no further than that. `ax|is` is heavy from the coda `x`, and `a|xis` light, and so is
    `nemorōsa` on its `a` before the `Z` of `Zacynthos`.

    *break_after* says that the run which follows begins the next word, and then it is one consonant
    at most however many stand there: no combination at a word-initial position lengthens the
    syllable before it any further than a single consonant would, so `pōnite spēs` is light on `te`
    before the two of `sp`, and a word-final short vowel is never made heavy by a word-initial
    cluster. The one consonant still counts, because a coda consonant needs one after it to stay in
    the coda, and without it the consonant moves and the syllable is open.

    Args:
        nucleus: The syllable's nucleus, with its length.
        coda: The consonants that close the syllable.
        next_onset: The consonants that open the next syllable, in this word or the next.
        final: Whether this is the word's last syllable, whose weight is deferred.
        rules: The position rules in force.
        break_after: Whether *next_onset* begins the next word.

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
        return ((Weight.LONG, 0, 'closed'),)
    tag = 'diphthong' if nucleus.kind is NucleusKind.DIPHTHONG else 'long-vowel'
    if following >= 2:
        if _stop_plus_liquid(next_onset):
            if nucleus.length is Length.LONG:
                return ((Weight.LONG, 0, tag),)
            return ((Weight.SHORT, 0, 'muta-cum-liquida'), (Weight.LONG, 1, 'position'))
        return ((Weight.LONG, 0, 'position'),)
    if nucleus.length is Length.LONG:
        return ((Weight.LONG, 0, tag),)
    if nucleus.length is Length.SHORT:
        return ((Weight.SHORT, 0, 'short-vowel'),)
    return (
        (Weight.LONG, UNKNOWN_COST + UNSUPPORTED_LONG_COST, 'unknown-vowel'),
        (Weight.SHORT, UNKNOWN_COST, 'unknown-vowel'),
    )



def weightings(
    word: NormalisedWord,
    division: Division,
    lexicon: Lexicon,
    rules: PositionRules,
    morphology: Morphology | None = None,
    consonants: frozenset[int] = frozenset(),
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
        consonants: Positions known to be consonants whatever the letter is, which are not slots
            a length is stated for.

    Returns:
        The weightings, cheapest first; empty when a syllable has no vowel to weight.
    """
    letters = word.normalised
    vowels = _vowel_letters(letters, consonants)
    if not vowels:
        return ()
    candidates: list[tuple[tuple[tuple[Length, str, int], ...], int, tuple[str, ...]]] = []
    for reading in lexicon.readings(letters):
        built = _reading_lengths(reading, len(vowels), rank_of(reading))
        if built is not None:
            candidates.append((built[0], 0, built[1]))
    if morphology is not None:
        for reading in morphology.readings(letters):
            built = _reading_lengths(reading, len(vowels), MORPHOLOGY_COST)
            if built is not None:
                candidates.append((built[0], 0, built[1]))
    candidates.append((_rule_lengths(word, vowels, rules), 0, ()))
    found: dict[
        tuple[tuple[Length, ...], tuple[Weight, ...]],
        tuple[int, tuple[str, ...], tuple[Syllable, ...]],
    ] = {}
    for lengths, extra, tags in candidates:
        for syllables in structure(word, division, lengths, rules, consonants):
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

