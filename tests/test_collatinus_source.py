"""The live Collatinus weight-reading source and the reader's use of it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from autoscanner.model import Weight
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile
from autoscanner.quantity import Length, Lexicon, WeightReading, load_position_rules
from autoscanner.syllabify import load_rules

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import reader  # type: ignore[import-not-found]
from collatinus_source import (  # type: ignore[import-not-found]
    CollatinusLexicon,
    default_lookup,
    form_weight_options,
    readings_from_lookup,
)
from lattice import token_of  # type: ignore[import-not-found]


def _profiles() -> OrthographyProfiles:
    """Return the classical and Greek orthographies the reader uses."""
    return OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )


def _reader(weight_source: object | None = None) -> reader.Reader:
    """Return a reader with no length lexicon and the supplied weight source."""
    return reader.Reader(
        _profiles(),
        load_rules(KB_ROOT / 'syllabify' / 'latin.toml'),
        load_position_rules(KB_ROOT / 'quantity' / 'position.toml'),
        Lexicon.empty(),
        weight_source=weight_source,
    )


def test_form_weight_options_read_flattened_collatinus_marks() -> None:
    """Marks, common syllables, consonantal y and diphthongs map to syllable weights."""
    assert form_weight_options('tēmpŭs') == ((Weight.LONG, Weight.SHORT),)
    assert form_weight_options('căpācĭōrēs') == (
        (Weight.SHORT, Weight.LONG, Weight.SHORT, Weight.LONG, Weight.LONG),
    )
    assert form_weight_options('Lўāeō') == (
        (Weight.SHORT, Weight.LONG, Weight.LONG),
    )
    assert form_weight_options('pā̆trĭs') == (
        (Weight.SHORT, Weight.SHORT),
        (Weight.LONG, Weight.SHORT),
    )
    assert form_weight_options('dē̆īndĕ') == (
        (Weight.SHORT, Weight.LONG, Weight.SHORT),
        (Weight.LONG, Weight.LONG, Weight.SHORT),
    )
    assert form_weight_options('āēr') == ((Weight.LONG, Weight.LONG),)
    assert form_weight_options('quāe') == ((Weight.LONG,),)
    assert form_weight_options('tērră') == ((Weight.LONG, Weight.SHORT),)
    assert form_weight_options('mōllĭs') == ((Weight.LONG, Weight.SHORT),)


def test_common_marks_license_both_weights() -> None:
    """A stacked macron and breve yields one weight reading for each licensed weight."""
    assert form_weight_options('Hȳ̆mēn') == (
        (Weight.SHORT, Weight.LONG),
        (Weight.LONG, Weight.LONG),
    )
    assert form_weight_options('jūnxĭt') == ((Weight.LONG, Weight.SHORT),)


def test_readings_from_lookup_groups_analyses() -> None:
    """Analyses with the same lemma, part and weights collapse to one reading."""
    record = {
        'analyses': [
            {'form': 'căpācĭōrēs', 'lemma_key': 'capax', 'pos': 'a'},
            {'form': 'căpācĭōrēs', 'lemma_key': 'capax', 'pos': 'a'},
            {'form': 'căpācĭōrēs', 'lemma_key': 'capax', 'pos': 'n'},
        ]
    }
    readings = readings_from_lookup(record)
    assert len(readings) == 2
    assert {reading.source for reading in readings} == {'collatinus'}
    assert {reading.pos for reading in readings} == {'adj', 'noun'}
    expected = (Weight.SHORT, Weight.LONG, Weight.SHORT, Weight.LONG, Weight.LONG)
    assert all(reading.weights == expected for reading in readings)
    assert readings_from_lookup({'analyses': []}) == ()


def test_readings_from_lookup_records_the_nominative_tiebreak() -> None:
    """An analysis tagged nominative singular carries the tag its reading needs."""
    record = {
        'analyses': [
            {
                'form': 'tēmpŭs',
                'lemma_key': 'tempus',
                'pos': 'n',
                'morpho': 'accusatif singulier',
            },
            {
                'form': 'tēmpŭs',
                'lemma_key': 'tempus',
                'pos': 'n',
                'morpho': 'nominatif singulier',
            },
        ]
    }
    readings = readings_from_lookup(record)
    assert len(readings) == 1
    assert readings[0].tags == ('nominative+singular',)


def test_lookup_order_is_canonical() -> None:
    """Two lookup analysis orders yield the same deterministic reading order."""
    long_form = {
        'form': 'īnmĕrēntīs',
        'lemma_key': 'immerens',
        'pos': 'a',
        'morpho': 'accusatif masculin pluriel',
    }
    short_form = {
        'form': 'īnmĕrēntĭs',
        'lemma_key': 'immerens',
        'pos': 'a',
        'morpho': 'génitif masculin singulier',
    }
    first = readings_from_lookup({'analyses': [long_form, short_form]})
    second = readings_from_lookup({'analyses': [short_form, long_form]})
    assert first == second
    assert [tuple(weight.value for weight in reading.weights) for reading in first] == [
        ('long', 'short', 'long', 'long'),
        ('long', 'short', 'long', 'short'),
    ]


def test_the_live_source_streams_and_caches(tmp_path: Path) -> None:
    """The adapter sends a form once, reads one JSON line and caches the answer."""
    queries = tmp_path / 'queries.txt'
    script = tmp_path / 'fake-lookup'
    script.write_text(
        f'#!{sys.executable}\n'
        'import json, sys\n'
        'from pathlib import Path\n'
        f'log = Path({str(queries)!r})\n'
        'for line in sys.stdin:\n'
        '    word = line.strip()\n'
        f'    with log.open("a", encoding="utf-8") as handle:\n'
        '        handle.write(word + "\\n")\n'
        '    analyses = []\n'
        '    if word == "tempus":\n'
        '        analyses = [{"form": "tēmpŭs", "lemma_key": "tempus", "pos": "n"}]\n'
        '    else:\n'
        '        analyses = [{"form": "căpācĭōrēs", "lemma_key": "capax", "pos": "a"}]\n'
        '    answer = {"word": word, "found": bool(analyses), "scansions": [], '
        '"analyses": analyses}\n'
        '    print(json.dumps(answer, ensure_ascii=False), flush=True)\n',
        encoding='utf-8',
    )
    script.chmod(0o755)
    lexicon = CollatinusLexicon(script)
    assert lexicon.entries == {}
    assert lexicon.readings('tempus')[0].weights == (Weight.LONG, Weight.SHORT)
    assert lexicon.readings('tempus')[0].lemma == 'tempus'
    assert lexicon.readings('capaciores')[0].lemma == 'capax'
    assert lexicon.readings('capaciores') == lexicon.readings('capaciores')
    lexicon.close()
    assert queries.read_text(encoding='utf-8').splitlines() == ['tempus', 'capaciores']


class _FixedWeights:
    """A weight source that states one pattern for one spelling."""

    def __init__(self, key: str, weights: tuple[Weight, ...]) -> None:
        self.key = key
        self.weights = weights

    def readings(self, key: str) -> tuple[WeightReading, ...]:
        """Return the fixed weight reading for its spelling."""
        if key != self.key:
            return ()
        return (
            WeightReading(
                lemma=key,
                pos='noun',
                tags=(),
                weights=self.weights,
                source='collatinus',
                evidence='Collatinus lookup',
            ),
        )


def test_the_reader_offers_weight_readings_without_length_evidence() -> None:
    """A stored weight pattern becomes a reading with unknown vowel lengths."""
    scan_reader = _reader(_FixedWeights('arma', (Weight.SHORT, Weight.LONG)))
    readings = scan_reader.readings('arma')
    weighted = [reading for reading in readings if 'weight-reading' in reading.rules]
    assert any(
        reading.syllables[0].weight is Weight.SHORT
        and reading.syllables[0].nucleus.length is Length.UNKNOWN
        for reading in weighted
    )
    assert not any(
        reading.syllables[0].nucleus.length is Length.LONG
        for reading in weighted
    )


def test_the_reader_favours_a_weight_reading_at_the_final_syllable() -> None:
    """A weight reading's final weight is kept when the line rules allow both weights."""
    scan_reader = _reader(_FixedWeights('rosa', (Weight.SHORT, Weight.LONG)))
    options = scan_reader.options(
        token_of('rosa', _profiles()),
        '',
        None,
        False,
    )
    assert any(
        option.weights == (Weight.SHORT, Weight.LONG)
        and option.cost >= 3
        for option in options
    )


class _TieWeights:
    """A weight source whose two final-weight readings arrive in hostile order."""

    def readings(self, key: str) -> tuple[WeightReading, ...]:
        """Return the long final reading before the nominative short one."""
        if key != 'diana':
            return ()
        return (
            WeightReading(
                lemma='diana',
                pos='noun',
                tags=(),
                weights=(Weight.SHORT, Weight.LONG, Weight.LONG),
                source='collatinus',
                evidence='Collatinus lookup',
            ),
            WeightReading(
                lemma='diana',
                pos='noun',
                tags=('nominative+singular',),
                weights=(Weight.SHORT, Weight.LONG, Weight.SHORT),
                source='collatinus',
                evidence='Collatinus lookup',
            ),
        )


def test_a_nominative_weight_reading_breaks_an_equal_cost_final_tie() -> None:
    """The unmarked nominative final weight comes before its equal-cost counterpart."""
    scan_reader = _reader(_TieWeights())
    tied = [reading for reading in scan_reader.readings('diana') if reading.cost == 4]
    assert tied
    assert tied[0].syllables[-1].weight is Weight.SHORT
    assert 'form:nominative-singular' in tied[0].rules


def test_default_lookup_uses_the_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The configured lookup path is the first candidate the default resolution checks."""
    script = tmp_path / 'collatinus-lookup'
    script.write_text('#!/bin/sh\n', encoding='utf-8')
    script.chmod(0o755)
    monkeypatch.setenv('COLLATINUS_LOOKUP', str(script))
    assert default_lookup() == script.resolve()


def test_settings_for_includes_the_discovered_lookup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The shared settings include a discovered lookup unless the run skips collatinus."""
    script = tmp_path / 'collatinus-lookup'
    script.write_text('#!/bin/sh\n', encoding='utf-8')
    script.chmod(0o755)
    monkeypatch.setenv('COLLATINUS_LOOKUP', str(script))
    lexicon = Path('artefacts/lexicon')
    included = reader.settings_for(lexicon=lexicon, work=None, skipped=set())
    assert included.collatinus_lookup == script.resolve()
    omitted = reader.settings_for(lexicon=lexicon, work=None, skipped={'collatinus'})
    assert omitted.collatinus_lookup is None
