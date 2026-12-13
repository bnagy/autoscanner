"""The evaluation contract is fixed before anything is measured."""

from __future__ import annotations

from autoscanner.evaluate import (
    METRICS,
    ORACLE_STAGES,
    Report,
    divergence,
    forgiven,
    in_headline_sample,
    in_legality_sample,
)
from autoscanner.model import Line, LineFlag, Segment, Syllable, Weight, Word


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
