"""Characters are classified and folded, and nothing about a word is decided here."""

from __future__ import annotations

import pytest

from autoscanner.text import fold, is_letter


@pytest.mark.parametrize(
    ('char', 'expected'),
    [
        ('a', ('a', False)),
        ('A', ('a', False)),
        ('ā', ('a', True)),
        ('Ā', ('a', True)),
        ('ȳ', ('y', True)),
        ('v', ('v', False)),
        ('j', ('j', False)),
    ],
)
def test_fold_removes_case_and_macra_only(char: str, expected: tuple[str, bool]) -> None:
    """The fold strips case and the macron, and leaves a consonantal spelling alone."""
    assert fold(char) == expected


@pytest.mark.parametrize('char', ['a', 'Z', 'ā', 'ȳ'])
def test_letters_are_letters(char: str) -> None:
    """Every Latin letter, plain or marked, is a letter."""
    assert is_letter(char)


@pytest.mark.parametrize('char', ['α', 'ὐ', '†', ',', ' ', '1', '—', '’'])  # noqa: RUF001
def test_non_letters_are_not_letters(char: str) -> None:
    """Greek, digits, punctuation and editorial marks are not Latin letters."""
    assert not is_letter(char)
