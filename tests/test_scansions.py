"""A mined name scansion is a weight reading, its last syllable left to the line."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from autoscanner.counts import Scansion, Scansions
from autoscanner.model import Weight

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

from mine_name_scans import mine  # type: ignore[import-not-found]


def test_the_covered_syllables_state_the_corpus_weights() -> None:
    """An open heavy syllable is heavy and a light one light, with the last left open."""
    entry = Scansion(
        key='nereides',
        variants=((('ne', 're', 'i', 'des'), 'SSw', 10),),
        tokens=10,
        share=1.0,
    )
    reading = entry.weight_readings('nereides')[0]
    assert reading.weights == (Weight.LONG, Weight.LONG, Weight.SHORT, Weight.UNKNOWN)
    assert reading.cuts == (2, 4, 5)
    assert reading.source == 'names'
    assert reading.pos == 'name'
    assert reading.tags == ('scansion',)
    assert reading.cost < 0


def test_a_form_the_corpus_scans_two_ways_offers_both() -> None:
    """`Pelei` has two divisions, each with its own cuts and weight pattern."""
    entry = Scansion(
        key='pelei',
        variants=(
            (('pe', 'le', 'i'), 'Sw', 2),
            (('pe', 'lei'), 'S', 1),
        ),
        tokens=3,
        share=0.666667,
    )
    readings = entry.weight_readings('pelei')
    assert len(readings) == 2
    assert readings[0].weights == (Weight.LONG, Weight.SHORT, Weight.UNKNOWN)
    assert readings[0].cuts == (2, 4)
    assert readings[1].weights == (Weight.LONG, Weight.UNKNOWN)
    assert readings[1].cuts == (2,)
    assert all(reading.cost == 0 for reading in readings)


def test_a_light_two_vowel_syllable_stays_a_light_weight() -> None:
    """A `w` over `iu` or `ia` is one light syllable, not two short vowel lengths."""
    entry = Scansion(
        key='heiulatio',
        variants=((('he', 'iu', 'la', 'ti', 'o'), 'SwSw', 1),),
        tokens=1,
        share=1.0,
    )
    reading = entry.weight_readings('heiulatio')[0]
    assert reading.weights == (
        Weight.LONG,
        Weight.SHORT,
        Weight.LONG,
        Weight.SHORT,
        Weight.UNKNOWN,
    )
    assert reading.cuts == (2, 4, 6, 8)


def test_the_division_is_read_off_the_entry() -> None:
    """The entry states where its syllables begin, and the reader takes the cuts from it."""
    entry = Scansion(
        key='nereides',
        variants=((('ne', 're', 'i', 'des'), 'SSw', 10),),
        tokens=10,
        share=1.0,
    )
    assert entry.cuts('nereides') == (2, 4, 5)
    assert entry.weight_readings('nereides')[0].cuts == (2, 4, 5)


def test_a_lattice_cut_list_overrides_the_mined_boundaries() -> None:
    """The reader may supply the phonotactic boundaries for the same syllables."""
    entry = Scansion(
        key='pactumeius',
        variants=((('pac', 'tu', 'me', 'ius'), 'SwS', 1),),
        tokens=1,
        share=1.0,
    )
    reading = entry.weight_readings('pactumeius', cuts=((3, 5, 8),))[0]
    assert reading.cuts == (3, 5, 8)
    assert reading.weights == (Weight.LONG, Weight.SHORT, Weight.LONG, Weight.UNKNOWN)
    with pytest.raises(ValueError, match='cut lists'):
        entry.weight_readings('pactumeius', cuts=())


def test_a_form_with_an_unknown_mark_states_no_weight_reading() -> None:
    """A malformed mark cannot become a weight the corpus did not state."""
    entry = Scansion(
        key='nereides',
        variants=((('ne', 're', 'i', 'des'), 'SS?', 10),),
        tokens=10,
        share=1.0,
    )
    assert entry.weight_readings('nereides') == ()


def test_the_artefact_holds_the_catullan_names() -> None:
    """The mined artefact states `Nērēides` as the corpus does and omits the common heiulatio."""
    path = Path('artefacts/names-aeneid/scansions.jsonl')
    if not path.exists():
        pytest.skip('no name scansions artefact on this machine')
    scansions = Scansions.load(path)
    entry = scansions.of('nereides')
    assert entry is not None
    assert entry.variants[0][1] == 'SSw'
    assert scansions.of('heiulatio') is None


def test_a_long_lowercase_form_is_not_mined_as_a_name(tmp_path: Path) -> None:
    """A five-syllable common word is not a name merely because it is long."""
    gold = tmp_path / 'gold'
    gold.mkdir()
    entry = {
        'line': {
            'segments': [
                {
                    'words': [
                        {
                            'text': 'Nereides',
                            'syllables': [
                                {'text': part, 'weight': weight}
                                for part, weight in zip(
                                    ('Ne', 're', 'i', 'des'),
                                    ('long', 'long', 'short', 'long'),
                                    strict=True,
                                )
                            ],
                        },
                        {
                            'text': 'heiulatio',
                            'syllables': [
                                {'text': part, 'weight': weight}
                                for part, weight in zip(
                                    ('he', 'iu', 'la', 'ti', 'o'),
                                    ('long', 'short', 'long', 'short', 'long'),
                                    strict=True,
                                )
                            ],
                        },
                    ]
                }
            ]
        }
    }
    (gold / 'gold.jsonl').write_text(json.dumps(entry) + '\n', encoding='utf-8')
    readings, tokens = mine(gold, frozenset({'nereides', 'heiulatio'}))
    assert set(readings) == {'nereides'}
    assert tokens == {'nereides': 1}
