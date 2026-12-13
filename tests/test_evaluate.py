"""The evaluation contract is fixed before anything is measured."""

from __future__ import annotations

from autoscanner.evaluate import (
    METRICS,
    ORACLE_STAGES,
    Report,
    _reading_length,
    _vowels_in,
    divergence,
    elidable_end,
    forgiven,
    in_headline_sample,
    in_legality_sample,
    label_of,
    measure_coverage,
    measure_quantity,
    pair_in_question,
)
from autoscanner.model import Line, LineFlag, Segment, Syllable, Weight, Word
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile
from autoscanner.quantity import Length, Lexicon, Morphology, Reading, load_position_rules
from autoscanner.syllabify import load_rules


def test_the_metric_names_are_fixed() -> None:
    """The metric names are a closed list, reported together."""
    assert 'line_strict' in METRICS
    assert 'line_legal_declared_meter' in METRICS
    assert 'meter_agreement' in METRICS
    assert 'syllable_count_accuracy' in METRICS
    assert 'unscannable_rate' in METRICS
    assert ORACLE_STAGES == ('syllabification', 'quantity', 'elision')


def test_a_report_round_trips() -> None:
    """A report serialises its metrics and its error budget."""
    report = Report(metrics={'line_strict': 0.5}, oracle={'quantity': {'line_strict': 0.9}})
    assert report.as_dict() == {
        'metrics': {'line_strict': 0.5},
        'oracle': {'quantity': {'line_strict': 0.9}},
    }


def _line(*weights: Weight, flags: tuple[LineFlag, ...] = ()) -> Line:
    """Return a one-word line whose syllables carry the given weights."""
    syllables = tuple(Syllable(text='a', weight=weight) for weight in weights)
    word = Word(text='a' * len(weights), syllables=syllables)
    return Line(
        index=0,
        number='1',
        meter='hexameter',
        segments=(Segment(speaker='', words=(word,)),),
        flags=flags,
    )


def test_a_clean_line_is_in_the_sample() -> None:
    """A line with recorded weights and no exclusion flag is scored."""
    assert in_headline_sample(_line(Weight.LONG, Weight.SHORT))


def test_uncertain_and_defective_lines_are_excluded() -> None:
    """The two flags that make a line unscannable keep it out of the headline sample."""
    assert not in_headline_sample(_line(Weight.LONG, flags=(LineFlag.INCERTUM,)))
    assert not in_headline_sample(_line(Weight.LONG, flags=(LineFlag.SOURCE_DEFECT,)))


def test_an_unquantified_syllable_excludes_the_line() -> None:
    """A syllable the gold declines to weigh takes its whole line out of the sample."""
    assert not in_headline_sample(_line(Weight.LONG, Weight.UNKNOWN))


def test_other_flags_do_not_exclude() -> None:
    """A hypermetric line is unusual, not unscannable, so it stays in."""
    assert in_headline_sample(_line(Weight.LONG, flags=(LineFlag.HYPERMETRIC,)))


def test_legality_needs_a_definition_for_the_declared_meter() -> None:
    """A line whose meter has no definition is scored strictly but not for legality."""
    defined = frozenset({'hexameter'})
    hexameter = _line(Weight.LONG)
    undefined = Line(
        index=0,
        number='1',
        meter='cr2crcol',
        segments=hexameter.segments,
    )
    assert in_legality_sample(hexameter, defined)
    assert not in_legality_sample(undefined, defined)


def test_legality_still_respects_the_headline_exclusions() -> None:
    """A line outside the headline sample is outside the legality sample too."""
    defined = frozenset({'hexameter'})
    assert not in_legality_sample(_line(Weight.UNKNOWN), defined)
    assert not in_legality_sample(_line(Weight.LONG, flags=(LineFlag.INCERTUM,)), defined)


def review(
    weights: str, marks: str, syllables: str = 'ar|ma', elision: object = None
) -> dict[str, object]:
    """Return a line's record with one word, as much of one as a divergence needs."""
    return {
        'words': [{'weights': weights, 'syllables': syllables, 'elision': elision}],
        'gold': {'words': [marks]},
    }


def test_a_line_whose_words_all_agree_is_settled() -> None:
    """Nothing to blame means nothing to name."""
    assert divergence(review('Sw', 'Sw')) == ('settled', None)


def test_a_difference_before_the_last_syllable_is_a_weight_inside_the_word() -> None:
    """A weight the word itself decides is the word's error."""
    assert divergence(review('Sww', 'SSw')) == ('weight', 0)


def test_a_difference_confined_to_the_last_syllable_is_left_to_the_line() -> None:
    """The last weight depends on the word after it, so the word is not to blame."""
    assert divergence(review('Sw', 'SS')) == ('final', 0)


def test_a_difference_in_how_many_syllables_a_word_takes_is_a_count() -> None:
    """A count that differs moves every weight after it."""
    assert divergence(review('Sww', 'SS', syllables='ar|mat')) == ('count', 0)


def test_an_elided_word_against_a_whole_one_is_an_elision() -> None:
    """One syllable more, ending where an elision may fall, is the elision's doing."""
    record = review('Sww', 'Sw', syllables='mul|t(um)', elision={'kind': 'standard'})
    assert divergence(record) == ('elision', 0)


def test_a_missing_oracle_reading_has_no_word_to_blame() -> None:
    """A line with no oracle words is unparsed rather than wrong."""
    assert divergence({'words': [{'weights': 'S'}], 'gold': {'words': []}}) == ('unparsed', None)


def pair(
    first: tuple[str, str, str], second: tuple[str, str, str]
) -> dict[str, object]:
    """Return a two-word record whose words carry the weights and divisions given."""
    return {
        'words': [
            {'weights': first[0], 'syllables': first[1], 'elision': None},
            {'weights': second[0], 'syllables': second[1], 'elision': None},
        ],
        'gold': {'words': [first[2], second[2]]},
    }


def test_a_synizesis_the_oracle_did_not_make_is_forgiven() -> None:
    """One vowel pair either way is the ear's difference, not the scanner's error."""
    assert forgiven(pair(('Sw', 'tro|ia', 'Sww'), ('S', 'ma', 'S')))


def test_a_pair_printed_with_a_role_does_not_hide_the_vowel() -> None:
    """A record spells a consonantal `i` or `u` `j` or `v`, and the pair reads as a vowel pair."""
    assert forgiven(pair(('Sw', 'tro|ja', 'Sww'), ('S', 'ma', 'S')))


def test_a_diphthong_the_language_insists_on_is_not_forgiven() -> None:
    """`ae` is one syllable, so dividing it is an error rather than a variant."""
    assert not forgiven(pair(('Sw', 'si|lae', 'Sww'), ('S', 'ma', 'S')))


def test_a_line_with_two_such_variants_is_not_forgiven() -> None:
    """Forgiving one pair per line keeps the concession from becoming a habit."""
    record = pair(('Sw', 'tro|ia', 'Sww'), ('Sw', 'tro|ia', 'Sww'))
    assert not forgiven(record)


def test_a_line_one_syllable_longer_at_its_end_is_a_notation_not_a_scansion() -> None:
    """A hypermetric verse hands its last syllable on, so no word is wrong."""
    assert forgiven(review('Sw', 'Sww'))


def test_a_word_with_no_weights_is_unparsed() -> None:
    """A word the scanner could not weigh is unparsed rather than wrong."""
    assert divergence(review('', 'Sw')) == ('unparsed', 0)


def test_a_missing_word_whose_last_syllable_is_elidable_is_an_elision() -> None:
    """A word one syllable more, ending in a vowel, may be the oracle's elision."""
    record = review('Sww', 'Sw', syllables='mul|tum', elision=None)
    assert divergence(record) == ('elision', 0)


def test_a_word_that_does_not_cover_the_pair_is_not_a_pair() -> None:
    """A difference that is not one syllable on vowels has no pair to name."""
    assert pair_in_question('ar', 3, 1) is None
    assert pair_in_question('ar|ma', 3, 2) is None


def test_an_empty_word_is_not_elidable() -> None:
    """A word with no syllables cannot end in a vowel."""
    assert not elidable_end({'syllables': ''})


def test_a_kind_with_no_label_is_its_own_name() -> None:
    """A divergence the table does not name is reported by its key."""
    assert label_of('unknown') == 'unknown'


def test_vowels_in_a_syllable_skip_the_u_of_qu() -> None:
    """The `u` of `qu` is part of the onset, not a vowel slot."""
    assert _vowels_in('quae') == [2, 3]


def test_a_reading_with_the_wrong_number_of_lengths_is_unknown() -> None:
    """A reading that does not cover the vowel states nothing."""
    reading = Reading(lemma='test', pos='noun', tags=(), lengths=(Length.LONG,))
    assert _reading_length(reading, 2, 0) is Length.UNKNOWN


def test_a_word_with_no_oracle_words_is_not_forgiven() -> None:
    """A line with no oracle words has nothing to forgive."""
    assert not forgiven({'words': [{'weights': 'S'}], 'gold': {'words': []}})


def test_a_word_with_no_syllables_is_not_a_pair() -> None:
    """A difference on a word with no syllables has no vowels to name."""
    assert pair_in_question('', 2, 1) is None


def _profiles() -> OrthographyProfiles:
    """Return the two profiles a document is read through."""
    return OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )


def test_coverage_counts_an_empty_syllable() -> None:
    """A gold syllable with no letters is a stratum of its own, not a miss."""
    syllable = Syllable(text='', weight=Weight.LONG)
    word = Word(text='a', syllables=(syllable,))
    line = Line(
        index=0,
        number='1',
        meter='hexameter',
        segments=(Segment(speaker='', words=(word,)),),
    )
    report = measure_coverage([line], _profiles(), load_rules(KB_ROOT / 'syllabify' / 'latin.toml'))
    assert report.covered == 0
    assert report.words == 0


def test_quantity_skips_a_line_outside_the_sample() -> None:
    """A line the headline sample excludes is not measured."""
    line = _line(Weight.UNKNOWN)
    report = measure_quantity(
        [line],
        _profiles(),
        Lexicon.empty(),
        load_position_rules(KB_ROOT / 'quantity' / 'position.toml'),
    )
    assert report.words == 0


def test_quantity_measures_a_line_and_a_derived_reading() -> None:
    """A line's determinable vowel is counted, and a derived reading speaks for it."""
    word = Word(
        text='aa',
        syllables=(Syllable(text='a', weight=Weight.SHORT), Syllable(text='a', weight=Weight.LONG)),
    )
    line = Line(
        index=0,
        number='1',
        meter='hexameter',
        segments=(Segment(speaker='', words=(word,)),),
    )
    morphology = Morphology({'aa': (Reading('aa', 'noun', (), (Length.SHORT, Length.LONG)),)})
    report = measure_quantity(
        [line],
        _profiles(),
        Lexicon.empty(),
        load_position_rules(KB_ROOT / 'quantity' / 'position.toml'),
        morphology=morphology,
    )
    assert report.determinable == 1
    assert report.derived_correct == 1


def test_a_derived_reading_that_disagrees_is_wrong() -> None:
    """A derived reading whose only length is the other one is wrong."""
    word = Word(
        text='aa',
        syllables=(Syllable(text='a', weight=Weight.SHORT), Syllable(text='a', weight=Weight.LONG)),
    )
    line = Line(
        index=0,
        number='1',
        meter='hexameter',
        segments=(Segment(speaker='', words=(word,)),),
    )
    morphology = Morphology({'aa': (Reading('aa', 'noun', (), (Length.LONG, Length.LONG)),)})
    report = measure_quantity(
        [line],
        _profiles(),
        Lexicon.empty(),
        load_position_rules(KB_ROOT / 'quantity' / 'position.toml'),
        morphology=morphology,
    )
    assert report.derived_wrong == 1


def test_a_derived_reading_that_states_both_lengths_is_divided() -> None:
    """A derived reading whose own lengths disagree is counted as divided."""
    word = Word(
        text='aa',
        syllables=(Syllable(text='a', weight=Weight.SHORT), Syllable(text='a', weight=Weight.LONG)),
    )
    line = Line(
        index=0,
        number='1',
        meter='hexameter',
        segments=(Segment(speaker='', words=(word,)),),
    )
    morphology = Morphology(
        {
            'aa': (
                Reading('aa', 'noun', (), (Length.SHORT, Length.LONG)),
                Reading('aa', 'verb', (), (Length.LONG, Length.LONG)),
            )
        }
    )
    report = measure_quantity(
        [line],
        _profiles(),
        Lexicon.empty(),
        load_position_rules(KB_ROOT / 'quantity' / 'position.toml'),
        morphology=morphology,
    )
    assert report.derived_divided == 1


def test_quantity_skips_an_unknown_weight() -> None:
    """A syllable gold does not weigh is not evidence about its vowel."""
    word = Word(
        text='aa',
        syllables=(
            Syllable(text='a', weight=Weight.UNKNOWN),
            Syllable(text='a', weight=Weight.LONG),
        ),
    )
    line = Line(
        index=0,
        number='1',
        meter='hexameter',
        segments=(Segment(speaker='', words=(word,)),),
    )
    report = measure_quantity(
        [line],
        _profiles(),
        Lexicon.empty(),
        load_position_rules(KB_ROOT / 'quantity' / 'position.toml'),
    )
    assert report.determinable == 0


def test_quantity_skips_a_final_syllable_before_a_closed_onset() -> None:
    """A syllable whose neighbour opens with two consonants is heavy by position."""
    word = Word(
        text='ast',
        syllables=(
            Syllable(text='a', weight=Weight.SHORT),
            Syllable(text='st', weight=Weight.LONG),
        ),
    )
    line = Line(
        index=0,
        number='1',
        meter='hexameter',
        segments=(Segment(speaker='', words=(word,)),),
    )
    report = measure_quantity(
        [line],
        _profiles(),
        Lexicon.empty(),
        load_position_rules(KB_ROOT / 'quantity' / 'position.toml'),
    )
    assert report.determinable == 0


def test_quantity_skips_a_syllable_with_no_vowel() -> None:
    """A syllable with no vowel has nothing to measure."""
    syllable = Syllable(text='', weight=Weight.SHORT)
    word = Word(text='', syllables=(syllable,))
    line = Line(
        index=0,
        number='1',
        meter='hexameter',
        segments=(Segment(speaker='', words=(word,)),),
    )
    report = measure_quantity(
        [line],
        _profiles(),
        Lexicon.empty(),
        load_position_rules(KB_ROOT / 'quantity' / 'position.toml'),
    )
    assert report.words == 1
