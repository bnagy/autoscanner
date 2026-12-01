"""Characters are classified and normalised, and nothing about a word is decided here."""

from __future__ import annotations

import pytest

from autoscanner.text import decompose, is_greek_letter, is_letter, normalise_char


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
def test_normalise_char_removes_case_and_macra_only(char: str, expected: tuple[str, bool]) -> None:
    """The normalisation strips case and the macron, and leaves a consonantal spelling alone."""
    assert normalise_char(char) == expected


@pytest.mark.parametrize('char', ['a', 'Z', 'ā', 'ȳ'])
def test_letters_are_letters(char: str) -> None:
    """Every Latin letter, plain or marked, is a letter."""
    assert is_letter(char)


@pytest.mark.parametrize('char', ['α', 'ὐ', '†', ',', ' ', '1', '—', '’'])  # noqa: RUF001
def test_non_letters_are_not_letters(char: str) -> None:
    """Greek, digits, punctuation and editorial marks are not Latin letters."""
    assert not is_letter(char)


@pytest.mark.parametrize('char', ['α', 'ὐ', 'Ἄ', 'ῷ', 'ς'])  # noqa: RUF001
def test_greek_letters_are_recognised(char: str) -> None:
    """A Greek letter counts as Greek whether or not it carries marks."""
    assert is_greek_letter(char)


@pytest.mark.parametrize('char', ['a', 'ā', '†', ',', 'о'])  # noqa: RUF001
def test_a_latin_letter_or_another_script_is_not_greek(char: str) -> None:
    """Latin is not Greek, and Cyrillic is a third script rather than a Greek one."""
    assert not is_greek_letter(char)


@pytest.mark.parametrize(
    ('char', 'expected'),
    [
        ('α', ('α', ())),  # noqa: RUF001
        ('Α', ('α', ())),  # noqa: RUF001
        ('ἄ', ('α', ('\u0313', '\u0301'))),  # noqa: RUF001
        ('ᾳ', ('α', ('\u0345',))),  # noqa: RUF001
        ('ῷ', ('ω', ('\u0342', '\u0345'))),
    ],
)
def test_decompose_separates_the_base_letter_from_its_marks(
    char: str, expected: tuple[str, tuple[str, ...]]
) -> None:
    """The accent, the breathing and the iota subscript are marks, the vowel is the letter."""
    assert decompose(char) == expected
