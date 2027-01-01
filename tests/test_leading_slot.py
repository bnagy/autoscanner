"""Word-initial glides skip lexicon slots; medial stated lengths constrain roles."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import reader  # type: ignore[import-not-found]

from autoscanner.counts import Counts
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile
from autoscanner.quantity import Length, Lexicon, Reading, load_position_rules
from autoscanner.syllabify import load_rules


def _reader() -> reader.Reader:
    """Return a reader whose lexicon states the five slots of `iucundior`."""
    profiles = OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )
    lexicon = Lexicon(
        {
            'iucundior': (
                Reading(
                    lemma='iucundus',
                    pos='adj',
                    tags=('comparative',),
                    lengths=(
                        Length.SHORT,
                        Length.LONG,
                        Length.SHORT,
                        Length.SHORT,
                        Length.SHORT,
                    ),
                    source='wiktionary',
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
    )


def test_the_lexicon_reading_survives_a_consonantal_initial_i() -> None:
    """`jucundior` keeps its four-syllable `ju|cun|di|or` lexicon reading."""
    readings = _reader().readings('jucundior')
    found = [
        reading
        for reading in readings
        if reading.cuts == (2, 5, 7)
        and 'iucundus:adj' in reading.rules
        and tuple(syllable.weight.value for syllable in reading.syllables[:3])
        == ('long', 'long', 'short')
    ]
    assert found


def test_a_consonantal_initial_i_still_matches_the_reading_filter() -> None:
    """The raw filters accept the four-syllable division with its initial slot skipped."""
    profiles = OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )
    word = reader.normalise('jucundior', profiles.for_text('jucundior'))
    division = next(
        division
        for division in reader.divisions(
            word, profiles.for_text('jucundior'), load_rules(KB_ROOT / 'syllabify' / 'latin.toml')
        ).divisions
        if division.cuts == (2, 5, 7)
    )
    reading = Reading(
        lemma='iucundus',
        pos='adj',
        tags=('comparative',),
        lengths=(Length.SHORT, Length.LONG, Length.SHORT, Length.SHORT, Length.SHORT),
    )
    assert reader._reading_fits(reading, word, division)
    assert reader._reading_matches(reading, word, division)


def test_a_medial_consonantal_i_or_u_slot_is_not_ignored() -> None:
    """A stated vowel length on a medial consonant role rejects that division."""
    profiles = OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )
    word = reader.normalise('adjectus', profiles.for_text('adjectus'))
    division = next(
        division
        for division in reader.divisions(
            word, profiles.for_text('adjectus'), load_rules(KB_ROOT / 'syllabify' / 'latin.toml')
        ).divisions
        if division.roles[2] in ('consonant', 'single')
    )
    reading = Reading(
        lemma='adicio',
        pos='verb',
        tags=('participle+passive+perfect',),
        lengths=(Length.SHORT, Length.SHORT, Length.SHORT, Length.SHORT),
    )
    assert not reader._reading_fits(reading, word, division)
    assert not reader._reading_matches(reading, word, division)


def test_the_quantity_miner_indexes_vowel_slots_not_syllables() -> None:
    """The quantities table puts a syllable's vowel in the reading's normalised slot."""
    import mine_quantities  # type: ignore[import-not-found]

    word = {
        'text': 'jūcundior',
        'syllables': [{'text': 'jū'}, {'text': 'cun'}, {'text': 'di'}, {'text': 'or'}],
    }
    assert mine_quantities._slot_of(word, 0) == 1
    vitae = {'text': 'vita', 'syllables': [{'text': 'vi'}, {'text': 'ta'}]}
    assert mine_quantities._slot_of(vitae, 0) == 1
    assert mine_quantities._slot_of(vitae, 1) == 2
