"""Vowel length and syllable weight, and the evidence that licenses each."""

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
    UNKNOWN_COST,
    Length,
    Lexicon,
    Morphology,
    Nucleus,
    NucleusKind,
    PositionRules,
    Reading,
    load_position_rules,
    weight_options,
    weightings,
)
from autoscanner.syllabify import Division, SyllableRules, divisions, load_rules, syllables

CLASSICAL = KB_ROOT / 'orthography' / 'classical.toml'
GREEK = KB_ROOT / 'orthography' / 'greek.toml'
LATIN = KB_ROOT / 'syllabify' / 'latin.toml'
POSITION = KB_ROOT / 'quantity' / 'position.toml'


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
def greek() -> OrthographyProfile:
    """Return the Greek profile.

    Returns:
        The profile Greek script is read through.
    """
    return load_profile(GREEK)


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


def _reading(*lengths: Length, lemma: str = 'test', pos: str = 'noun') -> Reading:
    """Return a lexicon reading over the given lengths.

    Args:
        *lengths: One length per vowel of the word.
        lemma: The lemma the reading belongs to.
        pos: Its part of speech.

    Returns:
        The reading.
    """
    return Reading(lemma=lemma, pos=pos, tags=(), lengths=lengths)


def test_the_committed_rules_carry_their_citations(position: PositionRules) -> None:
    """Every lengthening names its page, and the position table explains itself."""
    assert position.lengthenings
    assert all(entry.evidence for entry in position.lengthenings)
    assert position.evidence['position']


@pytest.mark.parametrize(
    ('letters', 'expected'),
    [
        ('ans', Length.LONG),
        ('anf', Length.LONG),
        ('ancta', Length.LONG),
        ('anxius', Length.LONG),
        ('axis', Length.LONG),
        ('ipse', Length.LONG),
        ('ascius', Length.LONG),
        ('agnus', Length.LONG),
        ('arma', Length.LONG),
        ('am', Length.LONG),
        ('aper', None),
    ],
)
def test_each_class_of_allen_lengthens_its_vowel(
    letters: str, expected: Length | None, position: PositionRules
) -> None:
    """A vowel before ns, nf, nct, nx, x, ps, sc, gn, r plus consonant or final m is long."""
    found = position.class_length(letters, 0)
    assert (found[0] if found else None) == expected


def test_the_closing_count_follows_the_letters(position: PositionRules) -> None:
    """`h` adds nothing, `x` and `z` add two, `qu` and `gu` one, and a cluster adds its letters."""
    assert position.closing('h') == 0
    assert position.closing('x') == 2
    assert position.closing('z') == 2
    assert position.closing('qu') == 1
    assert position.closing('st') == 2


def test_the_opening_count_follows_the_letters_written(position: PositionRules) -> None:
    """A letter opening the next word counts once, however many sounds it stands for.

    The corpus divides `Za|cyn|thos` and weighs the syllable before a word-initial `z` heavy in no
    token of the twelve it attests, where the two written consonants of `st` weigh it heavy in ten
    of twenty-five.
    """
    assert position.opening('h') == 0
    assert position.opening('z') == 1
    assert position.opening('x') == 1
    assert position.opening('s') == 1
    assert position.opening('st') == 2
    assert position.opening('str') == 3
    assert position.opening('qu') == 1
    assert position.opening('ph') == 1
    assert position.opening('thr') == 2


def test_a_doubled_letter_reaches_no_further_back_than_a_single_one(
    position: PositionRules,
) -> None:
    """`nemorōsa Zacanthos` leaves `sa` light, and `ax|is` is heavy on the coda alone.

    A letter's standing for two sounds is a fact about the syllable it closes and the one it heads,
    never about the syllable before the one it opens: the `z` of `Zacynthos` opens a syllable once
    and leaves the `a` before it light, which is what the corpus does in all twelve tokens it
    attests where that vowel is short, while the `sp` of `spēs` is two written consonants and the
    corpus weighs the syllable before it heavy in ten of twenty-five. A word-final consonant still
    closes the syllable with either, since `n` and the `z` after it are two consonants between them.
    """
    short = Nucleus(
        letters='a',
        places=(0,),
        ordinals=(0,),
        kind=NucleusKind.VOWEL,
        length=Length.SHORT,
        evidence='',
    )
    assert [weight for weight, _, _ in weight_options(short, '', 'z', False, position)] == [
        Weight.SHORT
    ]
    assert [weight for weight, _, _ in weight_options(short, '', 'x', False, position)] == [
        Weight.SHORT
    ]
    assert [weight for weight, _, _ in weight_options(short, '', 'st', False, position)] == [
        Weight.LONG
    ]
    assert [weight for weight, _, _ in weight_options(short, 'n', 'z', False, position)] == [
        Weight.LONG
    ]
    assert [weight for weight, _, _ in weight_options(short, 'x', '', False, position)] == [
        Weight.LONG
    ]
    for onset in ('z', 'x', 'st', 'sp', 'sc', 'str', 'pr'):
        assert [
            weight
            for weight, _, _ in weight_options(short, '', onset, False, position, True)
        ] == [Weight.SHORT], onset
    assert [
        weight for weight, _, _ in weight_options(short, 'n', 'str', False, position, True)
    ] == [Weight.LONG]
    assert [weight for weight, _, _ in weight_options(short, 'n', '', False, position, True)] == [
        Weight.SHORT
    ]


def test_a_closed_syllable_is_heavy_on_any_vowel(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """`ax|is` is heavy because of the `x`, and the last syllable is left for the lattice."""
    word, division = _division('axis', classical, latin, ('ax', 'is'))
    found = weightings(word, division, Lexicon.empty(), position)
    assert found
    assert found[0].weights[0] is Weight.LONG
    assert found[0].weights[1] is Weight.UNKNOWN
    assert 'closed' in found[0].rules


def test_a_lone_coda_consonant_before_h_is_not_position(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """`ad|hūc` leaves `a` short: one coda consonant with nothing after it is not position."""
    lexicon = Lexicon({'adhuc': (_reading(Length.SHORT, Length.LONG),)})
    word, division = _division('adhūc', classical, latin, ('ad', 'huc'))
    found = weightings(word, division, lexicon, position)
    assert found[0].weights[0] is Weight.SHORT
    assert 'closed' not in found[0].rules


def test_a_long_vowel_makes_an_open_syllable_heavy(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """A printed macron is evidence of length, so `rō|sa` is heavy without a coda."""
    word, division = _division('rōsa', classical, latin, ('ro', 'sa'))
    found = weightings(word, division, Lexicon.empty(), position)
    assert found[0].lengths[0] is Length.LONG
    assert found[0].weights[0] is Weight.LONG
    assert 'macron' in found[0].rules


def test_an_unknown_vowel_offers_both_weights(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """Without evidence the vowel is unknown, and both readings reach the lattice at a cost."""
    word, division = _division('rosa', classical, latin, ('ro', 'sa'))
    found = weightings(word, division, Lexicon.empty(), position)
    assert {weight.weights[0] for weight in found} == {Weight.LONG, Weight.SHORT}
    assert all(weight.cost >= UNKNOWN_COST for weight in found)


def test_the_lexicon_outranks_a_printed_macron(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """A reading costs less than a macron, and the disagreement keeps both candidates."""
    word, division = _division('rōsa', classical, latin, ('ro', 'sa'))
    lexicon = Lexicon({'rosa': (_reading(Length.SHORT, Length.SHORT),)})
    found = weightings(word, division, lexicon, position)
    assert found[0].lengths[0] is Length.SHORT
    assert found[0].cost == 0
    assert any(weight.lengths[0] is Length.LONG for weight in found)


def test_the_division_decides_the_weight_of_patris(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """`pat|ris` is heavy and `pa|tris` light on the same short vowel."""
    lexicon = Lexicon({'patris': (_reading(Length.SHORT, Length.SHORT),)})
    heavy_word, heavy = _division('patris', classical, latin, ('pat', 'ris'))
    light_word, light = _division('patris', classical, latin, ('pa', 'tris'))
    heavy_found = weightings(heavy_word, heavy, lexicon, position)
    light_found = weightings(light_word, light, lexicon, position)
    assert heavy_found[0].lengths[0] is Length.SHORT
    assert heavy_found[0].weights[0] is Weight.LONG
    assert light_found[0].lengths[0] is Length.SHORT
    assert light_found[0].weights[0] is Weight.SHORT
    assert heavy_found[0].cost == light_found[0].cost == 0


def test_a_reading_that_does_not_fit_the_word_is_ignored(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """A reading with the wrong number of vowels licenses nothing."""
    word, division = _division('rosa', classical, latin, ('ro', 'sa'))
    lexicon = Lexicon({'rosa': (_reading(Length.SHORT),)})
    found = weightings(word, division, lexicon, position)
    assert all('test:noun' not in weight.rules for weight in found)


def test_the_last_syllable_is_never_weighted(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """Its weight depends on the next word, and the lattice settles it."""
    word, division = _division('rosa', classical, latin, ('ro', 'sa'))
    for weighting in weightings(word, division, Lexicon.empty(), position):
        assert weighting.weights[-1] is Weight.UNKNOWN


def test_every_weighting_names_what_justified_it(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """Cost is a ranking, and each weighting carries the rules that produced it."""
    word, division = _division('rosa', classical, latin, ('ro', 'sa'))
    found = weightings(word, division, Lexicon.empty(), position)
    assert all(weight.rules for weight in found)
    assert [weight.cost for weight in found] == sorted(weight.cost for weight in found)


def test_a_greek_long_vowel_comes_from_the_script(
    greek: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """η is long whatever the word, and υ is dichronous, so the two lengths differ."""  # noqa: RUF002
    word, division = _division('ψυχή', greek, latin, ('psu', 'che'))
    found = weightings(word, division, Lexicon.empty(), position)
    assert found[0].lengths == (Length.UNKNOWN, Length.LONG)
    assert 'greek-letter' in found[0].rules


def test_a_printed_v_occupies_a_slot_the_division_resolves(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """`silva` and `silua` divide alike, and a reading states a length for every slot.

    The `v` of `silva` is a slot in the normalised word, because a reading cannot know how the
    text spelled it; the division resolves that slot as a consonant, so it is not a nucleus.
    """
    word, division = _division('silva', classical, latin, ('sil', 'ua'))
    lexicon = Lexicon({'silua': (_reading(Length.SHORT, Length.UNKNOWN, Length.SHORT),)})
    found = weightings(word, division, lexicon, position)
    assert found[0].rules[0] == 'test:noun'
    assert found[0].syllables[1].onset == 'u'
    assert found[0].syllables[1].nucleus.letters == 'a'


def test_wiktionary_outranks_lewis_and_short(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """A disagreement is settled by rank: the form index outranks the dictionary."""
    word, division = _division('rosa', classical, latin, ('ro', 'sa'))
    lexicon = Lexicon(
        {
            'rosa': (
                Reading(
                    lemma='rosa',
                    pos='noun',
                    tags=(),
                    lengths=(Length.LONG, Length.SHORT),
                    source='lewis-short',
                ),
                Reading(
                    lemma='rosa',
                    pos='noun',
                    tags=(),
                    lengths=(Length.SHORT, Length.SHORT),
                    source='wiktionary',
                ),
            )
        }
    )
    found = weightings(word, division, lexicon, position)
    assert found[0].lengths[0] is Length.SHORT
    assert found[0].cost == 0
    assert any(weight.lengths[0] is Length.LONG for weight in found)


def test_a_morphology_can_license_a_reading(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """A derived reading ranks behind the lexicon and ahead of the rules."""
    word, division = _division('rosa', classical, latin, ('ro', 'sa'))
    morphology = Morphology({'rosa': (_reading(Length.SHORT, Length.SHORT),)})
    found = weightings(word, division, Lexicon.empty(), position, morphology)
    assert found[0].lengths[0] is Length.SHORT

