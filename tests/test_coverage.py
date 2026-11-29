"""The medieval rewrite is deterministic, and coverage is measured against it honestly."""

from __future__ import annotations

from autoscanner.evaluate import (
    CoverageReport,
    measure_coverage,
    medievalise,
)
from autoscanner.model import Line, Segment, Syllable, Weight, Word
from autoscanner.orthography import KB_ROOT, load_profile
from autoscanner.syllabify import load_rules


def _line(text: str, syllables: tuple[str, ...]) -> Line:
    """Return a one-word line.

    Args:
        text: The word as printed.
        syllables: The syllable texts gold gives it.

    Returns:
        The line.
    """
    word = Word(
        text=text,
        syllables=tuple(Syllable(text=s, weight=Weight.LONG) for s in syllables),
    )
    segment = Segment(speaker='', words=(word,))
    return Line(index=0, number='1', meter='hexameter', segments=(segment,))


def _measure(lines: list[Line], medieval: bool = False) -> CoverageReport:
    """Measure coverage of the given lines with the corpus knowledge base.

    Args:
        lines: The lines to measure.
        medieval: Whether to rewrite the text first.

    Returns:
        The report.
    """
    profile = load_profile(KB_ROOT / 'orthography' / 'classical.toml')
    rules = load_rules(KB_ROOT / 'syllabify' / 'latin.toml')
    return measure_coverage(lines, profile, rules, medieval=medieval)


def test_medievalise_rewrites_what_the_scribes_rewrote() -> None:
    """The transform folds the pairs, expands digraphs to single vowels, and drops h."""
    assert medievalise('silvae') == 'silue'
    assert medievalise('quae') == 'cue'
    assert medievalise('gratia') == 'gracia'
    assert medievalise('mihi') == 'mii'
    assert medievalise('siccus') == 'sicus'


def test_coverage_counts_a_word_whose_division_is_present() -> None:
    """A word whose gold division is a candidate counts as covered and, if cheapest, top-1."""
    report = _measure([_line('silva', ('sil', 'va'))])
    assert report.words == 1
    assert report.covered == 1
    assert report.top1 == 1
    assert report.syllable_count_rate == 1.0


def test_coverage_counts_the_syllable_count_separately() -> None:
    """A gold division the lattice lacks still counts if its syllable count is available."""
    report = _measure([_line('siluae', ('si', 'lu', 'ae'))])
    assert report.words == 1
    assert report.covered == 1
    assert report.syllable_count_rate == 1.0
    assert report.syllable_count_top1_rate == 0.0
    assert report.top1 == 0


def test_a_count_that_is_available_need_not_be_cheapest() -> None:
    """The two count figures measure different things and are reported apart."""
    report = _measure([_line('gratia', ('gra', 'ti', 'a')), _line('silva', ('sil', 'va'))])
    assert report.syllable_count_rate == 1.0
    assert report.syllable_count_top1_rate == 0.5


def test_a_word_without_letters_is_reported_rather_than_dropped() -> None:
    """The punctuation-only word is a stratum of its own."""
    report = _measure([_line('...', ('...',))])
    assert report.words == 0
    assert ('no_letters', 1) in report.skipped


def test_medieval_measures_the_rewritten_text() -> None:
    """Under the medieval rewrite, a boundary that the rewrite merges is reported, not counted."""
    lines = [_line('silvae', ('sil', 'vae')), _line('aestas', ('a', 'es', 'tas'))]
    report = _measure(lines, medieval=True)
    assert report.words == 1
    assert ('rewrite_merges_boundary', 1) in report.skipped


def test_the_report_serialises() -> None:
    """The report has a JSON-ready form with its rates in it."""
    payload = _measure([_line('silva', ('sil', 'va'))]).as_dict()
    assert payload['coverage'] == 1.0
    assert payload['words'] == 1
