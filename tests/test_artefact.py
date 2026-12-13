"""The artefact is deterministic, counted, and round-trips."""

from __future__ import annotations

import json
from pathlib import Path

from autoscanner.corpus.artefact import ARTEFACT_NAME, MANIFEST_NAME, build_artefact
from autoscanner.corpus.hypotactic import sha256_of
from autoscanner.model import Line

FIXTURE_DIR = Path(__file__).parent / 'fixtures'


def test_counts_reconcile_with_the_fixture(tmp_path: Path) -> None:
    """Poems, lines, segments, words and syllables are counted."""
    manifest = build_artefact(FIXTURE_DIR, tmp_path)
    counts = manifest.counts
    assert counts['poems'] == 4
    assert counts['lines'] == 7
    assert counts['words'] == 12
    assert counts['syllables'] == 21
    assert counts['unknown_weights'] == 1
    assert counts['incertum_lines'] == 1
    assert counts['hypermetric_lines'] == 1


def test_manifest_records_source_and_artefact_digests(tmp_path: Path) -> None:
    """The manifest hashes what it read and what it wrote."""
    manifest = build_artefact(FIXTURE_DIR, tmp_path)
    written = json.loads((tmp_path / MANIFEST_NAME).read_text(encoding='utf-8'))
    assert written['schema'] == 1
    assert written['sources'][0]['sha256'] == sha256_of(FIXTURE_DIR / 'author.json')
    assert manifest.artefact['sha256'] == sha256_of(tmp_path / ARTEFACT_NAME)


def test_an_empty_segment_is_counted(tmp_path: Path) -> None:
    """A segment with no words is counted rather than dropped."""
    source = tmp_path / 'source'
    source.mkdir()
    (source / 'author.json').write_text(
        json.dumps(
            {
                'A': {
                    'Work': {
                        'poems': [
                            {
                                'poem number': '1',
                                'lines': [{'line number': '1', 'segments': [{'words': []}]}],
                            }
                        ]
                    }
                }
            }
        ),
        encoding='utf-8',
    )
    manifest = build_artefact(source, tmp_path / 'out')
    assert manifest.counts['segments'] == 1
    assert manifest.counts['empty_segments'] == 1


def test_rebuild_is_byte_identical(tmp_path: Path) -> None:
    """Two builds of the same source produce the same artefact bytes."""
    first = tmp_path / 'a'
    second = tmp_path / 'b'
    build_artefact(FIXTURE_DIR, first)
    build_artefact(FIXTURE_DIR, second)
    assert (first / ARTEFACT_NAME).read_bytes() == (second / ARTEFACT_NAME).read_bytes()


def test_records_round_trip_into_the_model(tmp_path: Path) -> None:
    """Every record's line rebuilds into an equal object."""
    build_artefact(FIXTURE_DIR, tmp_path)
    with (tmp_path / ARTEFACT_NAME).open(encoding='utf-8') as handle:
        records = [json.loads(line) for line in handle]
    assert len(records) == 7
    for record in records:
        line = Line.from_dict(record['line'])
        assert line.as_dict() == record['line']
        assert record['poem']['author'] == 'Testius'
