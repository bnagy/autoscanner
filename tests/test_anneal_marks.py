"""An unscannable review mark scores only when the scanner reports unscannable."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import anneal_prices  # type: ignore[import-not-found]


def _write(scan: Path, status: str, weights: str) -> None:
    """Write two records, one unscannable-marked line and one ordinary line."""
    records = [
        {
            'book': '63', 'line': '54', 'status': status,
            'words': [{'weights': weights}] if weights else [],
            'gold': {'marks': 'ww'},
        },
        {
            'book': '1', 'line': '1', 'status': 'ok', 'words': [{'weights': 'S'}],
            'gold': {'marks': 'S'},
        },
    ]
    scan.write_text(''.join(json.dumps(record) + '\n' for record in records), encoding='utf-8')


def test_an_unscannable_line_needs_the_unscannable_status(tmp_path: Path) -> None:
    """A marked line is correct only on the unscannable status, not on matching gold."""
    scan = tmp_path / 'scan.jsonl'
    required = frozenset({('63', '54')})
    _write(scan, 'unscannable', '')
    assert anneal_prices.agreeing_lines(scan, frozenset(), required) == 2
    _write(scan, 'ok', 'ww')
    assert anneal_prices.agreeing_lines(scan, frozenset(), required) == 1


def test_a_position_skip_does_not_hit_another_poems_same_line_number(tmp_path: Path) -> None:
    """Record positions stay unique where two poems share a book and line number."""
    scan = tmp_path / 'scan.jsonl'
    records = [
        {'book': '1', 'line': '1', 'status': 'ok', 'words': [{'weights': 'S'}],
         'gold': {'marks': 'S'}},
        {'book': '1', 'line': '1', 'status': 'ok', 'words': [{'weights': 'S'}],
         'gold': {'marks': 'S'}},
    ]
    scan.write_text(''.join(json.dumps(record) + '\n' for record in records), encoding='utf-8')
    assert anneal_prices.agreeing_lines(scan, frozenset({0})) == 1
    assert anneal_prices.agreeing_lines(scan, frozenset({('1', '1')})) == 0


def test_every_work_has_its_scan_source_and_inputs() -> None:
    """The annealer's 18 works each have a driver, gold source and input requirement."""
    works = set(anneal_prices.WORK_ARGV)
    assert len(works) == 18
    assert works == set(anneal_prices.WORK_NEEDS)
    assert works == set(anneal_prices.WORK_SOURCE)
    assert set(anneal_prices.WORK_POEM_METER) <= works
