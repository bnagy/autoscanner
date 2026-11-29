"""The reader handles both nesting shapes and the corpus's marks."""

from __future__ import annotations

from pathlib import Path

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
