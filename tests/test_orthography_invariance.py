"""The printed `i`/`j` and `u`/`v` spelling does not change a reading."""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import reader  # type: ignore[import-not-found]
from lattice import token_of  # type: ignore[import-not-found]

from autoscanner.counts import Scansion, Scansions
from autoscanner.model import Weight
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile, normalise
from autoscanner.quantity import Length, Lexicon, Reading, load_position_rules
from autoscanner.syllabify import divisions, load_rules


@pytest.fixture(scope='module')
def profiles() -> OrthographyProfiles:
    """Return the classical and Greek orthographies the reader uses.

    Returns:
        The profiles the corpus is read in.
    """
    return OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )


def _reader(
    profiles: OrthographyProfiles,
    lexicon: Lexicon | None = None,
    scansions: Scansions | None = None,
) -> reader.Reader:
    """Return a reader with the given lexicon and name scansions.

    Args:
        profiles: The orthographies to read words in.
        lexicon: The vowel-length evidence, or None for an empty lexicon.
        scansions: The mined name scansions, or None for none.

    Returns:
        The reader under test.
    """
    return reader.Reader(
        profiles,
        load_rules(KB_ROOT / 'syllabify' / 'latin.toml'),
        load_position_rules(KB_ROOT / 'quantity' / 'position.toml'),
        lexicon or Lexicon.empty(),
        scansions=scansions,
    )


def _reading(lemma: str, pos: str, lengths: tuple[Length, ...]) -> Reading:
    """Return one lexical reading with the supplied lengths.

    Args:
        lemma: The lemma the reading belongs to.
        pos: The part of speech.
        lengths: One length per vowel letter of the normalised word.

    Returns:
        The reading.
    """
    return Reading(lemma=lemma, pos=pos, tags=(), lengths=lengths)


def _signature(scan_reader: reader.Reader, text: str) -> tuple[object, ...]:
    """Return the shape and cost of every reading of one printed spelling.

    Args:
        scan_reader: The reader producing the readings.
        text: The word as printed.

    Returns:
        Every reading's cost, cuts, rules and syllable shape.
    """
    return tuple(
        (
            reading.cost,
            reading.cuts,
            reading.rules,
            tuple(
                (
                    syllable.onset,
                    syllable.nucleus.letters,
                    syllable.nucleus.length,
                    syllable.coda,
                    syllable.weight,
                )
                for syllable in reading.syllables
            ),
        )
        for reading in scan_reader.readings(text)
    )


@pytest.mark.parametrize(
    ('pair', 'lemma', 'pos', 'lengths'),
    [
        (
            ('Pactumejus', 'Pactumeius'),
            'Pactumeius',
            'name',
            (Length.SHORT,) * 5,
        ),
        (('tenuis', 'tenvis'), 'tenuis', 'adj', (Length.SHORT, Length.SHORT, Length.LONG)),
        (('Troia', 'Troja'), 'Troia', 'name', (Length.LONG, Length.SHORT, Length.LONG)),
    ],
)
def test_the_printed_i_and_j_do_not_change_a_reading(
    profiles: OrthographyProfiles,
    pair: tuple[str, str],
    lemma: str,
    pos: str,
    lengths: tuple[Length, ...],
) -> None:
    """Two spellings of one word produce the same readings with the same costs."""
    first, second = pair
    key = normalise(first, profiles.for_text(first)).normalised
    lexicon = Lexicon({key: (_reading(lemma, pos, lengths),)})
    scan_reader = _reader(profiles, lexicon)
    assert _signature(scan_reader, first) == _signature(scan_reader, second)
    assert replace(token_of(first, profiles), text='') == replace(
        token_of(second, profiles), text=''
    )


def test_a_stated_vowel_length_rejects_a_consonant_role(
    profiles: OrthographyProfiles,
) -> None:
    """`tenuis` with a short `u` cannot take the `ten|vis` division, whatever the printing."""
    lexicon = Lexicon(
        {'tenuis': (_reading('tenuis', 'adj', (Length.SHORT, Length.SHORT, Length.LONG)),)}
    )
    scan_reader = _reader(profiles, lexicon)
    for text in ('tenuis', 'tenvis'):
        words = [token_of(word, profiles) for word in (text, 'est')]
        options = reader._option_sets(words, scan_reader)[0]
        assert not any(
            option.cuts == (3,) and 'tenuis:adj' in option.rules for option in options
        )


def test_scansion_cuts_follow_the_intervocalic_i(profiles: OrthographyProfiles) -> None:
    """A name's `ius` maps to the geminate division `mej|us`, not the diphthong `me|ius`."""
    scan_reader = _reader(profiles)
    cases = {
        'Pactumeius': (('pac', 'tu', 'me', 'ius'), (3, 5, 8)),
        'Cadmeius': (('cad', 'me', 'i', 'us'), (3, 5, 6)),
        'Troia': (('tro', 'ia'), (4,)),
    }
    for text, (syllables, expected) in cases.items():
        profile = scan_reader.profiles.for_text(text)
        word = normalise(text, profile)
        available = divisions(word, profile, scan_reader.rules).divisions
        assert reader._scansion_cuts(syllables, word, available) == expected


def test_same_weight_options_keep_opposite_next_word_requirements(
    profiles: OrthographyProfiles,
) -> None:
    """A following `i`/`u` keeps both consonant and vowel requirements when the weights tie."""
    lexicon = Lexicon(
        {
            'tempestas': (
                _reading('tempestas', 'noun', (Length.SHORT, Length.SHORT, Length.LONG)),
            ),
            'ierit': (_reading('ierit', 'verb', (Length.SHORT, Length.SHORT, Length.SHORT)),),
        }
    )
    scan_reader = _reader(profiles, lexicon)
    words = [token_of(text, profiles) for text in ('tempestas', 'ierit')]
    options = reader._option_sets(words, scan_reader)[0]
    requires = {
        option.requires
        for option in options
        if option.weights == (Weight.LONG, Weight.LONG, Weight.LONG)
    }
    assert requires == {'consonant', 'vowel'}


def test_name_scansion_readings_use_the_lattice_cuts(
    profiles: OrthographyProfiles,
) -> None:
    """The scansion weight reading is offered on `mej|us` for both printed spellings."""
    entry = Scansion(
        key='pactumeius',
        variants=((('pac', 'tu', 'me', 'ius'), 'SwS', 1),),
        tokens=1,
        share=1.0,
    )
    scan_reader = _reader(profiles, scansions=Scansions(entries={'pactumeius': entry}))
    for text in ('Pactumejus', 'Pactumeius'):
        found = [
            reading for reading in scan_reader.readings(text) if 'scansion' in reading.rules
        ]
        assert found
        assert all(reading.cuts == (3, 5, 8) for reading in found)
