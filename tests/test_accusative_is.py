"""The reader view that offers an archaic -īs accusative plural to noun -is genitives."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

from accusative_is import AccusativeIsLexicon  # type: ignore[import-not-found]

from autoscanner.quantity import Length, Lexicon, Reading


def test_a_noun_is_genitive_gains_a_charged_long_final_counterpart() -> None:
    """A noun `-is` genitive without an accusative plural gets a long-final reading."""
    genitive = Reading(
        lemma='vox',
        pos='noun',
        tags=('genitive', 'genitive+singular'),
        lengths=(Length.UNKNOWN, Length.LONG, Length.SHORT),
        source='wiktionary',
        evidence='test',
    )
    inner = Lexicon(entries={'uocis': (genitive,)})
    readings = AccusativeIsLexicon(inner, 16).readings('uocis')
    assert len(readings) == 2
    assert readings[0] == genitive
    counterpart = readings[1]
    assert counterpart.lengths == (Length.UNKNOWN, Length.LONG, Length.LONG)
    assert 'accusative+plural' in counterpart.tags
    assert counterpart.source == 'wiktionary'
    assert counterpart.cost == 16
    assert counterpart.provisional


def test_an_existing_long_final_accusative_plural_is_not_duplicated() -> None:
    """A form whose lexicon already has the long-final reading is returned untouched."""
    short = Reading(
        lemma='hostis',
        pos='noun',
        tags=('genitive', 'genitive+singular'),
        lengths=(Length.SHORT, Length.SHORT),
        source='wiktionary',
    )
    long = Reading(
        lemma='hostis',
        pos='noun',
        tags=('accusative+plural',),
        lengths=(Length.SHORT, Length.LONG),
        source='wiktionary',
    )
    inner = Lexicon(entries={'hostis': (short, long)})
    assert AccusativeIsLexicon(inner, 16).readings('hostis') == (short, long)


def test_only_noun_genitives_ending_in_is_are_extended() -> None:
    """An adjective genitive and a non-`is` spelling keep their lexicon readings."""
    adjective = Reading(
        lemma='acer',
        pos='adj',
        tags=('genitive',),
        lengths=(Length.LONG, Length.SHORT),
    )
    noun_other = Reading(
        lemma='rex',
        pos='noun',
        tags=('genitive',),
        lengths=(Length.SHORT, Length.SHORT),
    )
    inner = Lexicon(entries={'acris': (adjective,), 'regum': (noun_other,)})
    view = AccusativeIsLexicon(inner, 16)
    assert view.readings('acris') == (adjective,)
    assert view.readings('regum') == (noun_other,)


def test_a_negative_charge_turns_the_view_off() -> None:
    """A negative charge returns the inner readings unchanged."""
    genitive = Reading(
        lemma='vox',
        pos='noun',
        tags=('genitive',),
        lengths=(Length.SHORT, Length.SHORT),
    )
    inner = Lexicon(entries={'uocis': (genitive,)})
    assert AccusativeIsLexicon(inner, -1).readings('uocis') == (genitive,)
