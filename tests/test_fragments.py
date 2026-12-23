"""Proper-prefix fragments and the unsupported-weight fragment trigger."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import decoder  # type: ignore[import-not-found]
import meter  # type: ignore[import-not-found]
from lattice import Option  # type: ignore[import-not-found]

from autoscanner.model import Weight


def _option(
    weights: tuple[Weight, ...],
    syllables: tuple[str, ...],
    cost: float = 0,
    rules: tuple[str, ...] = (),
) -> Option:
    """Return a synthetic option for a decoder test."""
    return Option(weights=weights, syllables=syllables, cost=cost, cuts=(), rules=rules)


def test_a_coda_allows_the_final_syllable_to_be_heavy_in_a_fragment() -> None:
    """`audierit!` has a closed final `rit`, so its fragment can end in a heavy syllable."""
    meter.build(name='hexameter')
    option = _option(
        (Weight.LONG, Weight.SHORT, Weight.SHORT, Weight.SHORT),
        ('au', 'di', 'e', 'rit'),
    )
    fragment = decoder._fragment(((option,),))
    assert fragment is not None
    assert fragment[1][0].weights == (Weight.LONG, Weight.SHORT, Weight.SHORT, Weight.LONG)


def test_a_known_heavy_final_reading_allows_the_final_to_be_heavy() -> None:
    """A short-final option can be read heavy when another lexical form has a heavy final."""
    meter.build(name='hexameter')
    short = _option((Weight.LONG, Weight.SHORT), ('troj', 'a'))
    long = _option((Weight.LONG, Weight.LONG), ('troj', 'a'), cost=6, rules=('Troja:name',))
    options = decoder._heavy_final_options((short, long))
    assert any(
        option.weights == (Weight.LONG, Weight.LONG) and option.cost == 0 for option in options
    )


def test_an_unknown_heavy_option_does_not_make_an_open_vowel_heavy() -> None:
    """A generic unknown long reading is not a known inflected form."""
    short = _option((Weight.LONG, Weight.SHORT), ('tro', 'ja'))
    unknown = _option((Weight.LONG, Weight.LONG), ('tro', 'ja'), rules=('unknown',))
    options = decoder._heavy_final_options((short, unknown))
    assert len(options) == 2
    assert all(option.weights[-1] is not Weight.LONG for option in options if option is short)


def test_an_internal_unknown_weight_against_a_lexical_alternative_triggers_a_fragment() -> None:
    """The `mihi` `SS` case is an internal weight overridden by a generic unknown reading."""
    chosen = _option(
        (Weight.LONG, Weight.LONG),
        ('mi', 'hi'),
        rules=('unknown', 'unknown-vowel'),
    )
    lexical = _option((Weight.SHORT, Weight.SHORT), ('mi', 'hi'), rules=('ego:pron',))
    assert decoder._unsupported((chosen,), ((lexical, chosen),))


def test_a_final_only_unknown_difference_does_not_trigger_a_fragment() -> None:
    """A line-final syllable may differ legitimately, so it is not the unsupported trigger."""
    chosen = _option(
        (Weight.SHORT, Weight.LONG),
        ('te', 'tit'),
        rules=('unknown', 'unknown-vowel'),
    )
    lexical = _option((Weight.SHORT, Weight.SHORT), ('te', 'tit'), rules=('tago:verb',))
    assert not decoder._unsupported((chosen,), ((lexical, chosen),))
