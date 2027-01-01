"""Vowel length and syllable weight, and the evidence that licenses each."""

from __future__ import annotations

from pathlib import Path

import pytest

from autoscanner import prices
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
    QuantityError,
    Reading,
    WeightReading,
    load_position_rules,
    rank_of,
    structure,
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
        ('axis', None),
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
    """A vowel before ns, nf, nct, nx, ps, sc, gn, r plus consonant or final m is long.

    `x` makes position by closing the syllable, not a vowel class of its own.
    """
    found = position.class_length(letters, 0)
    assert (found[0] if found else None) == expected


def test_the_closing_count_follows_the_letters(position: PositionRules) -> None:
    """`h` adds nothing, `x` and `z` and doubled `i` two, `qu`/`gu` one, a cluster its letters."""
    assert position.closing('h') == 0
    assert position.closing('x') == 2
    assert position.closing('z') == 2
    assert position.closing('i') == 2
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
    assert position.opening('x') == 2
    assert position.opening('s') == 1
    assert position.opening('st') == 2
    assert position.opening('str') == 3
    assert position.opening('qu') == 1
    assert position.opening('ph') == 1
    assert position.opening('thr') == 2


def test_a_doubled_letter_reaches_no_further_back_than_a_single_one(
    position: PositionRules,
) -> None:
    """`nemorōsa Zacanthos` leaves `sa` light, and `x` makes the syllable before it heavy.

    A word-initial `z` opens a syllable once and leaves the `a` before it light, which is what the
    corpus does in all twelve tokens it attests where that vowel is short. `x` stands for k in the
    coda and s in the onset of the next syllable, and medial `z` is pronounced double; both weigh
    the syllable before them heavy in the coda, and an `x` in a following onset would count two;
    orthography never offers either a medial onset. The `sp` of `spēs` is two written consonants and
    the corpus weighs the syllable before it heavy in ten of twenty-five. A word-final consonant
    still closes the syllable with either, since `n` and the `z` after it are two consonants between
    them.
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
        Weight.LONG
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
    assert [weight for weight, _, _ in weight_options(short, 'z', '', False, position)] == [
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
    """`ax|is` is heavy because of the coda `x`, and the last syllable is left for the lattice."""
    word, division = _division('axis', classical, latin, ('ax', 'is'))
    found = weightings(word, division, Lexicon.empty(), position)
    assert found
    assert found[0].weights[0] is Weight.LONG
    assert found[0].weights[1] is Weight.UNKNOWN
    assert 'closed' in found[0].rules


def test_the_intervocalic_i_closes_the_syllable_before_it(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """`hujus` is `huj|us` with `hu` heavy by the double consonant, as Aeneid 1.733 has it.

    The written `i` stands for two consonants (Allen, pp. 38-39), so the coda `j` weighs the
    syllable before it heavy. The `u` of the labiovelar `ngu` is a consonant of the onset, so the
    `i` of `pinguia` is its nucleus and the syllable stays light.
    """
    word, division = _division('hujus', classical, latin, ('hui', 'us'))
    found = weightings(word, division, Lexicon.empty(), position)
    assert found[0].weights[0] is Weight.LONG
    assert 'closed' in found[0].rules
    gu_word, gu_division = _division('pinguia', classical, latin, ('pin', 'gui', 'a'))
    lexicon = Lexicon(
        {'pinguia': (_reading(Length.SHORT, Length.SHORT, Length.SHORT, Length.SHORT),)}
    )
    gu_found = weightings(gu_word, gu_division, lexicon, position)
    assert gu_found[0].weights == (Weight.LONG, Weight.SHORT, Weight.UNKNOWN)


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


def test_a_stem_fallback_keeps_the_stem_and_leaves_the_ending_open(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """A known stem survives when the whole lexical ending cannot fill the line."""
    word, division = _division('nereium', classical, latin, ('ne', 're', 'i', 'um'))
    lexicon = Lexicon(
        {'nereium': (_reading(Length.LONG, Length.LONG, Length.SHORT, Length.SHORT,
                              lemma='Nereius', pos='adj'),)}
    )
    found = weightings(
        word, division, lexicon, position, stems={'nereius|adj': 'nerei'}
    )
    stemmed = [weight for weight in found if 'stem:Nereius:adj' in weight.rules]
    assert stemmed
    assert stemmed[0].lengths[:3] == (Length.LONG, Length.LONG, Length.SHORT)
    assert any(
        weight.weights[:3] == (Weight.LONG, Weight.LONG, Weight.SHORT) for weight in stemmed
    )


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


def test_collatinus_ranks_behind_the_bundled_sources() -> None:
    """The live weight source pays three, behind Wiktionary and Lewis & Short."""
    reading = WeightReading(
        lemma='rosa',
        pos='noun',
        tags=(),
        weights=(Weight.SHORT, Weight.SHORT),
        source='collatinus',
    )
    assert rank_of(reading) == 3


def test_a_morphology_can_license_a_reading(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """A derived reading ranks behind the lexicon and ahead of the rules."""
    word, division = _division('rosa', classical, latin, ('ro', 'sa'))
    morphology = Morphology({'rosa': (_reading(Length.SHORT, Length.SHORT),)})
    found = weightings(word, division, Lexicon.empty(), position, morphology)
    assert found[0].lengths[0] is Length.SHORT


def test_an_empty_morphology_holds_nothing() -> None:
    """`Morphology.empty` is the empty table."""
    assert Morphology.empty().entries == {}


def test_a_morphology_without_a_key_is_refused(tmp_path: Path) -> None:
    """A morphology record with no key is an error."""
    path = tmp_path / 'morphology.jsonl'
    path.write_text('{"readings": []}\n', encoding='utf-8')
    with pytest.raises(QuantityError, match='has no key'):
        Morphology.load(path)


def test_a_morphology_without_readings_is_refused(tmp_path: Path) -> None:
    """A morphology record with no readings is an error."""
    path = tmp_path / 'morphology.jsonl'
    path.write_text('{"key": "pater", "readings": []}\n', encoding='utf-8')
    with pytest.raises(QuantityError, match='holds no readings'):
        Morphology.load(path)


def test_a_lexicon_without_a_key_is_refused(tmp_path: Path) -> None:
    """A lexicon record with no key is an error."""
    path = tmp_path / 'lexicon.jsonl'
    path.write_text('{"readings": []}\n', encoding='utf-8')
    with pytest.raises(QuantityError, match='has no key'):
        Lexicon.load(path)


def test_a_lexicon_without_readings_is_refused(tmp_path: Path) -> None:
    """A lexicon record with no readings is an error."""
    path = tmp_path / 'lexicon.jsonl'
    path.write_text('{"key": "pater", "readings": []}\n', encoding='utf-8')
    with pytest.raises(QuantityError, match='holds no readings'):
        Lexicon.load(path)


def test_a_position_file_without_a_table_is_refused(tmp_path: Path) -> None:
    """A position file with no `[position]` table is refused."""
    path = tmp_path / 'position.toml'
    path.write_text('[lengthening]\n', encoding='utf-8')
    with pytest.raises(QuantityError, match=r'has no .position. table'):
        load_position_rules(path)


def test_a_position_table_without_an_integer_is_refused(tmp_path: Path) -> None:
    """A position table missing a count is refused."""
    path = tmp_path / 'position.toml'
    path.write_text('[position]\nsource = "x"\n', encoding='utf-8')
    with pytest.raises(QuantityError, match=r'has no .x_counts_as.'):
        load_position_rules(path)


def test_a_position_table_with_a_non_integer_is_refused(tmp_path: Path) -> None:
    """A position table whose count is a string is refused."""
    path = tmp_path / 'position.toml'
    path.write_text('[position]\nsource = "x"\nx_counts_as = "two"\n', encoding='utf-8')
    with pytest.raises(QuantityError, match='non-integer'):
        load_position_rules(path)


def test_a_lengthening_without_a_field_is_refused(tmp_path: Path) -> None:
    """A lengthening entry with no `before` field is refused."""
    path = tmp_path / 'position.toml'
    path.write_text(
        '[position]\nsource = "x"\n\n[[lengthening]]\nlength = "long"\nsource = "y"\n',
        encoding='utf-8',
    )
    with pytest.raises(QuantityError, match=r'a lengthening has no .before.'):
        load_position_rules(path)


def test_a_structure_with_roles_of_the_wrong_length_is_empty(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """A division whose roles do not cover the word cannot become syllables."""
    word = normalise('rosa', classical)
    lattice = divisions(word, classical, latin)
    broken = Division(cuts=(2,), roles=(), cost=0, rules=())
    assert structure(lattice.word, broken, (), position) == ()


def test_a_structure_with_no_vowel_is_empty(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """A word with no vowel letter has no syllable to build."""
    word = normalise('st', classical)
    roles = ('consonant', 'consonant')
    broken = Division(cuts=(), roles=roles, cost=0, rules=())
    assert structure(word, broken, (), position) == ()


def test_a_syllable_with_three_vowels_is_not_a_syllable(
    classical: OrthographyProfile, position: PositionRules
) -> None:
    """A span holding three vowel letters cannot be one syllable's nucleus."""
    word = normalise('aei', classical)
    roles = ('vowel', 'vowel', 'vowel')
    broken = Division(cuts=(), roles=roles, cost=0, rules=())
    assert structure(word, broken, (), position) == ()


def test_a_greek_short_vowel_is_short(
    greek: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """A Greek short vowel is short by its script."""
    word, division = _division('θεός', greek, latin, ('the', 'os'))
    found = weightings(word, division, Lexicon.empty(), position)
    assert found[0].lengths[0] is Length.SHORT


def test_a_joined_pair_is_never_light(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """A two-vowel nucleus is heavy whatever the pair's spelling or corpus weight."""
    word, division = _division('caelum', classical, latin, ('cae', 'lum'))
    found = weightings(word, division, Lexicon.empty(), position)
    assert {weighting.weights[0] for weighting in found} == {Weight.LONG}


def test_a_join_the_corpus_has_not_weighed_keeps_the_diphthong(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """With no weighed token there is no charge to pay, so only the heavy reading stands."""
    word, division = _division('caelum', classical, latin, ('cae', 'lum'))
    found = weightings(word, division, Lexicon.empty(), position)
    assert {weighting.weights[0] for weighting in found} == {Weight.LONG}


def test_a_long_vowel_before_muta_cum_liquida_is_long(position: PositionRules) -> None:
    """A long vowel is heavy before a stop plus liquid without a choice."""
    nucleus = Nucleus(
        letters='a',
        places=(0,),
        ordinals=(0,),
        kind=NucleusKind.VOWEL,
        length=Length.LONG,
        evidence='',
    )
    assert weight_options(nucleus, '', 'tr', False, position) == ((Weight.LONG, 0, 'long-vowel'),)


def test_a_short_vowel_before_gl_is_heavy_by_position(position: PositionRules) -> None:
    """`gl` is excluded from the stop-plus-liquid choice, so it makes position only."""
    nucleus = Nucleus(
        letters='e',
        places=(0,),
        ordinals=(0,),
        kind=NucleusKind.VOWEL,
        length=Length.SHORT,
        evidence='',
    )
    assert weight_options(nucleus, '', 'gl', False, position) == (
        (Weight.LONG, 0, 'position'),
    )


def test_a_short_vowel_before_a_licensed_stop_plus_nasal_pays_the_additive_price(
    position: PositionRules, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A stop plus nasal onset offers a light reading at the configured price."""
    monkeypatch.setattr(prices, 'STOP_NASAL_COST', 7)
    nucleus = Nucleus(
        letters='y',
        places=(0,),
        ordinals=(0,),
        kind=NucleusKind.VOWEL,
        length=Length.SHORT,
        evidence='',
    )
    assert weight_options(nucleus, '', 'cn', False, position) == (
        (Weight.LONG, 0, 'position'),
        (Weight.SHORT, 7, 'stop-plus-nasal'),
    )


def test_an_unlicensed_stop_plus_nasal_cluster_makes_position_only(
    position: PositionRules, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A stop plus nasal pair outside the table gets no light reading."""
    monkeypatch.setattr(prices, 'STOP_NASAL_COST', 0)
    nucleus = Nucleus(
        letters='a',
        places=(0,),
        ordinals=(0,),
        kind=NucleusKind.VOWEL,
        length=Length.SHORT,
        evidence='',
    )
    assert weight_options(nucleus, '', 'pn', False, position) == (
        (Weight.LONG, 0, 'position'),
    )


def test_a_position_with_a_continuant_is_soft_when_a_shape_pays_for_it(
    position: PositionRules,
) -> None:
    """A strict shape may read through a continuant position at its own charge."""
    short = Nucleus(
        letters='a',
        places=(0,),
        ordinals=(0,),
        kind=NucleusKind.VOWEL,
        length=Length.SHORT,
        evidence='',
    )
    hard = weight_options(short, 'p', 't', False, position)
    assert hard == ((Weight.LONG, 0, 'closed'),)
    assert weight_options(short, 'p', 't', False, position, soft_position=16) == hard
    soft = weight_options(short, 's', 'sup', False, position, soft_position=16)
    assert soft == ((Weight.LONG, 0, 'closed'), (Weight.SHORT, 16, 'soft-position'))


def test_a_word_with_no_vowel_has_no_weighting(
    classical: OrthographyProfile, position: PositionRules
) -> None:
    """A word with no vowel letter has no weighting."""
    word = normalise('st', classical)
    roles = ('consonant', 'consonant')
    broken = Division(cuts=(), roles=roles, cost=0, rules=())
    assert weightings(word, broken, Lexicon.empty(), position) == ()


def test_a_reading_with_the_consonants_slot_is_shifted(
    classical: OrthographyProfile, latin: SyllableRules, position: PositionRules
) -> None:
    """A reading that states the opening consonant's slot is shifted past it."""
    word, division = _division('iam', classical, latin, ('iam',))
    lexicon = Lexicon({'iam': (_reading(Length.UNKNOWN, Length.SHORT),)})
    found = weightings(word, division, lexicon, position, consonants=frozenset({0}))
    assert found

