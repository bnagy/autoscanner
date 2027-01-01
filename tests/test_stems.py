"""Stem prefixes read from the inflection table for fallback readings."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import reader  # type: ignore[import-not-found]

from autoscanner.quantity import Length, Lexicon, Reading


def _reading(lemma: str, pos: str, tags: tuple[str, ...] = ()) -> Reading:
    """Return a minimal Wiktionary reading for one form.

    Args:
        lemma: The lemma the form belongs to.
        pos: The lemma's part of speech.
        tags: The form's morphology tags.

    Returns:
        A reading with one placeholder vowel length.
    """
    return Reading(
        lemma=lemma, pos=pos, tags=tags, lengths=(Length.UNKNOWN,), source='wiktionary'
    )


def test_stems_come_from_the_inflection_table_but_skip_degenerate_prefixes() -> None:
    """Alternative-only forms do not shorten a stem, and a one-vowel prefix is not a stem."""
    lexicon = Lexicon(
        {
            'nereia': (_reading('Nereius', 'adj'),),
            'nereiae': (_reading('Nereius', 'adj'),),
            'nereium': (_reading('Nereius', 'adj'),),
            'nereius': (_reading('Nereius', 'adj'),),
            'ulixes': (_reading('Ulixes', 'name'),),
            'ulixis': (_reading('Ulixes', 'name'),),
            'ulysses': (_reading('Ulixes', 'name', ('alternative',)),),
            'rus': (_reading('rus', 'noun'),),
            'ruris': (_reading('rus', 'noun'),),
        }
    )
    stems = reader._stems_of(lexicon)
    assert stems['nereius|adj'] == 'nerei'
    assert stems['ulixes|name'] == 'ulix'
    assert 'rus|noun' not in stems
