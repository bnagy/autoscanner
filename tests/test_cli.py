"""The command line interface builds artefacts and reports labels."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from autoscanner.cli import main
from autoscanner.corpus.artefact import ARTEFACT_NAME, MANIFEST_NAME

FIXTURE_DIR = Path(__file__).parent / 'fixtures'


def test_build_gold_writes_the_artefact(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """build-gold writes both files and reports the counts."""
    status = main(['build-gold', '--source', str(FIXTURE_DIR), '--out', str(tmp_path)])
    captured = capsys.readouterr().out
    assert status == 0
    assert (tmp_path / ARTEFACT_NAME).exists()
    assert (tmp_path / MANIFEST_NAME).exists()
    assert 'poems=4 lines=7' in captured


def test_build_gold_honours_the_limit(tmp_path: Path) -> None:
    """--limit reads only that many author files."""
    manifest_path = tmp_path / MANIFEST_NAME
    main(['build-gold', '--source', str(FIXTURE_DIR), '--out', str(tmp_path), '--limit', '0'])
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    assert manifest['sources'] == []
    assert manifest['counts']['lines'] == 0


def test_label_inventory_prints_a_table(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The default output is a counted table with an unmapped section."""
    status = main(['label-inventory', '--source', str(FIXTURE_DIR)])
    captured = capsys.readouterr().out
    assert status == 0
    assert 'hexameter' in captured
    assert 'ia6' in captured
    assert 'no description' in captured


def test_label_inventory_emits_json(capsys: pytest.CaptureFixture[str]) -> None:
    """--json emits the inventory as data, including the unmapped labels."""
    status = main(['label-inventory', '--source', str(FIXTURE_DIR), '--json'])
    payload = json.loads(capsys.readouterr().out)
    assert status == 0
    assert payload['normalised']['ia6'] == 3
    assert {'label': 'incertum', 'count': 1} in payload['unmapped']


def test_coverage_reports_the_two_scripts_separately(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The coverage run prints the headline and then the Latin and Greek strata."""
    main(['build-gold', '--source', str(FIXTURE_DIR), '--out', str(tmp_path)])
    status = main(['coverage', '--artefact', str(tmp_path)])
    captured = capsys.readouterr().out
    assert status == 0
    assert 'coverage=' in captured
    assert 'latin: words=' in captured
    assert 'greek: words=0' in captured
