"""A gap report's verdict is the column row it prints, and every syllable is in the block."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

from mismatches import (  # type: ignore[import-not-found]
    Cell,
    Record,
    agrees,
    gold_cells,
    meter_of,
    ours_cells,
    render,
)

from autoscanner.model import Line


def _word(*parts: tuple[str, str]) -> tuple[Cell, ...]:
    """Return one word's cells from a syllable and a mark for each position."""
    return tuple(
        Cell(text=text, mark=mark, end=index == len(parts) - 1)
        for index, (text, mark) in enumerate(parts)
    )


def _words(*words: tuple[tuple[str, str], ...]) -> tuple[Cell, ...]:
    """Return a line's cells, one argument per word."""
    cells: list[Cell] = []
    for word in words:
        cells.extend(_word(*word))
    return tuple(cells)


def _record(extra: str = '') -> dict[str, object]:
    """Return a one-word record, with an optional syllable left outside the template."""
    return {
        'extra': extra,
        'words': [
            {'text': 'amorem', 'syllables': 'a|mo', 'weights': 'Sw', 'elision': None},
        ],
    }


def test_a_free_position_alone_does_not_break_agreement() -> None:
    """A position the template marks X is free."""
    ours = _word(('om', 'S'), ('ni', 'w'))
    gold = _word(('om', 'S'), ('ni', 'S'))
    assert not agrees(ours, gold)
    assert agrees(ours, gold, frozenset({1}))


def test_a_weight_difference_inside_the_line_is_a_disagreement() -> None:
    """Nothing outside *free* is exempt."""
    ours = _word(('dul', 'S'), ('cem', 'w'), ('que', 'S'))
    gold = _word(('dul', 'S'), ('cem', 'S'), ('que', 'S'))
    assert not agrees(ours, gold)


def test_a_free_position_follows_the_position_not_the_letters() -> None:
    """A free position is free whatever the division puts there."""
    ours = _word(('am', 'S'), ('que', 'w'))
    gold = _word(('am', 'S'), ('quae', 'S'))
    assert not agrees(ours, gold)
    assert agrees(ours, gold, frozenset({1}))


def test_a_named_boundary_final_weight_is_free() -> None:
    """A position the shape marks X is not compared with gold's conventional heavy."""
    ours = _word(('am', 'S'), ('que', 'w'), ('rem', 'S'))
    gold = _word(('am', 'S'), ('quae', 'S'), ('rem', 'S'))
    assert not agrees(ours, gold)
    assert agrees(ours, gold, frozenset({1}))


def test_a_line_with_an_extra_syllable_does_not_agree() -> None:
    """One side counting a syllable the other lacks is a different scan, whatever the marks."""
    ours = _word(('a', 'S'), ('mo', 'w')) + _word(('rem', 'S'))
    gold = _word(('a', 'S'), ('mō', 'S'), ('rem', 'S'))
    assert not agrees(ours, gold)


def test_a_different_division_with_the_same_weights_agrees() -> None:
    """A boundary that moves inside a word is not a disagreement when every weight stays."""
    ours = _words(
        (('an', 'S'), ('xi', 'w'), ('a', 'w'), ('nec', 'S'), ('ma', 'S'), ('ter', 'S')),
        (
            ('di', 'S'), ('scor', 'S'), ('dis', 'S'), ('maes', 'S'),
            ('ta', 'w'), ('pu', 'w'), ('el', 'S'), ('lae', 'S'),
        ),
    )
    gold = _words(
        (('ān', 'S'), ('xi', 'w'), ('a', 'w'), ('nec', 'S'), ('mā', 'S'), ('ter', 'S')),
        (
            ('dis', 'S'), ('cor', 'S'), ('dis', 'S'), ('maes', 'S'),
            ('ta', 'w'), ('pu', 'w'), ('el', 'S'), ('lae', 'S'),
        ),
    )
    assert agrees(ours, gold)


def test_an_elision_and_a_prodelision_at_one_boundary_agree() -> None:
    """`difficil(e) est` and `difficile (e)st` scan one verse, so neither reading is a gap."""
    ours = (
        Cell(text='dif', mark='S', end=False),
        Cell(text='fi', mark='w', end=False),
        Cell(text='ci', mark='w', end=False),
        Cell(text='le\u00b7', mark='S', end=True),
        Cell(text='(e)st\u00b7', mark=' ', end=True, removed=True),
    )
    gold = (
        Cell(text='dif', mark='S', end=False),
        Cell(text='fi', mark='w', end=False),
        Cell(text='ci', mark='w', end=False),
        Cell(text='l(e)\u00b7', mark=' ', end=True, removed=True),
        Cell(text='est\u00b7', mark='S', end=True),
    )
    assert agrees(ours, gold)


def test_an_elision_boundary_does_not_forgive_a_weight_difference() -> None:
    """The tolerance moves a syllable across the boundary; it does not make a weight free."""
    ours = (
        Cell(text='dif', mark='S', end=False),
        Cell(text='fi', mark='w', end=False),
        Cell(text='ci', mark='w', end=False),
        Cell(text='le\u00b7', mark='S', end=True),
        Cell(text='(e)st\u00b7', mark=' ', end=True, removed=True),
        Cell(text='que\u00b7', mark='S', end=True),
    )
    gold = (
        Cell(text='dif', mark='S', end=False),
        Cell(text='fi', mark='w', end=False),
        Cell(text='ci', mark='w', end=False),
        Cell(text='l(e)\u00b7', mark=' ', end=True, removed=True),
        Cell(text='est\u00b7', mark='w', end=True),
        Cell(text='que\u00b7', mark='S', end=True),
    )
    assert not agrees(ours, gold)


def test_a_word_count_difference_without_an_elision_is_a_disagreement() -> None:
    """A position moved across a boundary is only a notation when a syllable elided there."""
    ours = (
        Cell(text='an', mark='S', end=False),
        Cell(text='xi', mark='w', end=False),
        Cell(text='a\u00b7', mark='w', end=True),
        Cell(text='que\u00b7', mark='S', end=True),
    )
    gold = (
        Cell(text='an', mark='S', end=False),
        Cell(text='xi\u00b7', mark='w', end=True),
        Cell(text='a', mark='w', end=False),
        Cell(text='que\u00b7', mark='S', end=True),
    )
    assert not agrees(ours, gold)


def test_a_prodelided_est_is_shown_with_what_survives() -> None:
    """The lost vowel is bracketed and the surviving `st` follows it, so the word reads `(e)st`."""
    record: dict[str, object] = {
        'extra': '',
        'words': [
            {
                'text': 'difficile',
                'syllables': 'dif|fi|ci|le',
                'weights': 'SwwS',
                'elision': None,
            },
            {
                'text': 'est,',
                'syllables': '',
                'weights': '',
                'elision': {'kind': 'prodelision', 'onset': '', 'residual': 'e', 'break': 0},
            },
        ],
    }
    cells = ours_cells(record)
    assert cells[-1].text == '(e)st\u00b7'
    assert cells[-1].removed


def test_the_meter_line_names_the_template_and_any_syllable_outside_it() -> None:
    """A hypermetric line says which meter it took, how long that template is and what fell out."""
    record: dict[str, object] = {'feet': [1] * 10, 'extra': 'cium'}
    assert meter_of(record, 'pentameter') == (
        'pentameter   template 10 positions, 1 syllable outside'
    )
    assert meter_of({'feet': [1] * 15, 'extra': ''}, 'hexameter') == (
        'hexameter   template 15 positions'
    )


def test_a_hypermetric_extra_matches_the_gold_word_it_follows() -> None:
    """The syllable outside the template is the gold's final syllable, not an elision."""
    ours = ours_cells(_record('rem'))
    gold = _word(('a', 'S'), ('mo', 'w'), ('rem', 'S'))
    assert ours[-1].text == 'rem\u00b7'
    assert not ours[-1].removed
    assert agrees(ours, gold, frozenset({2}))


def test_a_hypermetric_extra_past_a_shorter_gold_line_is_not_a_gap() -> None:
    """Gold within the template does not carry the licence syllable, and the line matches."""
    ours = ours_cells(_record('rem'))
    gold = _word(('a', 'S'), ('mo', 'w'))
    assert agrees(ours, gold)


def test_a_hypermetric_extra_with_an_elided_gold_syllable_is_not_a_gap() -> None:
    """Gold elides its own final syllable; the licence is still not a disagreement."""
    ours = ours_cells(_record('rem'))
    gold = (
        Cell(text='a', mark='S', end=False),
        Cell(text='mo', mark='w', end=False),
        Cell(text='r(em)\u00b7', mark=' ', end=True, removed=True),
    )
    assert agrees(ours, gold)


def test_a_syllable_outside_the_template_is_shown_and_counted() -> None:
    """The hypermetric syllable is printed as ``rem`` and counted in the status line."""
    cells = ours_cells(_record('rem'))
    assert cells[-1].text == 'rem\u00b7'
    assert not cells[1].end
    assert cells[-1].end
    block = render(
        Record(
            book='Poems',
            number='121',
            text='amorem,',
            status='hypermetric',
            marks='',
            ours=cells,
            gold=_word(('a', 'S'), ('mo', 'S'), ('rem', 'S')),
        )
    )
    assert 'syllables ours 3, gold 3' in block[1]


def test_iambic_rows_draw_metron_bars_and_put_extra_parses_below() -> None:
    """Iambic shapes keep the common layout, with metron bars and the extra parses below."""
    cells = _word(
        ('a', 'S'), ('b', 'S'), ('c', 'w'), ('d', 'S'),
        ('e', 'S'), ('f', 'S'), ('g', 'w'), ('h', 'S'),
    )
    block = render(
        Record(
            book='Epodes',
            number='1',
            text='a b c d e f g h',
            status='ok',
            marks='',
            ours=cells,
            gold=cells,
            shape='epode_ia2',
            metra=(4, 8),
            alternatives=((2, 'SSwSSSwS|'), (5, 'SSwSSSwS|')),
        )
    )
    shape = next(line for line in block if line.startswith('  shape'))
    assert shape.count('|') == 2
    assert block[-3:] == [
        'our parses:',
        '   1. cost   2  SSwSSSwS|',
        '   2. cost   5  SSwSSSwS|',
    ]


def test_catullus_64_121_agrees_with_gold() -> None:
    """The `prae-` licence gives the verse gold has: `praeop|tā|rit`, with no syllable outside."""
    scan = Path('artefacts/catullus-hexameter-scan.jsonl')
    gold = Path('artefacts/gold/gold.jsonl')
    if not scan.exists() or not gold.exists():
        pytest.skip('no Catullus scan or gold artefact on this machine')
    record: dict[str, object] | None = None
    with scan.open(encoding='utf-8') as handle:
        for raw in handle:
            found = json.loads(raw)
            if str(found['line']) == '121':
                record = found
                break
    if record is None:
        pytest.skip('the scan holds no line 121')
    line: Line | None = None
    with gold.open(encoding='utf-8') as handle:
        for raw in handle:
            entry = json.loads(raw)
            poem = entry['poem']
            if (
                str(poem.get('work')) == 'Poems'
                and str(poem.get('number')) == '64'
                and str(entry['line']['number']) == '121'
            ):
                line = Line.from_dict(entry['line'])
                break
    assert line is not None
    cells = ours_cells(record)
    assert not any(cell.removed for cell in cells)
    assert agrees(cells, gold_cells(line), frozenset({len(cells) - 1}))
