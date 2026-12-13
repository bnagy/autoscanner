"""A line shape is inferred from the weights a corpus states, and its exceptions are counted."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

import pytest

from autoscanner.infer import (
    ACCEPT,
    CUSTOMARY,
    Shape,
    best_grouping,
    groupings,
    infer,
    misfits,
    pattern_for,
    study,
    symbol_for,
    weights_of,
    word_ends,
)
from autoscanner.model import Line

WEIGHTS = {'S': 'long', 'w': 'short', 'e': 'elided', '?': 'unk'}


def _line(pattern: str, words: Sequence[int] | None = None, index: int = 0) -> Line:
    """Return a gold line built from a weight string and the syllables in each word.

    Args:
        pattern: One character per syllable, `S`, `w`, `e` for elided or `?` for unknown.
        words: How many syllables each word holds, or None for one word per syllable.
        index: The line's identity.

    Returns:
        The line, as the gold reader would have returned it.

    Raises:
        AssertionError: If the word lengths do not cover the syllables.
    """
    counts = list(words) if words is not None else [1] * len(pattern)
    assert sum(counts) == len(pattern), 'the words must cover every syllable'
    built = []
    at = 0
    for count in counts:
        syllables = [
            {
                'text': 'a',
                'weight': WEIGHTS[pattern[at + offset]],
                'resolution': '',
                'features': [],
                'raw_features': '',
            }
            for offset in range(count)
        ]
        built.append({'text': 'a', 'syllables': syllables})
        at += count
    return Line.from_dict(
        {
            'index': index,
            'number': str(index),
            'meter': 'test',
            'segments': [{'speaker': '', 'words': built}],
            'structure': [],
            'flags': [],
        }
    )


def test_weights_drop_the_elided_syllables() -> None:
    """An elided syllable adds no length to the verse."""
    assert weights_of(_line('SwSe')) == ('S', 'w', 'S')


def test_weights_refuse_an_unknown_weight() -> None:
    """A weight the corpus does not state cannot be placed."""
    assert weights_of(_line('Sw?')) is None


def test_word_ends_count_live_syllables() -> None:
    """A word's end is where its syllables run out, and an elided word leaves none behind."""
    assert word_ends(_line('SSwS', (2, 2))) == (2,)
    assert word_ends(_line('SSwSe', (2, 2, 1))) == (2, 4)


def test_groupings_offer_every_way_to_fill_the_positions() -> None:
    """A position takes one syllable, or two lights."""
    assert (('S',), ('w',)) in groupings('Sw', 2)
    assert (('S',), ('w', 'w')) in groupings('Sww', 2)
    assert groupings('S', 2) == ()


def test_a_pair_must_be_two_lights() -> None:
    """A heavy syllable is never half of a resolved position."""
    assert all(realised != ('S', 'S') for grouping in groupings('SSS', 2) for realised in grouping)


def test_every_symbol_accepts_only_what_it_states() -> None:
    """The four symbols admit the table in the note and nothing else."""
    heavy, light, pair = ('S',), ('w',), ('w', 'w')
    assert misfits(('S',), (heavy,)) == 0
    assert misfits(('S',), (light,)) == 1
    assert misfits(('w',), (light,)) == 0
    assert misfits(('R',), (pair,)) == 0
    assert misfits(('R',), (light,)) == 1
    assert misfits(('x',), (heavy,)) == 0
    assert misfits(('x',), (pair,)) == 1


def test_the_narrowest_symbol_wins_a_tie() -> None:
    """A position the lines never vary is stated as the weight it takes."""
    assert symbol_for(Counter({('S',): 4})) == 'S'
    assert symbol_for(Counter({('w',): 4})) == 'w'
    assert symbol_for(Counter({('S',): 2, ('w',): 2})) == 'x'
    assert symbol_for(Counter({('S',): 2, ('w', 'w'): 2})) == 'R'


def test_the_symbol_that_loses_least_wins_where_no_symbol_fits() -> None:
    """Where every symbol loses a line, the one that loses the fewest is taken."""
    assert symbol_for(Counter({('S',): 5, ('w',): 1, ('w', 'w'): 5})) == 'R'


def test_pattern_for_reads_a_position_at_a_time() -> None:
    """The pattern is the best symbol at each position, independently."""
    found = ((('S',), ('w',)), (('S',), ('S',)))
    assert pattern_for(found, 2) == ('S', 'x')


def test_the_best_grouping_is_the_one_that_fits() -> None:
    """A line with a pair is grouped where the pattern can take it."""
    assert best_grouping(('S', 'R'), 'Sww', 2) == (('S',), ('w', 'w'))
    assert best_grouping(('S', 'R'), 'Sw', 2) == (('S',), ('w',))
    assert best_grouping(('S',), 'Sww', 1) is None


def test_study_recovers_a_planted_pattern() -> None:
    """A pattern put into synthetic lines comes back with its exceptions counted."""
    lines = [_line('SSwS', index=number) for number in range(10)]
    lines += [_line('wSwS', index=100 + number) for number in range(2)]
    shape = study(lines)
    assert shape is not None
    assert shape.positions == 4
    assert shape.pattern == ('x', 'S', 'w', 'S')
    assert shape.loss == 0
    assert shape.lines == 12
    assert shape.trials[4] == 0


def test_a_corpus_with_no_lines_has_no_shape() -> None:
    """A study over no lines has no shape to report."""
    assert study([]) is None


def test_a_resolution_is_found_and_tagged() -> None:
    """A position the lines sometimes fill with two lights comes out as R."""
    lines = [_line('SSwS', index=number) for number in range(10)]
    lines += [_line('SwwwS', index=100 + number) for number in range(5)]
    shape = study(lines)
    assert shape is not None
    assert shape.positions == 4
    assert shape.pattern == ('S', 'R', 'w', 'S')
    assert shape.loss == 0
    assert shape.resolution_share(2) == pytest.approx(5 / 15)
    assert shape.heavy_share(1) == 1.0


def test_the_number_of_positions_is_chosen_by_loss() -> None:
    """A candidate a line cannot fill is skipped, and the one that loses least is taken."""
    lines = [_line('SSwS', index=number) for number in range(6)]
    lines += [_line('SwwwS', index=100 + number) for number in range(3)]
    shape = study(lines)
    assert shape is not None
    assert shape.positions == 4
    assert shape.trials[4] == 0
    assert shape.trials[3] is None


def test_a_caesura_is_counted_on_a_position_boundary() -> None:
    """A word end inside a resolved position leaves no break after that position."""
    lines = [_line('SSwS', (2, 1, 1), index=number) for number in range(3)]
    shape = study(lines)
    assert shape is not None
    assert shape.caesurae() == {1: 0.0, 2: 1.0, 3: 1.0}
    assert shape.customary() == frozenset({2, 3})


def test_a_break_inside_a_pair_is_not_a_caesura() -> None:
    """A word end between the two syllables of a pair falls inside the position, not after it."""
    filler = [_line('SwSS', (4,), index=200 + number) for number in range(5)]
    inside = [_line('SwwSS', (2, 3), index=100 + number) for number in range(5)]
    boundary = [_line('SwwSS', (3, 2), index=300 + number) for number in range(5)]
    one = study(filler + inside)
    assert one is not None
    assert one.positions == 4
    assert one.caesurae()[2] == 0.0
    both = study(filler + boundary + inside)
    assert both is not None
    assert both.caesurae()[2] == pytest.approx(5 / 15)


def test_the_threshold_decides_what_is_customary() -> None:
    """A break below the threshold is counted but not called customary."""
    lines = [_line('SSwS', (2, 2), index=number) for number in range(3)]
    lines += [_line('SSwS', (4,), index=100 + number) for number in range(2)]
    shape = study(lines)
    assert shape is not None
    assert shape.caesurae()[2] == pytest.approx(3 / 5)
    assert shape.customary() == frozenset()
    assert shape.customary(0.5) == frozenset({2})
    assert CUSTOMARY > 0.5


def test_the_inference_is_pure() -> None:
    """The same lines give the same shape twice."""
    lines = [_line('SSwS', index=number) for number in range(4)]
    assert study(lines) == study(lines)


def test_an_empty_set_of_lines_has_no_shape() -> None:
    """Nothing to infer from is not an empty pattern."""
    assert study([]) is None
    assert study([_line('S?')]) is None


def test_infer_refuses_a_position_count_no_line_can_fill() -> None:
    """A count that no line reaches is refused rather than forced."""
    assert infer(['SS', 'Sw'], 3) is None


def test_the_shape_carries_what_a_renderer_needs() -> None:
    """The pattern, the groupings, the ends and the counts travel together."""
    lines = [_line('SSwS', (2, 2), index=number) for number in range(4)]
    shape = study(lines)
    assert isinstance(shape, Shape)
    assert shape.shares() == (1.0, 1.0, 1.0, 1.0)
    assert shape.realisations(1) == Counter({('S',): 4})
    assert shape.ends == ((2,), (2,), (2,), (2,))
    assert shape.trials[4] == 0
    assert set(shape.pattern) <= set(ACCEPT)

