"""The record spells a syllable with the role it was read with."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

from lattice import _spelt  # type: ignore[import-not-found]


def test_a_consonant_i_is_j() -> None:
    """An onset i is a consonant and prints as j."""
    assert _spelt('i') == 'j'
    assert _spelt('bi') == 'bj'


def test_a_consonant_u_is_v_unless_the_spelling_keeps_u() -> None:
    """`qu` and the labiovelar `gu` keep the u; any other consonant u prints v."""
    assert _spelt('diu') == 'djv'
    assert _spelt('qu') == 'qu'
    assert _spelt('cu') == 'cv'
    assert _spelt('su') == 'sv'
    assert _spelt('gu') == 'gu'
    assert _spelt('hu') == 'hv'
