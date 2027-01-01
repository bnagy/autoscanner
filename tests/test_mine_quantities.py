"""The quantity miner excludes syllables before `x` from vowel-length evidence."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import mine_quantities  # type: ignore[import-not-found]


def _record(words: list[dict[str, object]]) -> str:
    """Return one minimal gold record with *words* on its line.

    Args:
        words: The word records, each with ``text`` and ``syllables``.

    Returns:
        The record as one JSON line.
    """
    return json.dumps(
        {
            'poem': {'author': 'Test', 'work': 'Poem'},
            'line': {'segments': [{'words': words}]},
        }
    )


def _word(text: str, *syllables: tuple[str, str]) -> dict[str, object]:
    """Return a gold word record built from syllable text and weight pairs.

    Args:
        text: The word as printed.
        *syllables: One ``(syllable_text, weight)`` pair per syllable.

    Returns:
        The gold word record.
    """
    return {
        'text': text,
        'syllables': [{'text': part, 'weight': weight} for part, weight in syllables],
    }


def test_a_syllable_before_x_is_not_clean_length_evidence(tmp_path: Path) -> None:
    """Gold's `a|xis` and `U|li|xei` do not record long vowels before `x`."""
    lines = [
        _record(
            [
                _word('axis', ('a', 'long'), ('xis', 'short')),
                _word('ulixei', ('U', 'short'), ('li', 'long'), ('xe', 'short'), ('i', 'long')),
                _word('gaza', ('ga', 'long'), ('za', 'short')),
                _word('amat', ('a', 'short'), ('mat', 'long')),
            ]
        ),
        _record(
            [
                _word('rosa', ('ro', 'long'), ('sa', 'short')),
                _word('Zacynthus', ('Zac', 'long'), ('yn', 'short'), ('thus', 'long')),
            ]
        ),
    ]
    (tmp_path / 'gold.jsonl').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    counts, _tokens = mine_quantities.mine(tmp_path, None)
    assert ('axis', 0, 'long') not in counts
    assert ('ulixei', 1, 'long') not in counts
    assert ('gaza', 0, 'long') not in counts
    assert ('ulixei', 0, 'short') in counts
    assert ('amat', 0, 'short') in counts
    assert ('rosa', 1, 'short') in counts
