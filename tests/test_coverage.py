"""The medieval rewrite is deterministic, and coverage is measured against it honestly."""

from __future__ import annotations

from autoscanner.evaluate import (
    CoverageReport,
    measure_coverage,
    medievalise,
)
from autoscanner.model import Line, Segment, Syllable, Weight, Word
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile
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
    profiles = OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )
    rules = load_rules(KB_ROOT / 'syllabify' / 'latin.toml')
    return measure_coverage(lines, profiles, rules, medieval=medieval)


def test_medievalise_rewrites_what_the_scribes_rewrote() -> None:
    """The transform normalises the pairs, expands digraphs to single vowels, and drops h."""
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


def test_a_bounded_lattice_is_measured_against_what_survived() -> None:
    """A lattice cut at the bound still counts, and gold inside the 64 is a hit."""
    syllables = ('a', *('ta',) * 7)
    report = _measure([_line('atatatatatatata', syllables)])
    assert report.words == 1
    assert report.covered == 1
    assert report.top1 == 1
    assert report.bounded == 1
    assert ('truncated', 1) not in report.skipped


def test_gold_outside_the_bound_is_a_failure() -> None:
    """If the 64 cheapest divisions exclude gold, the word has failed rather than disappeared."""
    syllables = (*('at',) * 7, 'a')
    report = _measure([_line('atatatatatatata', syllables)])
    assert report.words == 1
    assert report.bounded == 1
    assert report.covered == 0
    assert report.top1 == 0
    assert report.examples


def test_the_report_serialises() -> None:
    """The report has a JSON-ready form with its rates in it."""
    payload = _measure([_line('silva', ('sil', 'va'))]).as_dict()
    assert payload['coverage'] == 1.0
    assert payload['words'] == 1
    assert payload['bounded'] == 0


def test_a_greek_word_is_measured_in_its_own_stratum() -> None:
    """A Greek word is counted, and counted as Greek rather than averaged into the headline."""
    report = _measure([_line('ἄνδρα', ('ἄν', 'δρα'))])
    assert report.words == 1
    assert report.greek.words == 1
    assert report.greek.covered == 1
    assert report.greek.top1 == 1
    assert report.latin.words == 0


def test_the_strata_add_up_to_the_whole() -> None:
    """Nothing is counted twice and nothing is lost between the two strata."""
    lines = [_line('silva', ('sil', 'va')), _line('ἄνδρα', ('ἄν', 'δρα'))]
    report = _measure(lines)
    assert report.latin.words + report.greek.words == report.words
    assert report.latin.covered + report.greek.covered == report.covered
    assert report.latin.top1 + report.greek.top1 == report.top1
    payload = report.as_dict()
    assert payload['greek']['words'] == 1
    assert payload['latin']['words'] == 1


def test_a_greek_gold_division_is_present_but_not_cheapest() -> None:
    """Greek gold closes syllables morphologically, so the cheapest reading is often not gold."""
    report = _measure([_line('ἐφέλκεται', ('ἐφ', 'έλ', 'κε', 'ται'))])
    assert report.greek.words == 1
    assert report.greek.covered == 1
    assert report.greek.top1 == 0
