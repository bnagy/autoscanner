"""Source defects are flagged only where the recording is unrecoverable."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from autoscanner.corpus.artefact import build_artefact
from autoscanner.corpus.hypotactic import read_document
from autoscanner.model import LineFlag


def _syllable(text: str) -> dict[str, str]:
    """Return a syllable mapping with a long weight and no marks."""
    return {'text': text, 'length': 'long', 'resolution': '', 'features': ''}


def _word(text: str, *syllables: str) -> dict[str, Any]:
    """Return a word mapping whose syllables spell it, or fail to."""
    return {'text': text, 'syllables': [_syllable(s) for s in syllables]}


def _line(number: str, *words: dict[str, Any]) -> dict[str, Any]:
    """Return a line mapping holding the given words in one segment."""
    return {
        'line number': number,
        'metre': 'hexameter',
        'segments': [{'speaker': '', 'words': list(words)}],
    }


def _author_file(directory: Path) -> Path:
    """Write an author file with one clean, one cosmetic and one defective line."""
    poem = {
        'poem number': 1,
        'poem title': '',
        'poem metre': 'hexameter',
        'poem content': [
            _line('1', _word('nox', 'nox')),
            _line('2', _word('exacta.', 'ex', 'acta')),
            _line('3', _word('Aegaeo', 'Ae', 'gae')),
        ],
    }
    data = {'Testius': {'Carmen': {'poems': [poem]}}}
    directory.mkdir(parents=True, exist_ok=True)
    (directory / 'author.json').write_text(json.dumps(data), encoding='utf-8')
    return directory / 'author.json'


def test_punctuation_alone_is_not_a_defect(tmp_path: Path) -> None:
    """A word whose syllables omit only its full stop is fine."""
    document = read_document(_author_file(tmp_path))
    assert LineFlag.SOURCE_DEFECT not in document.poems[0].lines[1].flags


def test_missing_letters_are_a_defect(tmp_path: Path) -> None:
    """A word whose syllables lost a vowel flags its line, and only that line."""
    lines = read_document(_author_file(tmp_path)).poems[0].lines
    assert LineFlag.SOURCE_DEFECT in lines[2].flags
    assert LineFlag.SOURCE_DEFECT not in lines[0].flags


def test_the_build_counts_defective_lines(tmp_path: Path) -> None:
    """The manifest separates defective lines from lines whose spelling merely differs."""
    manifest = build_artefact(_author_file(tmp_path / 'src').parent, tmp_path / 'out')
    assert manifest.counts['source_defect_lines'] == 1
    assert manifest.counts['word_text_mismatch'] == 2
