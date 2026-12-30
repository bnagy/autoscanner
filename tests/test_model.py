"""The domain model round-trips and flattens as documented."""

from __future__ import annotations

from pathlib import Path

from autoscanner.corpus.hypotactic import read_document
from autoscanner.model import Feature, Line, Poem, Provenance, Weight, canonical_title

FIXTURE = Path(__file__).parent / 'fixtures' / 'author.json'


def test_line_round_trips() -> None:
    """A line survives a round trip through its mapping form."""
    document = read_document(FIXTURE)
    line = document.poems[0].lines[0]
    assert Line.from_dict(line.as_dict()) == line


def test_words_span_segments() -> None:
    """A line's words are the concatenation of its segments' words."""
    document = read_document(FIXTURE)
    drama = next(poem for poem in document.poems if poem.work == 'Fabula')
    line = drama.lines[0]
    assert [word.text for word in line.words] == ['In', 'faciem', 'Mī']


def test_syllables_carry_weight_and_features() -> None:
    """Weights, resolutions and features arrive on the syllable."""
    document = read_document(FIXTURE)
    line = document.poems[0].lines[0]
    first, second = line.words[0].syllables
    assert (first.weight, second.weight) == (Weight.LONG, Weight.SHORT)
    assert Feature.HIATUS not in first.features


def test_a_poem_round_trips() -> None:
    """A poem survives a round trip through its mapping form."""
    poem = read_document(FIXTURE).poems[0]
    assert Poem.from_dict(poem.as_dict()) == poem


def test_provenance_round_trips() -> None:
    """A provenance record survives a round trip through its mapping form."""
    provenance = read_document(FIXTURE).provenance
    assert Provenance.from_dict(provenance.as_dict()) == provenance


def test_canonical_title_uses_work_book_and_poem_number() -> None:
    """The syntax-danger title names the work, optional book and poem number."""
    assert canonical_title('Odes', '1', '1') == 'Odes 1.1'
    assert canonical_title('Odes', '1', '') == 'Odes 1'
    assert canonical_title('Poems', None, '64') == 'Poems 64'
    assert canonical_title('Satires 1', None, '1') == 'Satires 1.1'
    assert canonical_title('Appendix Vergiliana', None, '', 'AETNA') == 'AETNA'
    assert canonical_title('AETNA', None, '') == 'AETNA'
