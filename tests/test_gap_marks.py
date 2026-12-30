"""A review's verdicts survive a run, and what a later gap report leaves out."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

from gap_marks import (  # type: ignore[import-not-found]
    GOLD,
    GRAMMAR,
    UNSCANNABLE,
    WONTFIX,
    Marks,
    line_key,
)


def test_a_line_is_keyed_by_its_citation() -> None:
    """A line keeps one key whatever scan it appears in."""
    assert line_key('Catullus', 'Poems', '64', '49') == 'Catullus/Carmina 64.49'
    assert line_key('Horace', 'Epodes', '7', '1') == 'Horace/Epodes 7.1'


def test_a_mark_round_trips(tmp_path: Path) -> None:
    """A verdict is written, read back and cleared."""
    path = tmp_path / 'scan.marks.json'
    marks = Marks.load(path)
    assert marks.get('Epodes.7') is None
    marks.set('Epodes.7', GRAMMAR)
    assert Marks.load(path).get('Epodes.7') == GRAMMAR
    marks.set('Epodes.7', None)
    assert Marks.load(path).get('Epodes.7') is None


def test_an_unknown_mark_is_refused(tmp_path: Path) -> None:
    """The file holds only the verdicts the review knows."""
    marks = Marks.load(tmp_path / 'scan.marks.json')
    with pytest.raises(ValueError, match='unknown mark'):
        marks.set('Epodes.7', 'maybe')


def test_a_gold_error_is_left_out_of_every_report(tmp_path: Path) -> None:
    """The gold is wrong whatever the report is asked."""
    marks = Marks.load(tmp_path / 'scan.marks.json')
    marks.set('Epodes.7', GOLD)
    assert marks.excluded('Epodes.7')
    assert marks.excluded('Epodes.7', grammar=True)


def test_a_grammar_only_line_is_left_out_unless_the_grammar_is_checked(tmp_path: Path) -> None:
    """The grammar check is the run that reads those lines again."""
    marks = Marks.load(tmp_path / 'scan.marks.json')
    marks.set('Epodes.7', GRAMMAR)
    assert marks.excluded('Epodes.7')
    assert not marks.excluded('Epodes.7', grammar=True)
    assert not marks.excluded('Epodes.8')


def test_an_unscannable_line_is_kept_out_of_reports(tmp_path: Path) -> None:
    """A line whose text has no legal scansion is not a gap for a later report to show."""
    marks = Marks.load(tmp_path / 'scan.marks.json')
    marks.set('Epodes.7', UNSCANNABLE)
    assert Marks.load(tmp_path / 'scan.marks.json').get('Epodes.7') == UNSCANNABLE
    assert marks.excluded('Epodes.7')
    assert marks.excluded('Epodes.7', grammar=True)


def test_a_wontfix_line_is_kept_until_it_is_fixed(tmp_path: Path) -> None:
    """A line marked WONTFIX is accepted as residual work, so no report leaves it out."""
    marks = Marks.load(tmp_path / 'scan.marks.json')
    marks.set('Epodes.7', WONTFIX)
    assert Marks.load(tmp_path / 'scan.marks.json').get('Epodes.7') == WONTFIX
    assert not marks.excluded('Epodes.7')
    assert not marks.excluded('Epodes.7', grammar=True)


def test_every_mark_on_a_scan_can_be_cleared_at_once(tmp_path: Path) -> None:
    """The unmark-all control clears the given lines and leaves the rest of the store alone."""
    path = tmp_path / 'scan.marks.json'
    marks = Marks.load(path)
    marks.set('Epodes.7', GOLD)
    marks.set('Epodes.8', WONTFIX)
    marks.set('Aeneid 1.1', GRAMMAR)
    marks.clear(['Epodes.7', 'Epodes.8'])
    kept = Marks.load(path)
    assert kept.get('Aeneid 1.1') == GRAMMAR
    assert kept.get('Epodes.7') is None
    assert kept.get('Epodes.8') is None


def test_a_fixed_line_clears_only_fix_later_marks(tmp_path: Path) -> None:
    """A newly matching line loses grammar-only and WONTFIX marks, not unscannable or gold."""
    path = tmp_path / 'scan.marks.json'
    marks = Marks.load(path)
    marks.set('Epodes.7', GRAMMAR)
    marks.set('Epodes.8', WONTFIX)
    marks.set('Epodes.9', UNSCANNABLE)
    marks.set('Epodes.10', GOLD)
    marks.clear_fixed(['Epodes.7', 'Epodes.8', 'Epodes.9', 'Epodes.10'])
    kept = Marks.load(path)
    assert kept.get('Epodes.7') is None
    assert kept.get('Epodes.8') is None
    assert kept.get('Epodes.9') == UNSCANNABLE
    assert kept.get('Epodes.10') == GOLD
