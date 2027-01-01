"""An unscannable review mark scores only when the scanner reports unscannable."""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import anneal_prices  # type: ignore[import-not-found]
import gap_marks  # type: ignore[import-not-found]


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


def test_batch_evaluation_skips_the_marked_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The batch path uses the same marked-line skips as the initial evaluation."""
    if not (Path('artefacts/gold/gold.jsonl')).exists():
        pytest.skip('no gold artefact on this machine')
    calls: list[dict[str, Any]] = []

    def fake_evaluate(
        table: dict[str, Any], timeout: float, skip: dict[str, Any], unscannable: dict[str, Any]
    ) -> dict[str, int]:
        return dict.fromkeys(table, 1)

    def fake_batch(
        amounts: list[dict[str, Any]],
        dials: list[dict[str, float]],
        root: Path,
        limit: int,
        works: list[str],
        timeout: float,
        skip: dict[str, Any],
        suffix: str,
        unscannable: dict[str, Any],
    ) -> list[dict[str, int]]:
        calls.append(skip)
        return [dict.fromkeys(works, 1) for _ in amounts]

    monkeypatch.setattr(anneal_prices, 'evaluate', fake_evaluate)
    monkeypatch.setattr(anneal_prices, 'evaluate_batch', fake_batch)
    monkeypatch.setattr(
        anneal_prices,
        'ray',
        types.SimpleNamespace(init=lambda **kw: None, shutdown=lambda: None),
    )
    rc = anneal_prices.main([
        '--iterations', '1', '--cycles', '1', '--batch', '1',
        '--out', str(tmp_path), '--works', 'odes',
        '--marks', 'artefacts/gap-marks.json',
    ])
    assert rc == 0
    assert calls

    works = ['odes']
    marks = gap_marks.Marks.load(Path('artefacts/gap-marks.json')).marks
    marked = anneal_prices.marked_lines(works, marks)
    unscannable = anneal_prices.unscannable_lines(works, marks)
    sequestered = anneal_prices._impossible_positions('odes', anneal_prices.templates())
    assert calls[0]['odes'] == (sequestered | marked['odes']) - unscannable['odes']
