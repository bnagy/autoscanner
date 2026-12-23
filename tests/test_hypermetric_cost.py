"""A hypermetric line pays for the syllable it hands to the next verse."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import meter  # type: ignore[import-not-found]
import scanner  # type: ignore[import-not-found]
from lattice import Option, Token  # type: ignore[import-not-found]
from scanner import hypermetric_charge

from autoscanner import prices
from autoscanner.model import Weight


def _option(extra: str) -> Option:
    """Return an option carrying one syllable outside the template."""
    return Option(weights=(), syllables=(), cost=0, cuts=(), rules=(), extra=extra)


def test_the_enclitic_que_pays_the_ordinary_price() -> None:
    """The line-final enclitic is the ordinary hypermeter."""
    assert hypermetric_charge((_option('que'),)) == prices.HYPERMETRIC_COST


def test_any_other_syllable_pays_more() -> None:
    """A syllable that is not `-que` is a dearer licence, and it stays possible."""
    assert hypermetric_charge((_option('rem'),)) == prices.HYPERMETRIC_OTHER_COST
    assert prices.HYPERMETRIC_OTHER_COST > prices.HYPERMETRIC_COST


def test_a_cheaper_hypermetric_parse_beats_a_whole_verse_below_the_maximum(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A whole verse that contradicts a word's quantity does not beat a cheaper hypermetric line."""
    meter.build(name='glyconic')
    first = Option(
        weights=(Weight.LONG, Weight.SHORT, Weight.LONG, Weight.SHORT, Weight.SHORT, Weight.LONG),
        syllables=('a', 'b', 'c', 'd', 'e', 'f'),
        cost=0,
        cuts=(),
        rules=(),
    )
    whole = Option(
        weights=(Weight.SHORT, Weight.LONG),
        syllables=('ve', 'ni'),
        cost=100,
        cuts=(),
        rules=(),
    )
    hyper = Option(
        weights=(Weight.SHORT, Weight.LONG, Weight.SHORT),
        syllables=('ve', 'ni', 're'),
        cost=0,
        cuts=(),
        rules=(),
    )
    token = Token(text='a', letters='a', onset='', soft=False, elidable=True, est=False)
    monkeypatch.setattr(scanner, '_option_sets', lambda *_: ([first], [whole, hyper]))
    result = scanner.scan_line([token, token], None)
    assert result.status == 'hypermetric'
    assert result.cost == prices.HYPERMETRIC_OTHER_COST
