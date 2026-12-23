"""Orthographic profiles, and the reduction of a printed word to the letters that matter.

A profile is a description of how one text writes Latin: which characters stand for which,
and which vowel pairs it treats as one nucleus. The rules are data, in ``knowledge/``, and
every entry carries the evidence for itself.

The reduction is reversible. Each letter keeps the character it was printed as, so a result
can always be traced back to the text, and the printed character is never read in the
analysis itself: a word is analysed the same way whether it is written ``silvae`` or
``siluae``, ``cuius`` or ``cujus``.
"""

from __future__ import annotations

import tomllib
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from autoscanner.text import (
    IOTA_SUBSCRIPT,
    MACRA,
    VOWELS,
    decompose,
    is_foreign_letter,
    is_greek_letter,
    is_letter,
    normalise_char,
)

#: The characters that print one vowel by writing a ligature of two.
LIGATURES = frozenset({'æ', 'œ'})

#: The macra, which the corpus uses to mark quantity.
MACRON_CHARS = frozenset(MACRA)

#: The repository's knowledge base, resolved from this file's location.
KB_ROOT = Path(__file__).resolve().parents[2] / 'knowledge'


class ProfileError(Exception):
    """A profile omits something the loader refuses to guess."""


@dataclass(frozen=True, slots=True)
class Normalisation:
    """One spelling equivalence, with the evidence for it."""

    printed: str
    normalised: str
    evidence: str
    provisional: bool = False


@dataclass(frozen=True, slots=True)
class Nucleus:
    """One vowel pair, and what it costs to read it as a single nucleus."""

    letters: str
    join_cost: int
    evidence: str
    provisional: bool = False


@dataclass(frozen=True, slots=True)
class OrthographyProfile:
    """How one text writes Latin."""

    name: str
    description: str
    normalisations: tuple[Normalisation, ...]
    nuclei: tuple[Nucleus, ...]

    def normalise(self, letters: str) -> str:
        """Apply every normalisation in the profile to *letters*.

        Args:
            letters: Lowercase letters without macra.

        Returns:
            The letters with every equivalence applied.
        """
        table = {entry.printed: entry.normalised for entry in self.normalisations}
        return ''.join(table.get(char, char) for char in letters)

    def join_cost(self, pair: str) -> int:
        """Return what it costs to read *pair* as one nucleus.

        A pair the profile says nothing about costs 1, which is to say its reading for it is
        two nuclei: silence is not evidence for a diphthong.

        Args:
            pair: Two letters, normalised and without macra.

        Returns:
            The cost of the joined reading; 0 is the profile's preferred analysis.
        """
        for nucleus in self.nuclei:
            if nucleus.letters == pair:
                return nucleus.join_cost
        return 1

    @property
    def diphthongs(self) -> frozenset[str]:
        """Return the pairs the profile reads as one nucleus at no cost.

        Those are the profile's diphthongs, which are long as a unit. A pair it charges for is a
        join whose weight the corpus decides, and a pair it says nothing about is not evidence
        for a diphthong at all.

        Returns:
            The pairs whose `join_cost` is zero.
        """
        return frozenset(nucleus.letters for nucleus in self.nuclei if nucleus.join_cost == 0)


@dataclass(frozen=True, slots=True)
class Letter:
    """One letter of a word, with where it came from.

    ``source`` records the character as printed, which the orthography report needs and
    which makes the normalisation reversible. Nothing in the analysis reads it, so ``u`` and ``v``
    behave alike and so do ``i`` and ``j``.
    """

    char: str
    long: bool
    source: str
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class NormalisedWord:
    """A word reduced to the letters that carry syllable structure."""

    surface: str
    letters: tuple[Letter, ...]
    dropped: tuple[tuple[str, int], ...]
    profile: str

    @property
    def normalised(self) -> str:
        """Return the letters as one string, normalised and without macra.

        Returns:
            The word's letters, which is also the key on which two spellings of one word
            compare equal.
        """
        return ''.join(letter.char for letter in self.letters)


def _text(entry: Mapping[str, object], key: str, where: str) -> str:
    """Return *entry[key]* as text, or raise when the profile omits it.

    Args:
        entry: One table from the profile.
        key: The field that must be present.
        where: A description of the table, for the error message.

    Returns:
        The value of the field.

    Raises:
        ProfileError: If the field is missing.
    """
    if key not in entry:
        raise ProfileError(f'{where} has no {key!r}')
    return str(entry[key])


def _integer(entry: Mapping[str, object], key: str, where: str) -> int:
    """Return *entry[key]* as an integer, or raise.

    Args:
        entry: One table from the profile.
        key: The field that must be present and integral.
        where: A description of the table, for the error message.

    Returns:
        The value of the field.

    Raises:
        ProfileError: If the field is missing or is not an integer.
    """
    if key not in entry:
        raise ProfileError(f'{where} has no {key!r}')
    value = entry[key]
    if not isinstance(value, int) or isinstance(value, bool):
        raise ProfileError(f'{where} has a non-integer {key!r}: {value!r}')
    return value


def _flag(entry: Mapping[str, object], key: str) -> bool:
    """Return *entry[key]* as a flag, false when absent.

    Args:
        entry: One table from the profile.
        key: The field to read.

    Returns:
        The flag, defaulting to False.
    """
    return bool(entry.get(key, False))


def load_profile(path: Path) -> OrthographyProfile:
    """Read a profile from a TOML file.

    Every normalisation and every nucleus must carry a ``source``; an entry whose justification is a
    judgement rather than a published statement may set ``provisional = true``, and is then
    counted by the orthography report rather than silently trusted.

    Args:
        path: The TOML file to read.

    Returns:
        The profile it describes.

    Raises:
        ProfileError: If a table is missing a required field.
    """
    data = tomllib.loads(path.read_text(encoding='utf-8'))
    if 'profile' not in data:
        raise ProfileError(f'{path} has no [profile] table')
    head: Mapping[str, object] = data['profile']
    normalisations = tuple(
        Normalisation(
            printed=_text(entry, 'from', 'a normalisation'),
            normalised=_text(entry, 'to', 'a normalisation'),
            evidence=_text(entry, 'source', 'a normalisation'),
            provisional=_flag(entry, 'provisional'),
        )
        for entry in data.get('normalise', [])
    )
    nuclei = tuple(
        Nucleus(
            letters=_text(entry, 'letters', 'a nucleus'),
            join_cost=_integer(entry, 'join_cost', 'a nucleus'),
            evidence=_text(entry, 'source', 'a nucleus'),
            provisional=_flag(entry, 'provisional'),
        )
        for entry in data.get('nucleus', [])
    )
    return OrthographyProfile(
        name=_text(head, 'name', 'the profile'),
        description=str(head.get('description', '')),
        normalisations=normalisations,
        nuclei=nuclei,
    )


def _letters(expanded: str) -> bool:
    """Return whether *expanded* is a run of letters the analyser can read.

    Args:
        expanded: What a profile makes of one character.

    Returns:
        True if the text is non-empty and every character in it is a letter.
    """
    return bool(expanded) and all(piece.isalpha() for piece in expanded)


def normalise(text: str, profile: OrthographyProfile) -> NormalisedWord:
    """Reduce *text* to the letters that carry syllable structure.

    Case and macra are set aside, the profile's normalisations are applied, and everything that
    is not a Latin letter is recorded as dropped with its offset. A normalisation may expand one
    character into several letters, in which case the letters share the span of the character they
    came from.

    A letter of another script is decomposed first, because Greek is printed with its accents
    and breathings composed into the vowel: the base character is normalised through the profile,
    the marks are dropped, and the combining iota is read as the second letter it stands for.
    A Greek word therefore reduces to Latin letters through a Greek profile, and to nothing at
    all through a Latin one, which has no normalisation for the base character.

    Args:
        text: A word exactly as the text prints it.
        profile: The orthography the text is written in.

    Returns:
        The normalised word, with spans into *text*.
    """
    letters: list[Letter] = []
    dropped: list[tuple[str, int]] = []
    for index, char in enumerate(text):
        plain, marked = normalise_char(char)
        expanded = profile.normalise(plain)
        if _letters(expanded) and (is_letter(char) or expanded != plain):
            for piece in expanded:
                letters.append(
                    Letter(
                        char=piece,
                        long=marked and len(expanded) == 1,
                        source=char,
                        start=index,
                        end=index + 1,
                    )
                )
            continue
        if is_foreign_letter(char):
            base, marks = decompose(char)
            normalised = profile.normalise(base)
            if _letters(normalised) and normalised != base:
                for piece in normalised:
                    letters.append(
                        Letter(char=piece, long=False, source=char, start=index, end=index + 1)
                    )
                for mark in marks:
                    if mark == IOTA_SUBSCRIPT:
                        letters.append(
                            Letter(char='i', long=False, source=char, start=index, end=index + 1)
                        )
                    else:
                        dropped.append((mark, index))
                continue
        dropped.append((char, index))
    return NormalisedWord(
        surface=text,
        letters=tuple(letters),
        dropped=tuple(dropped),
        profile=profile.name,
    )


@dataclass(frozen=True, slots=True)
class OrthographyProfiles:
    """The profiles one document is read through, and the choice between them.

    A line of verse mixes scripts: the corpus quotes Greek inside Latin hexameters. The two
    scripts are written in different orthographies, since Greek has diphthongs Latin does not
    and Latin has ``v`` for a consonantal ``u``, so each word is read through the profile its
    own script chooses.
    """

    latin: OrthographyProfile
    greek: OrthographyProfile

    def for_text(self, text: str) -> OrthographyProfile:
        """Return the profile the word *text* is read through.

        Args:
            text: A word exactly as the text prints it.

        Returns:
            The Greek profile if the word contains a Greek letter, the Latin one otherwise.
        """
        return self.greek if any(is_greek_letter(char) for char in text) else self.latin

@dataclass(frozen=True, slots=True)
class OrthographyReport:
    """What a text does with the spellings a reader has to know about."""

    words: int
    consonants_written_u: int
    consonants_written_i: int
    vowels_written_u: int
    vowels_written_i: int
    digraphs: tuple[tuple[str, int], ...]
    ligatures: int
    macra_words: int
    foreign_words: int
    greek_words: int
    outside_alphabet: tuple[tuple[str, int], ...]

    def as_dict(self) -> dict[str, Any]:
        """Return the report as a JSON-ready mapping.

        Returns:
            A mapping with the counts, ready to serialise.
        """
        return {
            'words': self.words,
            'consonants_written_u': self.consonants_written_u,
            'consonants_written_i': self.consonants_written_i,
            'vowels_written_u': self.vowels_written_u,
            'vowels_written_i': self.vowels_written_i,
            'digraphs': dict(self.digraphs),
            'ligatures': self.ligatures,
            'macra_words': self.macra_words,
            'foreign_words': self.foreign_words,
            'greek_words': self.greek_words,
            'outside_alphabet': dict(self.outside_alphabet),
        }


def detect(texts: Iterable[str]) -> OrthographyReport:
    """Describe how a text spells what a Latin analyser has to recognise.

    The report is a description, not a decision: it says whether consonantal ``u`` is written
    ``v`` or ``u``, whether digraphs are spelled out or ligatured, how much of the text carries
    macra, how many words are printed in Greek script, and which characters fall outside the
    Latin alphabet with the counts. It is emitted beside a coverage run so that a reader knows
    which orthography an input is in, and it never changes an analysis.

    Args:
        texts: The words to describe, as printed.

    Returns:
        The report.
    """
    digraphs: Counter[str] = Counter()
    outside: Counter[str] = Counter()
    consonants_u = consonants_i = vowels_u = vowels_i = ligatures = macra = foreign = 0
    greek = 0
    words = 0
    for text in texts:
        words += 1
        lowered = text.lower()
        if any(char in MACRON_CHARS for char in lowered):
            macra += 1
        if any(char in LIGATURES for char in lowered):
            ligatures += 1
        if any(is_greek_letter(char) for char in text):
            greek += 1
        if any(is_foreign_letter(char) for char in text):
            foreign += 1
        stripped = ''.join(char for char in lowered if is_letter(char) or char in LIGATURES)
        for index, char in enumerate(stripped):
            following = stripped[index + 1] if index + 1 < len(stripped) else ''
            if char == 'v':
                consonants_u += 1
            elif char == 'j':
                consonants_i += 1
            elif char == 'u':
                if following in VOWELS:
                    consonants_u += 1
                else:
                    vowels_u += 1
            elif char == 'i':
                if following in VOWELS:
                    consonants_i += 1
                else:
                    vowels_i += 1
        for pair in ('ae', 'oe', 'au', 'eu', 'ei'):
            digraphs[pair] += stripped.count(pair)
        for char in text:
            if not is_letter(char) and char not in LIGATURES and not is_foreign_letter(char):
                outside[char] += 1
    return OrthographyReport(
        words=words,
        consonants_written_u=consonants_u,
        consonants_written_i=consonants_i,
        vowels_written_u=vowels_u,
        vowels_written_i=vowels_i,
        digraphs=tuple(sorted(digraphs.items())),
        ligatures=ligatures,
        macra_words=macra,
        foreign_words=foreign,
        greek_words=greek,
        outside_alphabet=tuple(outside.most_common(20)),
    )
