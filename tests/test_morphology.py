"""Derived readings: the lemma's lengths and the ending's, from the index and the lexicon."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from autoscanner.corpus.morphology import (
    MANIFEST_NAME,
    MORPHOLOGY_NAME,
    SCHEMA_VERSION,
    Ending,
    Endings,
    build_morphology,
    derive,
    load_endings,
    mine_endings,
)
from autoscanner.quantity import Length, Lexicon, Morphology, Reading

FORMS = [
    ('patris', 'patris', 'pater', 'noun', 'genitive+singular', 'wiktionary'),
    ('patris', 'patris', 'pater', 'noun', 'genitive+singular', 'wiktionary'),
]
LEMMAS = ['pater']
MINER_FORMS = [
    ('mensa', 'mensa', 'mens', 'noun', 'nominative+singular', 'wiktionary'),
    ('mensa', 'mensa', 'mens', 'noun', 'nominative+singular', 'wiktionary'),
]
MINER_LEMMAS = ['mens']


def _index(path: Path, forms: list[tuple[str, str, str, str, str, str]], lemmas: list[str]) -> Path:
    """Write a small index with the schema the morphology builder expects.

    Args:
        path: Where to write the SQLite database.
        forms: The rows of the `forms` table.
        lemmas: The keys of the `lemmas` table.

    Returns:
        The path written.
    """
    connection = sqlite3.connect(path)
    connection.execute(
        'CREATE TABLE forms (key TEXT, form TEXT, lemma TEXT, pos TEXT, tags TEXT, source TEXT)'
    )
    connection.execute('CREATE TABLE lemmas (key TEXT)')
    connection.executemany('INSERT INTO forms VALUES (?, ?, ?, ?, ?, ?)', forms)
    connection.executemany('INSERT INTO lemmas VALUES (?)', [(lemma,) for lemma in lemmas])
    connection.commit()
    connection.close()
    return path


def _endings(path: Path) -> Path:
    """Write the ending table the tests derive with.

    Args:
        path: Where to write the TOML file.

    Returns:
        The path written.
    """
    path.write_text(
        '[[ending]]\n'
        'text = "a"\n'
        'lengths = ["short"]\n'
        'pos = ["noun"]\n'
        'count = 20\n'
        'source = "a test"\n',
        encoding='utf-8',
    )
    return path


def _reading(lengths: tuple[Length, ...], pos: str = 'noun') -> Reading:
    """Return a reading over the given lengths."""
    return Reading(lemma='pater', pos=pos, tags=(), lengths=lengths)


def _lexicon(path: Path, key: str) -> Path:
    """Write a lexicon artefact holding one reading for *key*.

    Args:
        path: Where to write the JSONL file.
        key: The key the reading belongs to.

    Returns:
        The path written.
    """
    path.write_text(
        json.dumps(
            {
                'key': key,
                'readings': [
                    {
                        'lemma': 'pater',
                        'pos': 'noun',
                        'tags': [],
                        'lengths': ['long', 'short'],
                    }
                ],
            }
        )
        + '\n',
        encoding='utf-8',
    )
    return path


def test_an_ending_needs_text_lengths_and_a_source(tmp_path: Path) -> None:
    """An ending that states no lengths is refused rather than guessed at."""
    path = tmp_path / 'endings.toml'
    path.write_text('[[ending]]\ntext = ""\nlengths = ["short"]\nsource = "x"\n', encoding='utf-8')
    with pytest.raises(ValueError, match='needs text, lengths and a source'):
        load_endings(path)


def test_endings_are_longest_first_and_leave_a_stem(tmp_path: Path) -> None:
    """The table is ordered longest first, and a key too short for a stem matches nothing."""
    endings = load_endings(_endings(tmp_path / 'endings.toml'))
    assert endings.matches('mensa') == ((endings.entries[0], 'mens'),)
    assert endings.matches('m') == ()


def test_the_miner_keeps_only_an_ending_its_attestations_agree_on(tmp_path: Path) -> None:
    """Two attestations of the same ending and the same lengths are written out."""
    index = _index(tmp_path / 'index.sqlite', MINER_FORMS, MINER_LEMMAS)
    path = tmp_path / 'endings.toml'
    assert mine_endings(index, path, minimum=2) == 1
    assert mine_endings(index, tmp_path / 'strict.toml', minimum=3) == 0
    assert mine_endings(index, tmp_path / 'short.toml', minimum=2) == 1
    endings = load_endings(path)
    assert endings.entries[0].text == 'a'
    assert endings.entries[0].count == 2
    assert endings.entries[0].lengths == (Length.SHORT,)


def test_a_form_whose_lemma_is_the_whole_form_is_skipped(tmp_path: Path) -> None:
    """A form identical to its lemma has no ending to mine."""
    forms = [('mensa', 'mensa', 'mensa', 'noun', 'x', 'wiktionary')]
    index = _index(tmp_path / 'index.sqlite', forms, ['mensa'])
    assert mine_endings(index, tmp_path / 'endings.toml', minimum=1) == 0


def test_an_ending_longer_than_six_letters_is_skipped(tmp_path: Path) -> None:
    """An ending over six letters is not a paradigm's ending."""
    forms = [('abcdefghij', 'abcdefghij', 'abc', 'noun', 'x', 'wiktionary')]
    index = _index(tmp_path / 'index.sqlite', forms, ['abc'])
    assert mine_endings(index, tmp_path / 'endings.toml', minimum=1) == 0


def test_a_form_with_no_vowel_left_is_skipped(tmp_path: Path) -> None:
    """A form whose remaining letters state no vowel has no lengths to record."""
    forms = [('patrem', 'patrem', 'patre', 'noun', 'x', 'wiktionary')]
    index = _index(tmp_path / 'index.sqlite', forms, ['patre'])
    assert mine_endings(index, tmp_path / 'endings.toml', minimum=1) == 0


def test_a_derivation_projects_the_lemma_and_the_ending() -> None:
    """The stem's lengths come from the lemma and the rest from the ending."""
    lexicon = Lexicon({'pater': (_reading((Length.LONG, Length.SHORT)),)})
    endings = Endings(
        entries=(Ending(text='a', lengths=(Length.SHORT,), pos=frozenset(), count=20, source='x'),)
    )
    derived = derive('patera', lexicon, endings, ['pater'])
    assert derived
    assert derived[0].lengths == (Length.LONG, Length.SHORT, Length.SHORT)
    assert derived[0].source == 'morphology'
    assert derived[0].provisional


def test_a_derivation_with_a_short_reading_is_skipped() -> None:
    """A lemma reading with fewer lengths than the stem has vowels cannot project."""
    lexicon = Lexicon({'pater': (_reading((Length.LONG,)),)})
    endings = Endings(
        entries=(Ending(text='a', lengths=(Length.SHORT,), pos=frozenset(), count=20, source='x'),)
    )
    assert derive('patera', lexicon, endings, ['pater']) == ()


def test_a_stem_shorter_than_the_minimum_is_not_used() -> None:
    """A two-letter stem would match too much, so the derivation stops before it."""
    lexicon = Lexicon({'pater': (_reading((Length.LONG, Length.SHORT)),)})
    endings = Endings(
        entries=(
            Ending(
                text='ter',
                lengths=(Length.SHORT,),
                pos=frozenset(),
                count=20,
                source='x',
            ),
        )
    )
    assert derive('pater', lexicon, endings, ['pater']) == ()


def test_a_derivation_respects_the_part_of_speech() -> None:
    """An ending that states its part of speech ignores a reading of another one."""
    lexicon = Lexicon({'pater': (_reading((Length.LONG, Length.SHORT), pos='verb'),)})
    endings = Endings(
        entries=(
            Ending(
                text='a',
                lengths=(Length.SHORT,),
                pos=frozenset({'noun'}),
                count=20,
                source='x',
            ),
        )
    )
    assert derive('patera', lexicon, endings, ['pater']) == ()


def test_a_derivation_stops_at_the_maximum() -> None:
    """More than eight readings are trimmed to the maximum."""
    lexicon = Lexicon(
        {
            f'pater{index}': (_reading((Length.LONG, Length.SHORT)),)
            for index in range(10)
        }
    )
    endings = Endings(
        entries=(Ending(text='a', lengths=(Length.SHORT,), pos=frozenset(), count=20, source='x'),)
    )
    lemmas = [f'pater{index}' for index in range(10)]
    assert len(derive('patera', lexicon, endings, lemmas)) == 8


def test_the_builder_writes_derived_readings_and_a_manifest(tmp_path: Path) -> None:
    """A key the lexicon is silent on is derived, written and hashed."""
    index = _index(tmp_path / 'index.sqlite', FORMS, LEMMAS)
    lexicon_path = _lexicon(tmp_path / 'lexicon.jsonl', 'pater')
    out = tmp_path / 'out'
    manifest = build_morphology(
        index, lexicon_path, _endings(tmp_path / 'endings.toml'), out, vocabulary=['patera']
    )
    assert manifest.entries == 1
    assert manifest.readings == 1
    assert manifest.strata == {}
    payload = json.loads((out / MANIFEST_NAME).read_text(encoding='utf-8'))
    assert payload['schema'] == SCHEMA_VERSION
    assert payload['counts'] == {'keys': 1, 'readings': 1}
    morphology = Morphology.load(out / MORPHOLOGY_NAME)
    assert morphology.readings('patera')


def test_the_builder_records_what_it_skipped(tmp_path: Path) -> None:
    """A known key and a key with no derivation are counted, not written."""
    index = _index(tmp_path / 'index.sqlite', FORMS, LEMMAS)
    lexicon_path = _lexicon(tmp_path / 'lexicon.jsonl', 'patera')
    out = tmp_path / 'out'
    manifest = build_morphology(
        index,
        lexicon_path,
        _endings(tmp_path / 'endings.toml'),
        out,
        vocabulary=['patera', 'absent'],
    )
    assert manifest.entries == 0
    assert manifest.strata == {'already_known': 1, 'no_derivation': 1}
    assert (
        build_morphology(
            index,
            lexicon_path,
            _endings(tmp_path / 'endings.toml'),
            tmp_path / 'blank',
            vocabulary=[''],
        ).entries
        == 0
    )
