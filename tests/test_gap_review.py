"""The review page serves the report's blocks, and the reports obey the marks."""

from __future__ import annotations

import json
import sys
import threading
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import gap_review  # type: ignore[import-not-found]
import iambic_gaps  # type: ignore[import-not-found]
from gap_marks import GOLD, GRAMMAR, Marks  # type: ignore[import-not-found]

ARTEFACTS = Path('artefacts')
SCAN = ARTEFACTS / 'epodes-scan.jsonl'
GOLD_DIR = ARTEFACTS / 'gold'
METER = 'iambic_strophe'


def test_the_page_lines_are_the_report_blocks() -> None:
    """The page and the text report show one block from one place."""
    if not SCAN.exists() or not GOLD_DIR.exists():
        pytest.skip('no Epodes scan or gold artefact on this machine')
    gaps = gap_review.collect_iambic(SCAN, GOLD_DIR, 'Horace', 'Epodes', METER)
    assert gaps
    assert all(gap.block.startswith('──') for gap in gaps)
    assert all(gap.kind in ('weight', 'count') for gap in gaps)
    assert len({gap.key for gap in gaps}) == len(gaps)


def test_the_report_leaves_marked_lines_out(
    tmp_path: Path,
) -> None:
    """A gold error is left out always; a grammar-only line returns under --grammar."""
    if not SCAN.exists() or not GOLD_DIR.exists():
        pytest.skip('no Epodes scan or gold artefact on this machine')
    gaps = gap_review.collect_iambic(SCAN, GOLD_DIR, 'Horace', 'Epodes', METER)
    marks_path = tmp_path / 'marks.json'
    marks = Marks.load(marks_path)
    marks.set(gaps[0].mark_key, GOLD)
    marks.set(gaps[1].mark_key, GRAMMAR)
    out = tmp_path / 'gaps.txt'
    base = [
        '--scan', str(SCAN), '--artefact', str(GOLD_DIR), '--author', 'Horace',
        '--work', 'Epodes', '--meter', METER, '--marks', str(marks_path), '--out', str(out),
    ]
    iambic_gaps.main([*base, '--all'])
    plain = out.read_text(encoding='utf-8')
    assert gaps[0].key not in plain
    assert gaps[1].key not in plain
    iambic_gaps.main([*base, '--all', '--grammar'])
    grammar = out.read_text(encoding='utf-8')
    assert gaps[0].key not in grammar
    assert gaps[1].key in grammar


def test_the_server_serves_the_lines_and_records_a_mark(tmp_path: Path) -> None:
    """The page's two endpoints read the lines and write the sidecar."""
    if not SCAN.exists() or not GOLD_DIR.exists():
        pytest.skip('no Epodes scan or gold artefact on this machine')
    gaps = gap_review.collect_iambic(SCAN, GOLD_DIR, 'Horace', 'Epodes', METER)
    marks = Marks.load(tmp_path / 'marks.json')
    server = gap_review.ReviewServer(('127.0.0.1', 0), gap_review.Handler)
    server.gaps = gaps
    server.marks = marks
    server.source = str(SCAN)
    server.page = gap_review.page_bytes()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f'http://127.0.0.1:{server.server_port}'
        page = urllib.request.urlopen(f'{base}/', timeout=5)
        assert page.status == 200
        assert b'Gap review' in page.read()
        payload = json.loads(urllib.request.urlopen(f'{base}/api/gaps', timeout=5).read())
        assert payload['source'] == str(SCAN)
        assert payload['gaps'][0]['block'] == gaps[0].block
        assert payload['gaps'][0]['mark'] is None
        request = urllib.request.Request(
            f'{base}/api/mark',
            data=json.dumps({'key': gaps[0].mark_key, 'mark': GRAMMAR}).encode(),
            headers={'Content-Type': 'application/json'},
            method='POST',
        )
        assert urllib.request.urlopen(request, timeout=5).status == 200
        assert Marks.load(marks.path).get(gaps[0].mark_key) == GRAMMAR
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
