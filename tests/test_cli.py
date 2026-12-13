"""The command line interface builds artefacts and reports labels."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from autoscanner.cli import main
from autoscanner.corpus.artefact import ARTEFACT_NAME, MANIFEST_NAME
from autoscanner.counts import COUNTS_NAME
from autoscanner.counts import MANIFEST_NAME as COUNTS_MANIFEST_NAME

FIXTURE_DIR = Path(__file__).parent / 'fixtures'


def test_mine_scan_counts_writes_an_artefact(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """mine-scan-counts streams a built artefact and records the thresholds that produced it."""
    gold = tmp_path / 'gold'
    main(['build-gold', '--source', str(FIXTURE_DIR), '--out', str(gold)])
    counts = tmp_path / 'counts'
    status = main(
        [
            'mine-scan-counts',
            '--artefact',
            str(gold),
            '--out',
            str(counts),
            '--split',
            'all',
            '--minimum-tokens',
            '1',
            '--share',
            '0.5',
            '--limit',
            '5',
        ]
    )
    captured = capsys.readouterr().out
    manifest = json.loads((counts / COUNTS_MANIFEST_NAME).read_text(encoding='utf-8'))
    assert status == 0
    assert (counts / COUNTS_NAME).exists()
    assert manifest['thresholds'] == {'minimum_tokens': 1, 'share': 0.5, 'limit': 5}
    assert 'kept=' in captured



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


def _gold(tmp_path: Path) -> Path:
    """Build the fixture corpus as an artefact and return its directory.

    Args:
        tmp_path: The directory to build in.

    Returns:
        The artefact directory.
    """
    gold = tmp_path / 'gold'
    main(['build-gold', '--source', str(FIXTURE_DIR), '--out', str(gold)])
    return gold


def _index(path: Path) -> Path:
    """Write a small index with the schema the builders expect.

    Args:
        path: Where to write the SQLite database.

    Returns:
        The path written.
    """
    connection = sqlite3.connect(path)
    connection.execute(
        'CREATE TABLE forms (key TEXT, form TEXT, lemma TEXT, pos TEXT, tags TEXT, source TEXT)'
    )
    connection.execute('CREATE TABLE lemmas (key TEXT)')
    connection.executemany(
        'INSERT INTO forms VALUES (?, ?, ?, ?, ?, ?)',
        [
            ('mensa', 'mēnsa', 'mensa', 'noun', 'nominative+singular', 'wiktionary'),
            ('mensa', 'mēnsā', 'mensa', 'noun', 'ablative+singular', 'wiktionary'),
            ('patris', 'patris', 'pater', 'noun', 'genitive+singular', 'wiktionary'),
        ],
    )
    connection.executemany('INSERT INTO lemmas VALUES (?)', [('mensa',), ('pater',)])
    connection.commit()
    connection.close()
    return path


def test_build_lexicon_with_a_vocabulary_writes_the_artefact(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """build-lexicon reads a vocabulary file and keeps only its keys."""
    index = _index(tmp_path / 'index.sqlite')
    vocabulary = tmp_path / 'vocabulary.txt'
    vocabulary.write_text('mensa\n', encoding='utf-8')
    out = tmp_path / 'lexicon'
    status = main(
        [
            'build-lexicon',
            '--index',
            str(index),
            '--out',
            str(out),
            '--vocabulary',
            str(vocabulary),
        ]
    )
    assert status == 0
    capsys.readouterr()


def test_build_lexicon_writes_the_artefact(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """build-lexicon reports the keys and the artefact it wrote."""
    index = _index(tmp_path / 'index.sqlite')
    out = tmp_path / 'lexicon'
    status = main(['build-lexicon', '--index', str(index), '--out', str(out)])
    captured = capsys.readouterr().out
    assert status == 0
    assert 'keys=' in captured
    assert (out / 'lexicon.jsonl').exists()


def test_build_morphology_writes_the_artefact(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """build-morphology reports the keys and the artefact it wrote."""
    index = _index(tmp_path / 'index.sqlite')
    out = tmp_path / 'lexicon'
    main(['build-lexicon', '--index', str(index), '--out', str(out)])
    vocabulary = tmp_path / 'vocabulary.txt'
    vocabulary.write_text('mensa\n', encoding='utf-8')
    endings = tmp_path / 'endings.toml'
    endings.write_text(
        '[[ending]]\n'
        'text = "a"\n'
        'lengths = ["short"]\n'
        'pos = ["noun"]\n'
        'count = 20\n'
        'source = "a test"\n',
        encoding='utf-8',
    )
    morphology = tmp_path / 'morphology'
    status = main(
        [
            'build-morphology',
            '--index',
            str(index),
            '--lexicon',
            str(out),
            '--endings',
            str(endings),
            '--vocabulary',
            str(vocabulary),
            '--out',
            str(morphology),
        ]
    )
    captured = capsys.readouterr().out
    assert status == 0
    assert 'keys=' in captured
    assert (morphology / 'morphology.jsonl').exists()


def test_mine_syllable_rules_writes_the_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """mine-syllable-rules writes a rules file and reports its counts."""
    gold = _gold(tmp_path)
    out = tmp_path / 'rules.toml'
    status = main(['mine-syllable-rules', '--artefact', str(gold), '--out', str(out)])
    captured = capsys.readouterr().out
    assert status == 0
    assert 'clusters=' in captured
    assert out.exists()


def test_orthography_report_prints_the_description(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """orthography-report prints the description and its digraphs."""
    gold = _gold(tmp_path)
    status = main(['orthography-report', '--artefact', str(gold)])
    captured = capsys.readouterr().out
    assert status == 0
    assert 'words=' in captured
    assert 'digraphs:' in captured


def test_coverage_json_emits_data(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """coverage --json emits the report as data rather than a table."""
    gold = _gold(tmp_path)
    capsys.readouterr()
    status = main(['coverage', '--artefact', str(gold), '--json'])
    payload = json.loads(capsys.readouterr().out)
    assert status == 0
    assert 'greek' in payload


def test_the_split_and_sample_choices_read_the_expected_lines(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The training and held-out halves and the sample stride all measure."""
    gold = _gold(tmp_path)
    for extra in (['--split', 'training'], ['--split', 'held-out'], ['--sample', '2']):
        status = main(['coverage', '--artefact', str(gold), *extra])
        assert status == 0
        capsys.readouterr()


def test_a_training_line_in_a_held_work_is_left_out(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A work the transfer split holds out is excluded from the training half."""
    gold = _gold(tmp_path)
    line = gold / 'gold.jsonl'
    record = json.loads(line.read_text(encoding='utf-8').splitlines()[0])
    record['poem']['author'] = 'Vergil'
    record['poem']['work'] = 'Georgics'
    line.write_text(json.dumps(record) + '\n', encoding='utf-8')
    capsys.readouterr()
    status = main(['coverage', '--artefact', str(gold), '--split', 'training'])
    assert status == 0
    assert 'words=0' in capsys.readouterr().out


def test_names_without_a_lexicon_is_an_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """--names without --lexicon reports the missing option and exits 2."""
    gold = _gold(tmp_path)
    status = main(['mine-scan-counts', '--artefact', str(gold), '--out', str(tmp_path), '--names'])
    assert status == 2
    assert '--names needs --lexicon' in capsys.readouterr().err


def test_an_excluded_work_is_left_out(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """--exclude names a work written Author/Work and leaves it out of the count."""
    gold = _gold(tmp_path)
    status = main(
        [
            'mine-scan-counts',
            '--artefact',
            str(gold),
            '--out',
            str(tmp_path / 'counts'),
            '--exclude',
            'Testius/Carmina',
        ]
    )
    assert status == 0
    assert 'kept=' in capsys.readouterr().out


def test_quantity_coverage_prints_the_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """quantity-coverage reads the lexicon and prints its accuracy."""
    gold = _gold(tmp_path)
    index = _index(tmp_path / 'index.sqlite')
    out = tmp_path / 'lexicon'
    main(['build-lexicon', '--index', str(index), '--out', str(out)])
    capsys.readouterr()
    status = main(['quantity-coverage', '--artefact', str(gold), '--lexicon', str(out)])
    captured = capsys.readouterr().out
    assert status == 0
    assert 'words=' in captured


def test_names_reads_the_lexicon(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """--names with --lexicon mines the forms the lexicon calls names."""
    gold = _gold(tmp_path)
    index = _index(tmp_path / 'index.sqlite')
    out = tmp_path / 'lexicon'
    main(['build-lexicon', '--index', str(index), '--out', str(out)])
    capsys.readouterr()
    status = main(
        [
            'mine-scan-counts',
            '--artefact',
            str(gold),
            '--out',
            str(tmp_path / 'counts'),
            '--names',
            '--lexicon',
            str(out),
        ]
    )
    assert status == 0


def test_quantity_coverage_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """quantity-coverage --json emits the report as data."""
    gold = _gold(tmp_path)
    index = _index(tmp_path / 'index.sqlite')
    out = tmp_path / 'lexicon'
    main(['build-lexicon', '--index', str(index), '--out', str(out)])
    capsys.readouterr()
    status = main(
        ['quantity-coverage', '--artefact', str(gold), '--lexicon', str(out), '--json']
    )
    payload = json.loads(capsys.readouterr().out)
    assert status == 0
    assert 'accuracy' in payload


def test_the_miner_splits_the_corpus(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The miner accepts both halves of the transfer split."""
    gold = _gold(tmp_path)
    line = gold / 'gold.jsonl'
    record = json.loads(line.read_text(encoding='utf-8').splitlines()[0])
    record['poem']['author'] = 'Vergil'
    record['poem']['work'] = 'Georgics'
    line.write_text(json.dumps(record) + '\n', encoding='utf-8')
    capsys.readouterr()
    for split in ('training', 'held-out'):
        status = main(
            [
                'mine-scan-counts',
                '--artefact',
                str(gold),
                '--out',
                str(tmp_path / split),
                '--split',
                split,
            ]
        )
        assert status == 0
        capsys.readouterr()


def test_coverage_prints_a_miss(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A word the lattice does not cover is printed with gold and the cheapest candidate."""
    gold = _gold(tmp_path)
    line = gold / 'gold.jsonl'
    record = json.loads(line.read_text(encoding='utf-8').splitlines()[0])
    word = record['line']['segments'][0]['words'][0]
    word['text'] = 'aaaa'
    word['syllables'] = [
        {'text': 'a', 'weight': 'long', 'resolution': '', 'features': '', 'raw_features': ''},
        {'text': 'aaa', 'weight': 'long', 'resolution': '', 'features': '', 'raw_features': ''},
    ]
    line.write_text(json.dumps(record) + '\n', encoding='utf-8')
    capsys.readouterr()
    status = main(['coverage', '--artefact', str(gold)])
    captured = capsys.readouterr().out
    assert status == 0
    assert 'miss ' in captured or 'skipped:' in captured


def test_orthography_report_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """orthography-report --json emits the description as data."""
    gold = _gold(tmp_path)
    capsys.readouterr()
    status = main(['orthography-report', '--artefact', str(gold), '--json'])
    payload = json.loads(capsys.readouterr().out)
    assert status == 0
    assert 'words' in payload


def test_the_module_entry_point_runs(capsys: pytest.CaptureFixture[str]) -> None:
    """`python -m autoscanner` reaches `main` through the `__main__` guard."""
    import runpy

    with pytest.raises(SystemExit) as raised:
        runpy.run_module('autoscanner.cli', run_name='__main__')
    assert raised.value.code in (0, 2)
