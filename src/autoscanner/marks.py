"""Weights as the letters a template is written in.

A meter is written over three symbols: `S` for a heavy syllable, `w` for a light one and `x` for an
anceps that admits either. The same letters are used to compare a scansion with an oracle, to key a
rendering, and to state a definition, so the conversion lives in one place rather than in each
caller's own comprehension.

Gold marks an elided syllable with neither letter, because the syllable is not in the verse's weight
sequence at all. `gold_marks` therefore drops those and `marks_of` does not, which is the only
difference between reading a scansion and reading the oracle it is compared with.
"""

from __future__ import annotations

from collections.abc import Iterable

from autoscanner.model import Line, Weight


def mark_of(weight: Weight) -> str:
    """Return the letter a weight is written as.

    Args:
        weight: The weight of one syllable.

    Returns:
        ``S`` for a heavy syllable and ``w`` for a light one.
    """
    return 'S' if weight is Weight.LONG else 'w'


def marks_of(weights: Iterable[Weight]) -> str:
    """Return a weight sequence as the letters the comparison uses.

    Args:
        weights: The weights of a line's syllables.

    Returns:
        ``S`` for a heavy syllable and ``w`` for a light one.
    """
    return ''.join(mark_of(weight) for weight in weights)


def gold_marks(line: Line) -> str:
    """Return the weight sequence gold gives a line, with elided syllables dropped.

    Args:
        line: The verse.

    Returns:
        The sequence, as ``S`` and ``w``.
    """
    return ''.join(
        mark_of(syllable.weight)
        for word in line.words
        for syllable in word.syllables
        if syllable.weight in (Weight.LONG, Weight.SHORT)
    )
