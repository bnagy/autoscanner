"""The domain model round-trips and flattens as documented."""

from __future__ import annotations

from pathlib import Path

from autoscanner.corpus.hypotactic import read_document
from autoscanner.model import Feature, Line, Weight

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
