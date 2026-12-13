"""Weights as the letters a template is written in."""

from __future__ import annotations

from autoscanner.marks import gold_marks, mark_of, marks_of
from autoscanner.model import Line, Segment, Syllable, Weight, Word


def test_a_weight_is_one_letter() -> None:
    """A heavy syllable is `S`; every other weight is `w`."""
    assert mark_of(Weight.LONG) == 'S'
    assert mark_of(Weight.SHORT) == 'w'
    assert mark_of(Weight.UNKNOWN) == 'w'


def test_a_weight_sequence_is_the_letters() -> None:
    """The comparison key is the letters in order, and an empty sequence is empty."""
    assert marks_of((Weight.LONG, Weight.SHORT)) == 'Sw'
    assert marks_of(()) == ''


def test_gold_drops_the_elided_syllable() -> None:
    """A syllable gold does not weigh is not in the verse's weight sequence."""
    line = Line(
        index=0,
        number='1',
        meter='hexameter',
        segments=(
            Segment(
                speaker='',
                words=(
                    Word(
                        text='a',
                        syllables=(
                            Syllable(text='a', weight=Weight.LONG),
                            Syllable(text='a', weight=Weight.UNKNOWN),
                        ),
                    ),
                ),
            ),
        ),
    )
    assert gold_marks(line) == 'S'
