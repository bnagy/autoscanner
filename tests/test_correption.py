"""A final long syllable may be shortened before a following vowel in hiatus."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import reader  # type: ignore[import-not-found]
from lattice import token_of  # type: ignore[import-not-found]

from autoscanner.counts import Counts
from autoscanner.model import Weight
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile
from autoscanner.quantity import Length, Lexicon, Reading, load_position_rules
from autoscanner.syllabify import load_rules


def _reader(correption: bool = True) -> reader.Reader:
    """Return a reader whose lexicon states Insulae's long final diphthong.

    Args:
        correption: Whether the reader offers the stichic hexameter's correption licence.
    """
    profiles = OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )
    lexicon = Lexicon(
        {
            'insulae': (
                Reading(
                    lemma='insula',
                    pos='noun',
                    tags=(),
                    lengths=(Length.LONG, Length.SHORT, Length.SHORT, Length.SHORT),
                ),
            )
        }
    )
    return reader.Reader(
        profiles,
        load_rules(KB_ROOT / 'syllabify' / 'latin.toml'),
        load_position_rules(KB_ROOT / 'quantity' / 'position.toml'),
        lexicon,
        Counts.empty(),
        correption=correption,
    )


def test_a_final_diphthong_before_a_vowel_offers_a_short_hiatus_reading() -> None:
    """`insulae Ionio` offers short `lae` at the correption price, requiring Ionio vowel-initial."""
    scan_reader = _reader()
    tokens = [
        token_of('insulae', scan_reader.profiles),
        token_of('Ionio', scan_reader.profiles),
    ]
    options = reader._option_sets(tokens, scan_reader)
    found = [
        option
        for option in options[0]
        if option.syllables == ('in', 'su', 'lae')
        and option.weights[-1] is Weight.SHORT
        and 'correption' in option.rules
    ]
    assert found
    assert found[0].requires == 'vowel'


def test_correption_is_not_offered_without_the_hexameter_licence() -> None:
    """The other drivers do not get the stichic hexameter's correption liberty."""
    scan_reader = _reader(correption=False)
    tokens = [
        token_of('insulae', scan_reader.profiles),
        token_of('Ionio', scan_reader.profiles),
    ]
    options = reader._option_sets(tokens, scan_reader)
    assert all('correption' not in option.rules for option in options[0])
