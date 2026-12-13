"""The reader handles both nesting shapes and the corpus's marks."""

from __future__ import annotations

from pathlib import Path

import pytest

from autoscanner.corpus.hypotactic import read_document, sha256_of
from autoscanner.model import LineFlag, Resolution, Weight

FIXTURE = Path(__file__).parent / 'fixtures' / 'author.json'


def test_reads_both_nesting_shapes() -> None:
    """Works with and without a book level are both read."""
    document = read_document(FIXTURE)
    assert document.author == 'Testius'
    assert len(document.poems) == 4
    assert [poem.work for poem in document.poems] == ['Carmina'] * 3 + ['Fabula']
    assert document.poems[3].subwork == 'Fabula 1'
    assert document.poems[0].subwork is None


def test_provenance_records_the_file() -> None:
    """Every document carries the file it came from and that file's digest."""
    document = read_document(FIXTURE)
    assert document.provenance.source_file == 'author.json'
    assert document.provenance.source_sha256 == sha256_of(FIXTURE)


def test_line_numbers_are_labels_not_keys() -> None:
    """Indices are positional, so repeated numbers remain distinguishable."""
    document = read_document(FIXTURE)
    drama = document.poems[3]
    assert [line.index for line in drama.lines] == [0, 1, 2]
    assert [line.number for line in drama.lines] == ['a1', 'a2', 'a3']


def test_poem_and_line_meters_are_both_kept() -> None:
    """An elegy poem keeps its group label and its verses keep their own."""
    document = read_document(FIXTURE)
    elegy = document.poems[1]
    assert elegy.meter == 'elegy'
    assert [line.meter for line in elegy.lines] == ['hexameter', 'pentameter']


def test_segments_keep_speakers_and_resolution() -> None:
    """Speakers and resolved pairs survive the read."""
    document = read_document(FIXTURE)
    line = document.poems[3].lines[0]
    assert [segment.speaker for segment in line.segments] == ['SOS', 'MERC']
    resolutions = [s.resolution for s in line.words[1].syllables]
    assert resolutions == [Resolution.FIRST, Resolution.SECOND, Resolution.NONE]


def test_structure_keys_are_captured() -> None:
    """Positional keys are captured generically."""
    document = read_document(FIXTURE)
    assert dict(document.poems[2].lines[0].structure) == {'stanza': '1'}
    assert dict(document.poems[3].lines[0].structure) == {'scene': '1'}


def test_flags_are_derived_from_what_the_source_marks() -> None:
    """An uncertain meter and a hypermetric syllable set the line's flags."""
    document = read_document(FIXTURE)
    lines = document.poems[3].lines
    assert LineFlag.INCERTUM in lines[1].flags
    assert LineFlag.HYPERMETRIC in lines[2].flags
    assert lines[0].flags == ()


def test_unknown_weight_is_kept() -> None:
    """An unquantified syllable is retained rather than rejected."""
    document = read_document(FIXTURE)
    syllable = document.poems[3].lines[1].words[0].syllables[0]
    assert syllable.weight is Weight.UNKNOWN


def _write(path: Path, body: str) -> Path:
    """Write a small JSON corpus and return its path."""
    path.write_text(body, encoding='utf-8')
    return path


def test_a_file_needs_exactly_one_author(tmp_path: Path) -> None:
    """A file with two author mappings is refused rather than guessed at."""
    path = _write(tmp_path / 'two.json', '{"A": {}, "B": {}}')
    with pytest.raises(ValueError, match='expected one author'):
        read_document(path)


def test_a_work_that_is_not_a_mapping_is_skipped(tmp_path: Path) -> None:
    """A work key whose value is a string contributes no poems."""
    path = _write(tmp_path / 'work.json', '{"A": {"Work": "not a mapping"}}')
    assert read_document(path).poems == ()


def test_a_book_level_list_is_read(tmp_path: Path) -> None:
    """A work whose books are lists of poems is read, with the book as the subwork."""
    path = _write(
        tmp_path / 'books.json',
        '{"A": {"Work": {"Book 1": [{"poem number": "1", "poems": [{"line number": "1"}]}]}}}',
    )
    poem = read_document(path).poems[0]
    assert poem.subwork == 'Book 1'
    assert poem.number == '1'


def test_a_poems_value_that_is_not_a_list_is_skipped(tmp_path: Path) -> None:
    """A `poems` key holding a string contributes nothing."""
    path = _write(tmp_path / 'poems.json', '{"A": {"Work": {"poems": "not a list"}}}')
    assert read_document(path).poems == ()


def test_a_poem_that_is_not_a_mapping_is_skipped(tmp_path: Path) -> None:
    """A list holding a string is not a list of poems."""
    path = _write(tmp_path / 'list.json', '{"A": {"Work": {"poems": ["not a mapping"]}}}')
    assert read_document(path).poems == ()


def test_a_poem_without_a_meter_has_an_empty_one(tmp_path: Path) -> None:
    """A poem that names no meter still reads, with an empty label."""
    path = _write(tmp_path / 'meter.json', '{"A": {"Work": {"poems": [{"poem number": "1"}]}}}')
    assert read_document(path).poems[0].meter == ''


def test_a_poem_without_content_has_no_lines(tmp_path: Path) -> None:
    """A poem whose content key holds no list has no lines."""
    path = _write(
        tmp_path / 'content.json', '{"A": {"Work": {"poems": [{"poem number": "1"}]}}}'
    )
    assert read_document(path).poems[0].lines == ()
