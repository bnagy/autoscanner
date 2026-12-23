"""A mined name scansion is a standard reading, its last syllable left to the line."""

from __future__ import annotations

from pathlib import Path

import pytest

from autoscanner.counts import Scansion, Scansions
from autoscanner.quantity import Length


def test_the_covered_syllables_state_the_corpus_lengths() -> None:
    """An open heavy syllable states a long vowel and a light one a short."""
    entry = Scansion(
        key='nereides',
        variants=((('ne', 're', 'i', 'des'), 'SSw', 10),),
        tokens=10,
        share=1.0,
    )
    reading = entry.readings('nereides')[0]
    assert reading.lengths == (Length.LONG, Length.LONG, Length.SHORT, Length.UNKNOWN)


def test_a_closed_heavy_syllable_states_no_length() -> None:
    """`an` is heavy because `n` closes it, and the vowel's own length is not decided."""
    entry = Scansion(
        key='androgeoneae',
        variants=((('an', 'dro', 'ge', 'o', 'ne', 'ae'), 'SwwSS', 6),),
        tokens=6,
        share=1.0,
    )
    reading = entry.readings('androgeoneae')[0]
    assert reading.lengths == (
        Length.UNKNOWN,
        Length.SHORT,
        Length.SHORT,
        Length.LONG,
        Length.LONG,
        Length.UNKNOWN,
        Length.UNKNOWN,
    )


def test_a_form_the_corpus_scans_two_ways_offers_both() -> None:
    """`Pelei` is three syllables in most of the corpus and two in the line that needs two."""
    entry = Scansion(
        key='pelei',
        variants=(
            (('pe', 'le', 'i'), 'Sw', 2),
            (('pe', 'lei'), 'S', 1),
        ),
        tokens=3,
        share=0.666667,
    )
    readings = entry.readings('pelei')
    assert len(readings) == 2
    assert readings[0].lengths[:2] == (Length.LONG, Length.SHORT)
    assert readings[1].lengths[0] == Length.LONG


def test_a_heavy_two_vowel_syllable_states_both_vowels_long() -> None:
    """The ``S`` belongs to the syllable, so `ia` and `ja` read the same: both vowels long."""
    entry = Scansion(
        key='troiano',
        variants=((('tro', 'ia', 'no'), 'SS', 2),),
        tokens=2,
        share=1.0,
    )
    reading = entry.readings('troiano')[0]
    assert reading.lengths == (Length.LONG, Length.LONG, Length.LONG, Length.UNKNOWN)


def test_a_light_two_vowel_syllable_states_both_vowels_short() -> None:
    """A ``w`` over `ia` states both vowels short, whichever letter the division makes a glide."""
    entry = Scansion(
        key='deiane',
        variants=((('de', 'ia', 'ne'), 'ww', 3),),
        tokens=3,
        share=1.0,
    )
    reading = entry.readings('deiane')[0]
    assert reading.lengths == (Length.SHORT, Length.SHORT, Length.SHORT, Length.UNKNOWN)


def test_the_division_is_read_off_the_entry() -> None:
    """The entry states where its syllables begin, and the reader takes the cuts from it."""
    entry = Scansion(
        key='nereides',
        variants=((('ne', 're', 'i', 'des'), 'SSw', 10),),
        tokens=10,
        share=1.0,
    )
    assert entry.cuts('nereides') == (2, 4, 5)


def test_the_artefact_holds_the_catullan_names() -> None:
    """The mined artefact states `Nērēides` as the corpus does, `SSww` over its four syllables."""
    path = Path('artefacts/names-aeneid/scansions.jsonl')
    if not path.exists():
        pytest.skip('no name scansions artefact on this machine')
    scansions = Scansions.load(path)
    entry = scansions.of('nereides')
    assert entry is not None
    assert entry.variants[0][1] == 'SSw'
