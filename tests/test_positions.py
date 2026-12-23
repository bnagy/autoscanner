"""The stated position exceptions record the five light cases before gl."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import positions  # type: ignore[import-not-found]

from autoscanner.model import Weight


def test_the_five_gl_light_exceptions_are_stated() -> None:
    """The exceptions carry the light syllable for each of the five corpus tokens."""
    table = positions.Positions.load(Path('knowledge/exceptions.toml'))
    expected = {
        'anaglypta': 'na',
        'deglupta': 'de',
        'neglegentiam': 'ne',
        'neglexit': 'ne',
        'reglutina': 're',
    }
    assert {key: entry.syllable for key, entry in table.entries.items()} == expected
    assert all(entry.weight is Weight.SHORT for entry in table.entries.values())
