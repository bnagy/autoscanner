"""A syllable is a type: an onset, a nucleus that owns its quantity, and a coda."""

from __future__ import annotations

import pytest

from autoscanner.model import Weight
from autoscanner.orthography import (
    KB_ROOT,
    NormalisedWord,
    OrthographyProfile,
    load_profile,
    normalise,
)
from autoscanner.quantity import (
    Length,
    Lexicon,
    NucleusKind,
    PositionRules,
    Reading,
    Syllable,
    kind_of,
    load_position_rules,
    parts_of,
    structure,
    weightings,
)
from autoscanner.syllabify import Division, SyllableRules, divisions, load_rules, syllables

CLASSICAL = KB_ROOT / 'orthography' / 'classical.toml'
LATIN = KB_ROOT / 'syllabify' / 'latin.toml'
POSITION = KB_ROOT / 'quantity' / 'position.toml'

Lengths = tuple[tuple[Length, str, int], ...]
Syllables = tuple[Syllable, ...]


@pytest.fixture(scope='module')
def latin() -> SyllableRules:
    """Return the Latin syllable rules.

    Returns:
        The rules mined from the corpus.
    """
    return load_rules(LATIN)


@pytest.fixture(scope='module')
def classical() -> OrthographyProfile:
    """Return the classical profile.

    Returns:
        The profile the corpus is written in.
    """
    return load_profile(CLASSICAL)


@pytest.fixture(scope='module')
def position() -> PositionRules:
    """Return the position rules as committed.

    Returns:
        The rules Allen states, with their citations.
    """
    return load_position_rules(POSITION)


def _division(
    word: str, profile: OrthographyProfile, rules: SyllableRules, wanted: tuple[str, ...]
) -> tuple[NormalisedWord, Division]:
    """Return the normalised word and the division that reads as *wanted*.

    Args:
        word: The word as printed.
        profile: The orthography to read it in.
        rules: The syllable rules in force.
        wanted: The syllables the division must give.

    Returns:
        The normalised word and the division.
    """
    normalised = normalise(word, profile)
    lattice = divisions(normalised, profile, rules)
    for division in lattice.divisions:
        if syllables(lattice.word, division) == wanted:
            return lattice.word, division
    raise AssertionError(f'{word} has no division {wanted}')


def _lengths(*values: Length) -> Lengths:
    """Return one evidence-free length triple per vowel.

    Args:
        *values: One length per vowel letter.

    Returns:
        The triples the structure function takes.
    """
    return tuple((value, '', 0) for value in values)


def _cheapest(
    word: NormalisedWord, division: Division, lengths: Lengths, rules: PositionRules
) -> Syllables:
    """Return the cheapest syllable sequence for one division and assignment.

    Args:
        word: The normalised word.
        division: The division to build.
        lengths: One length triple per vowel letter.
        rules: The position rules in force.

    Returns:
        The syllables.
    """
    built = structure(word, division, lengths, rules)
    assert built
    return min(built, key=lambda sequence: sum(syllable.cost for syllable in sequence))


def test_the_parts_are_nullable_at_the_ends() -> None:
    """An onset and a coda may be empty, and a nucleus never is."""
    assert parts_of('a') == ('', 'a', '')
    assert parts_of('pat') == ('p', 'a', 't')
    assert parts_of('tris') == ('tr', 'i', 's')
    assert parts_of('quae') == ('qu', 'ae', '')
    assert parts_of('pf') is None
    assert parts_of('') is None


def test_a_nucleus_is_one_vowel_or_a_diphthong() -> None:
    """Two letters are a diphthong, one is a vowel, and three are not a nucleus."""
    assert kind_of('a') is NucleusKind.VOWEL
    assert kind_of('ae') is NucleusKind.DIPHTHONG
    assert parts_of('ahe') is None


def test_a_diphthong_is_a_kind_and_not_a_length(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """`sae|pe` has a diphthong nucleus, and `sa|e|pe` has three vowels."""
    joined, division = _division('saepe', classical, latin, ('sae', 'pe'))
    built = _cheapest(joined, division, _lengths(*(Length.SHORT,) * 3), position)
    assert built[0].nucleus.kind is NucleusKind.DIPHTHONG
    assert built[0].nucleus.length is Length.LONG
    assert 'diphthong' in built[0].rules
    split, other = _division('saepe', classical, latin, ('sa', 'e', 'pe'))
    apart = _cheapest(split, other, _lengths(*(Length.SHORT,) * 3), position)
    assert [syllable.nucleus.kind for syllable in apart] == [
        NucleusKind.VOWEL,
        NucleusKind.VOWEL,
        NucleusKind.VOWEL,
    ]


def test_the_greek_names_keep_both_readings(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """`or|pheus` and `or|phe|us` both survive, though the profile prices the join at 1."""
    two, division = _division('Orpheus', classical, latin, ('or', 'pheus'))
    joined = _cheapest(two, division, _lengths(Length.LONG, Length.SHORT, Length.LONG), position)
    assert joined[1].nucleus.kind is NucleusKind.DIPHTHONG
    three, other = _division('Orpheus', classical, latin, ('or', 'phe', 'us'))
    apart = _cheapest(three, other, _lengths(Length.LONG, Length.SHORT, Length.LONG), position)
    assert len(apart) == 3


def test_position_beats_a_diphthong(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """A diphthong heavy by nature and by position is tagged for position, which is stronger."""
    word, division = _division('aestas', classical, latin, ('aes', 'tas'))
    built = _cheapest(word, division, _lengths(*(Length.LONG,) * 3), position)
    assert built[0].weight is Weight.LONG
    assert 'closed' in built[0].rules


def test_the_last_syllable_is_unweighted(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """The final syllable's weight depends on the word that follows, so it is not stated."""
    word, division = _division('rosa', classical, latin, ('ro', 'sa'))
    built = _cheapest(word, division, _lengths(Length.LONG, Length.SHORT), position)
    assert built[-1].weight is Weight.UNKNOWN
    assert 'final-syllable' in built[-1].rules


def test_a_span_without_a_vowel_is_not_a_syllable(
    classical: OrthographyProfile, position: PositionRules
) -> None:
    """A division that cuts between two consonants produces no syllables at all."""
    word = normalise('astra', classical)
    cuts = Division(cuts=(1, 2), roles=('vowel',) + ('consonant',) * 4, cost=0, rules=())
    assert structure(word, cuts, _lengths(*(Length.SHORT,) * 2), position) == ()


def test_the_weighting_reads_the_nuclei(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """A weighting's lengths and weights are its syllables', in order."""
    word, division = _division('rosa', classical, latin, ('ro', 'sa'))
    reading = Reading(lemma='rosa', pos='noun', tags=(), lengths=(Length.LONG, Length.SHORT))
    ways = weightings(word, division, Lexicon({'rosa': (reading,)}), position)
    assert ways[0].lengths == (Length.LONG, Length.SHORT)
    assert ways[0].weights == (Weight.LONG, Weight.UNKNOWN)
    assert ways[0].syllables[0].onset == 'r'
    assert ways[0].syllables[0].coda == ''


def test_structure_is_pure(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """The same inputs give the same syllables, in the same order, twice."""
    word, division = _division('aestas', classical, latin, ('aes', 'tas'))
    lengths = _lengths(*(Length.LONG,) * 3)
    assert structure(word, division, lengths, position) == structure(
        word, division, lengths, position
    )

