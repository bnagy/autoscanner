"""A hexameter charges for a strong caesura lost to a non-enclitic elision."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import meter  # type: ignore[import-not-found]

from autoscanner import prices

#: The foot ends of a variant with strong offsets 3 (foot 2), 5 (foot 3) and 8 (foot 4).
BOUNDS = (2, 4, 7, 9, 12, 14)


def _hexameter(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fix the meter tables to one known hexameter variant.

    Args:
        monkeypatch: The pytest fixture that restores the module after the test.
    """
    monkeypatch.setattr(meter, 'SHAPE', 'hexameter')
    monkeypatch.setattr(meter, 'BOUNDARIES', (BOUNDS,))


def test_a_standard_elision_over_the_third_foot_pays_the_large_amount(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An elided non-enclitic word whose end falls at 3A pays the third-foot charge."""
    _hexameter(monkeypatch)
    assert meter.caesura_charge(0, frozenset({-6})) == prices.THIRD_FOOT_CAESURA


def test_a_second_foot_elision_is_charged_only_without_a_third_foot_caesura(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An elision at 2A pays only when no strong third-foot caesura survives."""
    _hexameter(monkeypatch)
    assert meter.caesura_charge(0, frozenset({-4})) == prices.CAESURA_COST
    assert meter.caesura_charge(0, frozenset({-4, 5})) == 0


def test_a_fourth_foot_elision_is_charged_only_without_a_third_foot_caesura(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An elision at 4A pays only when no strong third-foot caesura survives."""
    _hexameter(monkeypatch)
    assert meter.caesura_charge(0, frozenset({-9})) == prices.CAESURA_COST
    assert meter.caesura_charge(0, frozenset({-9, 5})) == 0


def test_an_enclitic_break_does_not_lose_the_caesura(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`-que` keeps its break, recorded as a surviving word end, and pays nothing."""
    _hexameter(monkeypatch)
    assert meter.caesura_charge(0, frozenset({5})) == 0


def test_another_meter_pays_no_caesura_charge(monkeypatch: pytest.MonkeyPatch) -> None:
    """The third-foot rule is the hexameter's, not every shape's."""
    _hexameter(monkeypatch)
    monkeypatch.setattr(meter, 'SHAPE', 'pentameter')
    assert meter.caesura_charge(0, frozenset({-6})) == 0
