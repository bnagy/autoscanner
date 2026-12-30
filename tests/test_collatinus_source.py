"""The live Collatinus source and its composition with the bundled lexicon."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from autoscanner.quantity import Length, Lexicon, Reading

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import reader  # type: ignore[import-not-found]
from collatinus_source import (  # type: ignore[import-not-found]
    CollatinusLexicon,
    WithCollatinus,
    default_lookup,
    form_length_options,
    readings_from_lookup,
)


def test_form_options_read_collatinus_marks() -> None:
    """Marks, common vowels, consonantal y and diphthongs map to vowel slots."""
    assert form_length_options('tēmpŭs') == ((Length.LONG, Length.SHORT),)
    assert form_length_options('căpācĭōrēs') == (
        (Length.SHORT, Length.LONG, Length.SHORT, Length.LONG, Length.LONG),
    )
    assert form_length_options('Lўāeō') == (
        (Length.SHORT, Length.SHORT, Length.SHORT, Length.LONG),
    )
    assert form_length_options('pā̆trĭs') == (
        (Length.SHORT, Length.SHORT),
        (Length.LONG, Length.SHORT),
    )
    assert form_length_options('dē̆īndĕ') == (
        (Length.SHORT, Length.LONG, Length.SHORT),
        (Length.LONG, Length.LONG, Length.SHORT),
    )
    assert form_length_options('āēr') == ((Length.LONG, Length.LONG),)
    assert form_length_options('quāe') == ((Length.SHORT, Length.SHORT),)


def test_common_marks_license_both_lengths() -> None:
    """A stacked macron and breve yields one reading for each licensed length."""
    assert form_length_options('Hȳ̆mēn') == (
        (Length.SHORT, Length.LONG),
        (Length.LONG, Length.LONG),
    )
    assert form_length_options('jūnxĭt') == ((Length.UNKNOWN, Length.LONG, Length.SHORT),)


def test_readings_from_lookup_groups_analyses() -> None:
    """Analyses with the same lemma, part and lengths collapse to one reading."""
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
    assert all(reading.cost == 0 for reading in readings)
    assert readings_from_lookup({'analyses': []}) == ()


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
    assert lexicon.readings('tempus')[0].lengths == (Length.LONG, Length.SHORT)
    assert lexicon.readings('tempus')[0].lemma == 'tempus'
    assert lexicon.readings('capaciores')[0].lemma == 'capax'
    assert lexicon.readings('capaciores') == lexicon.readings('capaciores')
    base = Lexicon(
        {
            'tempus': (
                Reading(
                    lemma='tempus',
                    pos='noun',
                    tags=(),
                    lengths=(Length.SHORT, Length.SHORT),
                    source='wiktionary',
                ),
            )
        }
    )
    combined = WithCollatinus(base, lexicon)
    assert combined.entries == base.entries
    assert [reading.source for reading in combined.readings('tempus')] == [
        'wiktionary',
        'collatinus',
    ]
    lexicon.close()
    assert queries.read_text(encoding='utf-8').splitlines() == ['tempus', 'capaciores']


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
