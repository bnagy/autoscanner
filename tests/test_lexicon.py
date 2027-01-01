"""The lexicon artefact: what it says about a form, and what it leaves to the rules."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from autoscanner.corpus.lexicon import (
    LEXICON_NAME,
    MANIFEST_NAME,
    build_lexicon,
    form_lengths,
    key_of,
    lewis_short_lengths,
)
from autoscanner.quantity import Length, Lexicon


def _index(path: Path) -> Path:
    """Write a small index with the schema the builder expects.

    Args:
        path: Where to write the SQLite database.

    Returns:
        The path written.
    """
    connection = sqlite3.connect(path)
    connection.execute(
        'CREATE TABLE forms (key TEXT, form TEXT, lemma TEXT, pos TEXT, tags TEXT, source TEXT)'
    )
    rows = [
        ('mensa', 'mēnsa', 'mensa', 'noun', 'nominative+singular', 'wiktionary'),
        ('mensa', 'mēnsā', 'mensa', 'noun', 'ablative+singular', 'wiktionary'),
        ('mensa', 'mēnsa', 'mensus', 'verb', 'participle+feminine', 'wiktionary'),
        ('patris', 'patris', 'pater', 'noun', 'genitive+singular', 'wiktionary'),
        ('silua', 'silua', 'silva', 'noun', 'nominative+singular', 'wiktionary'),
    ]
    connection.executemany('INSERT INTO forms VALUES (?, ?, ?, ?, ?, ?)', rows)
    connection.commit()
    connection.close()
    return path


def test_a_form_gives_one_length_per_vowel_slot() -> None:
    """A macron marks a long vowel, its absence a short one, and both marks mean doubt.

    A printed `v` or `j` folds to a vowel letter and leaves a slot with no evidence in it,
    because the division decides whether that slot is a nucleus.
    """
    assert form_lengths('mensa') == ('short', 'short')
    assert form_lengths('mēnsā') == ('long', 'long')
    assert form_lengths('hī̆rsūta') == ('unk', 'long', 'short')
    assert form_lengths('quae') == ('short', 'short')
    assert form_lengths('abavus') == ('short', 'short', 'unk', 'short')
    assert form_lengths('abauus') == ('short', 'short', 'short', 'short')


def test_the_key_normalises_as_the_analyser_does() -> None:
    """The key is the string the analyser compares on, which is what makes an entry findable."""
    assert key_of('silvae') == 'siluae'
    assert key_of('jam') == 'iam'
    assert key_of('Aenēās,') == 'aeneas'


def test_the_builder_writes_a_lexicon_and_a_manifest(tmp_path: Path) -> None:
    """The artefact loads through the same reader the analyser uses, and the manifest hashes it."""
    index = _index(tmp_path / 'index.sqlite')
    out = tmp_path / 'lexicon'
    manifest = build_lexicon(index, out)
    assert manifest.entries == 3
    assert manifest.readings >= 3
    payload = json.loads((out / MANIFEST_NAME).read_text(encoding='utf-8'))
    assert payload['counts']['keys'] == manifest.entries
    assert payload['artefact']['sha256'] == manifest.artefact_sha256
    lexicon = Lexicon.load(out / LEXICON_NAME)
    readings = lexicon.readings('mensa')
    assert {reading.lengths for reading in readings} == {
        (Length.LONG, Length.SHORT),
        (Length.LONG, Length.LONG),
    }
    assert {reading.pos for reading in readings} == {'noun', 'verb'}


def test_a_vocabulary_restricts_what_is_built(tmp_path: Path) -> None:
    """Only the keys asked for are written, and a key with no reading is left out."""
    index = _index(tmp_path / 'index.sqlite')
    out = tmp_path / 'lexicon'
    manifest = build_lexicon(index, out, vocabulary=['patris', 'absent'])
    assert manifest.entries == 1
    lexicon = Lexicon.load(out / LEXICON_NAME)
    assert lexicon.readings('patris')
    assert not lexicon.readings('absent')


def test_a_lewis_and_short_headword_states_both_lengths() -> None:
    """A macron is long, a breve short, and an unmarked vowel unknown rather than short."""
    assert lewis_short_lengths('būcĭna') == ('long', 'short', 'unk')
    assert lewis_short_lengths('ăbȳdos') == ('short', 'long', 'unk')
    assert lewis_short_lengths('bulla') == ('unk', 'unk')


def test_the_builder_merges_lewis_and_short_with_it(tmp_path: Path) -> None:
    """The dictionary's readings come first, so they can outrank the index's."""
    index = _index(tmp_path / 'index.sqlite')
    xml = tmp_path / 'ls.xml'
    xml.write_text(
        '<entryFree><orth extent="full" lang="la">mēnsa</orth></entryFree>',
        encoding='utf-8',
    )
    out = tmp_path / 'lexicon'
    manifest = build_lexicon(index, out, vocabulary=['mensa'], lewis_short=xml)
    lexicon = Lexicon.load(out / LEXICON_NAME)
    readings = lexicon.readings('mensa')
    assert readings[0].source == 'lewis-short'
    assert readings[0].lengths == (Length.LONG, Length.UNKNOWN)
    assert any(reading.source == 'wiktionary' for reading in readings)
    assert manifest.lexical == xml


def test_form_of_pages_do_not_supply_lexicon_support(tmp_path: Path) -> None:
    """A Wiktionary page for an inflected form is not a reading of the lemma."""
    connection = sqlite3.connect(tmp_path / 'index.sqlite')
    connection.execute(
        'CREATE TABLE forms (key TEXT, form TEXT, lemma TEXT, pos TEXT, tags TEXT, source TEXT)'
    )
    connection.executemany(
        'INSERT INTO forms VALUES (?, ?, ?, ?, ?, ?)',
        [
            ('sissem', 'sīssem', 'sino', 'verb', 'conjugation', 'conjugation'),
            ('desissem', 'dēsīssem', 'desissem', 'verb', 'canonical', 'form-of'),
        ],
    )
    connection.commit()
    connection.close()
    out = tmp_path / 'lexicon'
    build_lexicon(tmp_path / 'index.sqlite', out, vocabulary=['sissem', 'desissem'])
    lexicon = Lexicon.load(out / LEXICON_NAME)
    assert lexicon.readings('sissem')
    assert lexicon.readings('desissem') == ()


def test_missing_future_participle_declensions_are_derived(tmp_path: Path) -> None:
    """Declined forms missing from the index are generated from an attested -urus participle."""
    connection = sqlite3.connect(tmp_path / 'index.sqlite')
    connection.execute(
        'CREATE TABLE forms (key TEXT, form TEXT, lemma TEXT, pos TEXT, tags TEXT, source TEXT)'
    )
    connection.executemany(
        'INSERT INTO forms VALUES (?, ?, ?, ?, ?, ?)',
        [
            ('sonaturus', 'sonātūrus', 'sono', 'verb', 'active+future+participle', 'conjugation'),
            ('turus', 'tūrus', 'turus', 'noun', 'nominative+singular', 'conjugation'),
        ],
    )
    connection.commit()
    connection.close()
    out = tmp_path / 'lexicon'
    manifest = build_lexicon(tmp_path / 'index.sqlite', out)
    lexicon = Lexicon.load(out / LEXICON_NAME)
    assert manifest.entries > 1
    neuter = lexicon.readings('sonaturum')
    assert any(
        reading.lemma == 'sonaturus'
        and reading.pos == 'verb'
        and reading.lengths == (Length.SHORT, Length.LONG, Length.LONG, Length.SHORT)
        and 'neuter+nominative+singular' in reading.tags
        for reading in neuter
    )
    assert any(
        reading.lengths == (Length.SHORT, Length.LONG, Length.LONG, Length.LONG)
        and 'ablative+feminine+singular' in reading.tags
        for reading in lexicon.readings('sonatura')
    )
    assert lexicon.readings('sonaturorum')
    assert lexicon.readings('turum') == ()


def test_the_parser_takes_one_headword_per_entry(tmp_path: Path) -> None:
    """An entry's main headword is read, and a variant inside it is not a second entry."""
    index = _index(tmp_path / 'index.sqlite')
    xml = tmp_path / 'ls.xml'
    xml.write_text(
        '<entryFree><orth lang="la">būcĭna</orth> (not <orth lang="la">buccĭna</orth>)</entryFree>'
        '<entryFree><orth lang="la">ab-ĭgo</orth></entryFree>',
        encoding='utf-8',
    )
    out = tmp_path / 'lexicon'
    build_lexicon(index, out, vocabulary=['bucina', 'abigo'], lewis_short=xml)
    lexicon = Lexicon.load(out / LEXICON_NAME)
    assert [r.lemma for r in lexicon.readings('bucina') if r.source == 'lewis-short'] == ['būcĭna']
    assert not lexicon.readings('abigo')


def test_punctuation_contributes_no_vowel_slot() -> None:
    """A hyphen between letters is skipped, not counted as a vowel."""
    assert form_lengths('mēn-sa') == ('long', 'short')


def test_a_breve_is_short() -> None:
    """A breve is evidence of a short vowel, and a macron and breve together are doubt."""
    assert form_lengths('bŭlla') == ('short', 'short')


def test_the_dictionary_skips_a_non_letter() -> None:
    """Punctuation in a headword is skipped; only its one vowel leaves a slot."""
    assert lewis_short_lengths('ab-c') == ('unk',)


def test_the_dictionary_folds_v_and_j_to_unknown_slots() -> None:
    """A consonantal spelling leaves a slot with no length evidence."""
    assert lewis_short_lengths('vj') == ('unk', 'unk')


def test_an_entry_without_a_headword_is_skipped(tmp_path: Path) -> None:
    """An entry with no `<orth>` contributes no reading."""
    index = _index(tmp_path / 'index.sqlite')
    xml = tmp_path / 'ls.xml'
    xml.write_text('<entryFree>no headword</entryFree>', encoding='utf-8')
    out = tmp_path / 'lexicon'
    build_lexicon(index, out, vocabulary=['mensa'], lewis_short=xml)
    assert Lexicon.load(out / LEXICON_NAME).readings('mensa')


def test_a_one_letter_headword_is_skipped(tmp_path: Path) -> None:
    """A one-letter key is too short to be a dictionary entry."""
    index = _index(tmp_path / 'index.sqlite')
    xml = tmp_path / 'ls.xml'
    xml.write_text('<entryFree><orth lang="la">a</orth></entryFree>', encoding='utf-8')
    out = tmp_path / 'lexicon'
    build_lexicon(index, out, vocabulary=['a'], lewis_short=xml)
    assert not Lexicon.load(out / LEXICON_NAME).readings('a')


def test_a_headword_with_no_vowel_is_skipped(tmp_path: Path) -> None:
    """A headword with no vowel letter has no lengths to record."""
    index = _index(tmp_path / 'index.sqlite')
    xml = tmp_path / 'ls.xml'
    xml.write_text('<entryFree><orth lang="la">bcd</orth></entryFree>', encoding='utf-8')
    out = tmp_path / 'lexicon'
    build_lexicon(index, out, vocabulary=['bcd'], lewis_short=xml)
    assert not Lexicon.load(out / LEXICON_NAME).readings('bcd')


def test_an_empty_vocabulary_key_is_skipped(tmp_path: Path) -> None:
    """An empty key in the vocabulary list is not looked up."""
    index = _index(tmp_path / 'index.sqlite')
    out = tmp_path / 'lexicon'
    manifest = build_lexicon(index, out, vocabulary=['', 'mensa'])
    assert manifest.entries == 1
