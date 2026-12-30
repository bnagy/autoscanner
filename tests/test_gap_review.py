"""The review page serves the report's blocks, and the reports obey the marks."""

from __future__ import annotations

import json
import sys
import threading
import urllib.request
from collections import Counter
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


def _iambic_scan(tmp_path: Path) -> Path:
    """Return a temporary scan holding the Epodes iambic-strophe records."""
    if not SCAN.exists() or not GOLD_DIR.exists():
        pytest.skip('no Epodes scan or gold artefact on this machine')
    with SCAN.open(encoding='utf-8') as handle:
        rows = [json.loads(raw) for raw in handle]
    iambic = [row for row in rows if row.get('structure') == 'epode_iambic_strophe']
    path = tmp_path / 'epodes-iambic-scan.jsonl'
    path.write_text(
        '\n'.join(json.dumps(row, ensure_ascii=False) for row in iambic) + '\n',
        encoding='utf-8',
    )
    return path


def test_the_page_lines_are_the_report_blocks(tmp_path: Path) -> None:
    """The page and the text report show one block from one place."""
    scan = _iambic_scan(tmp_path)
    gaps = gap_review.collect_iambic(scan, GOLD_DIR, 'Horace', 'Epodes', METER)
    assert gaps
    assert all(gap.block.startswith('──') for gap in gaps)
    assert all(gap.kind in ('weight', 'count') for gap in gaps)
    assert len({gap.key for gap in gaps}) == len(gaps)


def test_arch2_lines_are_collected_from_the_full_epodes_scan() -> None:
    """The review tool can load the arch2 gaps from the full Epodes scan."""
    if not SCAN.exists() or not GOLD_DIR.exists():
        pytest.skip('no Epodes scan or gold artefact on this machine')
    gaps = gap_review.collect_elegiac(SCAN, GOLD_DIR, 'Horace', 'Epodes', 'arch2').gaps
    assert {gap.title for gap in gaps} == {'Epodes 13.8'}


def test_arch3_frees_the_hemiepes_final_anceps() -> None:
    """The elegiambus break does not turn gold's heavy hemiepes end into a gap."""
    if not SCAN.exists() or not GOLD_DIR.exists():
        pytest.skip('no Epodes scan or gold artefact on this machine')
    gaps = gap_review.collect_elegiac(SCAN, GOLD_DIR, 'Horace', 'Epodes', 'arch3').gaps
    assert {gap.title for gap in gaps} == {'Epodes 11.3'}


def test_the_elegiac_page_lines_are_the_report_blocks() -> None:
    """The elegiac collector shows each disagreeing line as one block, keyed by poem and line."""
    scan = ARTEFACTS / 'catullus-elegy-scan.jsonl'
    if not scan.exists() or not GOLD_DIR.exists():
        pytest.skip('no elegiac scan or gold artefact on this machine')
    gaps = gap_review.collect_elegiac(scan, GOLD_DIR, 'Catullus', 'Poems', 'elegy').gaps
    assert gaps
    assert all(gap.block.startswith('──') for gap in gaps)
    assert all(gap.title.startswith('Carmina ') for gap in gaps)
    assert len({gap.mark_key for gap in gaps}) == len(gaps)


def test_an_odes_scan_collects_every_meter_through_its_metadata() -> None:
    """A gold-only scan with no poem meter filter opens all of Odes with its mark keys."""
    scan = ARTEFACTS / 'odes-scan.jsonl'
    if not scan.exists() or not GOLD_DIR.exists():
        pytest.skip('no Odes scan or gold artefact on this machine')
    collected = gap_review.Run(
        driver='iambic', artefact=GOLD_DIR, author='Horace', work='Epodes'
    ).collect(scan)
    assert collected.gaps
    assert any(gap.title.startswith('Odes ') for gap in collected.gaps)
    assert len(collected.matched) == 3110
    assert all(gap.mark_key in collected.matched for gap in collected.gaps)


def test_the_epodes_scan_collects_all_its_meters() -> None:
    """The full Epodes scan uses the gold-only report without selecting one meter."""
    if not SCAN.exists() or not GOLD_DIR.exists():
        pytest.skip('no Epodes scan or gold artefact on this machine')
    collected = gap_review.collect_elegiac(SCAN, GOLD_DIR, 'Horace', 'Epodes', None)
    assert collected.gaps
    assert collected.matched
    assert all(gap.mark_key in collected.matched for gap in collected.gaps)


def test_a_scan_poems_iambic_scan_uses_the_iambic_report() -> None:
    """A new-driver iambic scan takes the iambic template, not the elegiac one."""
    meta = {
        'generator': 'spike/scan_poems.py',
        'work': {'poem_meter': 'iambic_strophe'},
        'sources': {},
    }
    assert gap_review._driver_of(meta, 'elegiac') == 'iambic'


def test_the_report_leaves_marked_lines_out(
    tmp_path: Path,
) -> None:
    """A gold error is left out always; a grammar-only line returns under --grammar."""
    scan = _iambic_scan(tmp_path)
    gaps = gap_review.collect_iambic(scan, GOLD_DIR, 'Horace', 'Epodes', METER)
    marks_path = tmp_path / 'marks.json'
    marks = Marks.load(marks_path)
    marks.set(gaps[0].mark_key, GOLD)
    marks.set(gaps[1].mark_key, GRAMMAR)
    out = tmp_path / 'gaps.txt'
    base = [
        '--scan', str(scan), '--artefact', str(GOLD_DIR), '--author', 'Horace',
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


def test_the_page_lists_scans_and_opens_another(tmp_path: Path) -> None:
    """The header's picker switches the lines, and a scan's meta names its own driver and work."""
    other = ARTEFACTS / 'catullus-elegy-scan.jsonl'
    scan = _iambic_scan(tmp_path)
    if not other.exists():
        pytest.skip('no elegiac scan on this machine')
    gaps = gap_review.collect_iambic(scan, GOLD_DIR, 'Horace', 'Epodes', METER)
    run = gap_review.Run(driver='iambic', artefact=GOLD_DIR, author='Horace', work='Epodes')
    marks = Marks.load(tmp_path / 'marks.json')
    server = gap_review.ReviewServer(('127.0.0.1', 0), gap_review.Handler)
    server.gaps = gaps
    server.summary = None
    server.marks = marks
    server.run = run
    server.source = str(SCAN)
    server.page = gap_review.page_bytes()
    server.cache = {}
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f'http://127.0.0.1:{server.server_port}'
        listing = json.loads(urllib.request.urlopen(f'{base}/api/scans', timeout=5).read())
        assert 'catullus-elegy-scan.jsonl' in listing['scans']
        assert listing['current'] == SCAN.name
        request = urllib.request.Request(
            f'{base}/api/scan',
            data=json.dumps({'scan': other.name}).encode(),
            headers={'Content-Type': 'application/json'},
            method='POST',
        )
        data = json.loads(urllib.request.urlopen(request, timeout=5).read())
        assert data['source'].endswith('catullus-elegy-scan.jsonl')
        assert data['gaps']
        again = json.loads(urllib.request.urlopen(f'{base}/api/gaps', timeout=5).read())
        assert again['source'] == data['source']
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_the_hexameter_page_collects_the_scan_s_summary_and_lines() -> None:
    """The Aeneid page's gaps and summary come from one pass, and they describe the whole scan."""
    scan = ARTEFACTS / 'aeneid-scan.jsonl'
    pedecerto = Path('datasets/allpedecertoscans/VERG-aene.xml')
    if not scan.exists() or not GOLD_DIR.exists() or not pedecerto.exists():
        pytest.skip('no Aeneid scan, gold artefact or pedecerto file on this machine')
    collected = gap_review.collect_hexameter(
        scan, GOLD_DIR, 'Vergil', 'Aeneid', pedecerto, kind='gold'
    )
    with scan.open(encoding='utf-8') as handle:
        count = sum(1 for _ in handle)
    assert collected.summary is not None
    counters = collected.summary.counters
    assert counters['lines'] == count
    assert len(collected.gaps) == count - counters['agree_gold_exact']
    lines = collected.summary.lines(0)
    assert lines[0] == 'Aeneid gap analysis'
    assert any('marked off by the review' in line for line in lines)


def test_the_summary_reports_the_live_marked_count() -> None:
    """The page's summary carries the review's marks without changing the cached counters."""
    summary = gap_review.Summary(Counter({'lines': 4}), [], 'Test')
    lines = summary.lines(2)
    assert lines[0] == 'Test gap analysis'
    marked = next(line for line in lines if 'marked off by the review' in line)
    assert marked.split()[-1] == '2'
    assert summary.counters.get('marked') is None
    cleared = summary.lines(0)
    assert next(line for line in cleared if 'marked off by the review' in line).split()[-1] == '0'


def test_the_server_serves_the_lines_and_records_a_mark(tmp_path: Path) -> None:
    """The page's two endpoints read the lines and write the sidecar."""
    scan = _iambic_scan(tmp_path)
    gaps = gap_review.collect_iambic(scan, GOLD_DIR, 'Horace', 'Epodes', METER)
    marks = Marks.load(tmp_path / 'marks.json')
    server = gap_review.ReviewServer(('127.0.0.1', 0), gap_review.Handler)
    server.gaps = gaps
    server.summary = gap_review.Summary(Counter({'lines': len(gaps)}), [], 'Epodes')
    server.marks = marks
    server.source = str(scan)
    server.page = gap_review.page_bytes()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f'http://127.0.0.1:{server.server_port}'
        page = urllib.request.urlopen(f'{base}/', timeout=5)
        assert page.status == 200
        assert b'Gap review' in page.read()
        payload = json.loads(urllib.request.urlopen(f'{base}/api/gaps', timeout=5).read())
        assert payload['source'] == str(scan)
        assert payload['gaps'][0]['block'] == gaps[0].block
        assert payload['gaps'][0]['mark'] is None
        assert payload['summary'][0] == 'Epodes gap analysis'
        request = urllib.request.Request(
            f'{base}/api/mark',
            data=json.dumps({'key': gaps[0].mark_key, 'mark': GRAMMAR}).encode(),
            headers={'Content-Type': 'application/json'},
            method='POST',
        )
        response = urllib.request.urlopen(request, timeout=5)
        assert response.status == 200
        marked = json.loads(response.read())['summary']
        marked_line = next(line for line in marked if 'marked off by the review' in line)
        assert marked_line.split()[-1] == '1'
        assert Marks.load(marks.path).get(gaps[0].mark_key) == GRAMMAR
        unmark = urllib.request.Request(
            f'{base}/api/unmark',
            data=json.dumps({'keys': [gaps[0].mark_key]}).encode(),
            headers={'Content-Type': 'application/json'},
            method='POST',
        )
        cleared = json.loads(urllib.request.urlopen(unmark, timeout=5).read())
        assert cleared['gaps'][0]['mark'] is None
        cleared_line = next(
            line for line in cleared['summary'] if 'marked off by the review' in line
        )
        assert cleared_line.split()[-1] == '0'
        assert Marks.load(marks.path).get(gaps[0].mark_key) is None
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
