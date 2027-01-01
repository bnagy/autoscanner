"""The audit charges the corpus price for the vowel pairs a parse actually takes."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import audit  # type: ignore[import-not-found]
from lattice import Option, Token  # type: ignore[import-not-found]

from autoscanner.model import Weight
from autoscanner.nuclei import Nuclei, NucleusPair


def test_the_gu_onset_is_not_a_vowel_pair() -> None:
    """`lin|gua` pays nothing for `ua`, because the `u` of `ngu` is an onset feature."""
    nuclei = Nuclei(
        {
            ('ua', False, True, ''): NucleusPair(
                letters='ua',
                final=True,
                tokens=100,
                joined=100,
                heavy=100,
                light=0,
            )
        }
    )
    token = Token(
        text='lingua',
        letters='lingua',
        onset='l',
        soft=False,
        elidable=True,
        est=False,
    )
    option = Option(
        weights=(Weight.LONG, Weight.SHORT),
        syllables=('lin', 'gua'),
        cost=0,
        cuts=(3,),
        rules=(),
    )
    assert audit.pair_cost(token, option, nuclei) == 0
