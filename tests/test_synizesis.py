"""The two synizesis licences over an intervocalic `h`: identical and different vowels."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import reader  # type: ignore[import-not-found]
from lattice import Option, token_of  # type: ignore[import-not-found]

from autoscanner import prices
from autoscanner.counts import Counts, Scansion
from autoscanner.model import Weight
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile
from autoscanner.quantity import Length, Lexicon, Reading, load_position_rules
from autoscanner.syllabify import load_rules


def _reader() -> reader.Reader:
    """Return a reader with the rules and no lexicon, enough to price a licence."""
    profiles = OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )
    return reader.Reader(
        profiles,
        load_rules(KB_ROOT / 'syllabify' / 'latin.toml'),
        load_position_rules(KB_ROOT / 'quantity' / 'position.toml'),
        Lexicon.empty(),
        Counts.empty(),
    )


def test_a_different_pair_across_h_contracts_at_the_non_identical_h_price() -> None:
    """`de|hinc` is offered as one heavy syllable at the non-identical licence amount."""
    scan_reader = _reader()
    option = Option(
        weights=(Weight.SHORT, Weight.LONG),
        syllables=('de', 'hinc'),
        cost=0,
        cuts=(2,),
        rules=(),
    )
    found: dict[tuple[tuple[Weight, ...], str], Option] = {}
    scan_reader._contracted(
        found, token_of('dehinc', scan_reader.profiles), option, False
    )
    merged = found[((Weight.LONG,), '')]
    assert merged.syllables == ('dehinc',)
    assert merged.weights == (Weight.LONG,)
    assert merged.cost == prices.NONIDENTICAL_H_SYNIZESIS_COST
    assert merged.cuts == ()


def test_an_identical_pair_keeps_the_vhv_price() -> None:
    """`ve|he|mens` contracts the identical pair at the VhV amount, not the h amount."""
    scan_reader = _reader()
    option = Option(
        weights=(Weight.SHORT, Weight.LONG, Weight.LONG),
        syllables=('ve', 'he', 'mens'),
        cost=0,
        cuts=(2, 4),
        rules=(),
    )
    found: dict[tuple[tuple[Weight, ...], str], Option] = {}
    scan_reader._contracted(
        found, token_of('vehemens', scan_reader.profiles), option, False
    )
    merged = found[((Weight.LONG, Weight.LONG), '')]
    assert merged.syllables == ('vehe', 'mens')
    assert merged.cost == prices.VHV_SYNIZESIS_COST
    assert merged.cuts == (4,)


def test_the_preverb_licence_uses_the_general_synizesis_price() -> None:
    """`praeoptarit` heads with `aeo` at the general amount, not either `h` variant."""
    assert _reader()._licensed('praeoptarit') == {'aeo': prices.SYNIZESIS_COST}


def test_a_host_scansion_takes_a_final_length_the_lexicon_states() -> None:
    """`Trojanoque` needs the host's last `ō`; the lexicon states what the scansion leaves open."""
    entry = Scansion(
        key='troiano',
        variants=((('tro', 'ia', 'no'), 'SS', 1),),
        tokens=1,
        share=1.0,
    )
    lexicon = (
        Reading(
            lemma='Troianus',
            pos='adj',
            tags=(),
            lengths=(Length.SHORT, Length.SHORT, Length.LONG, Length.LONG),
        ),
    )
    readings = _reader()._host_readings('troiano', entry, lexicon)
    assert readings[0].lengths == (
        Length.LONG,
        Length.LONG,
        Length.LONG,
        Length.LONG,
    )
