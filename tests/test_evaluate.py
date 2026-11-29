"""The evaluation contract is fixed before anything is measured."""

from __future__ import annotations

from autoscanner.evaluate import (
    METRICS,
    ORACLE_STAGES,
    Report,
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
