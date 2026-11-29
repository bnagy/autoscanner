"""The evaluation contract is fixed before anything is measured."""

from __future__ import annotations

from autoscanner.evaluate import METRICS, ORACLE_STAGES, Report


def test_the_metric_names_are_fixed() -> None:
    """The metric names are a closed list, reported together."""
    assert 'line_exact' in METRICS
    assert 'unscannable_rate' in METRICS
    assert ORACLE_STAGES == ('syllabification', 'quantity', 'elision')


def test_a_report_round_trips() -> None:
    """A report serialises its metrics and its error budget."""
    report = Report(metrics={'line_exact': 0.5}, oracle={'quantity': {'line_exact': 0.9}})
    assert report.as_dict() == {
        'metrics': {'line_exact': 0.5},
        'oracle': {'quantity': {'line_exact': 0.9}},
    }
