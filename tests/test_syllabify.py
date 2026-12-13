"""Divisions are enumerated, ranked, and bounded, and never depend on the printing."""

from __future__ import annotations

from itertools import pairwise

import pytest

from autoscanner.orthography import KB_ROOT, OrthographyProfile, load_profile, normalise
from autoscanner.syllabify import (
    MAX_DIVISIONS,
    SyllableRules,
    divisions,
    load_rules,
    roles,
    spans,
    syllables,
)
from autoscanner.text import is_foreign_letter

CLASSICAL = KB_ROOT / 'orthography' / 'classical.toml'
GREEK = KB_ROOT / 'orthography' / 'greek.toml'
LATIN = KB_ROOT / 'syllabify' / 'latin.toml'


@pytest.fixture(scope='module')
def profile() -> OrthographyProfile:
    """Return the classical profile.

    Returns:
        The profile the corpus is written in.
    """
    return load_profile(CLASSICAL)


@pytest.fixture(scope='module')
def greek() -> OrthographyProfile:
    """Return the Greek profile.

    Returns:
        The profile Greek script is read through.
    """
    return load_profile(GREEK)



@pytest.fixture(scope='module')
def rules() -> SyllableRules:
    """Return the Latin syllable rules.

    Returns:
        The rules mined from the corpus.
    """
    return load_rules(LATIN)


def _first(word: str, profile: OrthographyProfile, rules: SyllableRules) -> tuple[str, ...]:
    """Return the cheapest division of *word* as syllables.

    Args:
        word: The word as printed.
        profile: The orthography to read it in.
        rules: The rules in force.

    Returns:
        The syllables of the cheapest division.
    """
    lattice = divisions(normalise(word, profile), profile, rules)
    return syllables(lattice.word, lattice.divisions[0])


@pytest.mark.parametrize(
    ('word', 'expected'),
    [
        ('silva', ('sil', 'ua')),
        ('silvae', ('sil', 'uae')),
        ('pinguis', ('pin', 'guis')),
        ('patrem', ('pa', 'trem')),
        ('nocte', ('noc', 'te')),
        ('iam', ('iam',)),
        ('caelum', ('cae', 'lum')),
        ('Aenēās', ('ae', 'ne', 'as')),
    ],
)
def test_the_cheapest_division_follows_the_corpus(
    word: str, expected: tuple[str, ...], profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """The ranking puts the corpus's own reading first."""
    assert _first(word, profile, rules) == expected


def test_a_three_syllable_reading_is_always_available(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """`siluae` carries the reading Epodes 13.2 needs, at a cost, not instead of the cheaper one."""
    lattice = divisions(normalise('siluae', profile), profile, rules)
    readings = [
        (syllables(lattice.word, division), division.cost) for division in lattice.divisions
    ]
    assert readings[0] == (('sil', 'uae'), 0)
    assert (('si', 'lu', 'ae'), 1) in readings


@pytest.mark.parametrize('spelling', ['silvae', 'siluae'])
def test_the_spelling_does_not_change_the_lattice(
    spelling: str, profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """Two spellings of one word yield the same divisions, costs and order.

    The corpus prints `v` for a consonantal `u` and `j` for a consonantal `i`, and a division may
    still read the letter as a nucleus — gold divides `silvae` `si|lu|ae` at Epodes 13.2 — so the
    lattice offers both readings whatever the spelling, and the printed letter settles only what a
    word begins with, which is where an elision stands.
    """
    other = 'siluae' if spelling == 'silvae' else 'silvae'
    one = divisions(normalise(spelling, profile), profile, rules)
    two = divisions(normalise(other, profile), profile, rules)
    assert [(d.cuts, d.cost) for d in one.divisions] == [(d.cuts, d.cost) for d in two.divisions]


def test_a_letter_of_another_script_is_not_a_latin_letter() -> None:
    """Greek is a letter, just not one this analyser reads; punctuation is neither."""
    assert is_foreign_letter('\u03b1')
    assert is_foreign_letter('\u1f50')
    assert not is_foreign_letter('a')
    assert not is_foreign_letter('ā')
    assert not is_foreign_letter('†')
    assert not is_foreign_letter('—')


def test_greek_words_get_their_own_note(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """A Greek word is not an unscannable Latin word, and the report says which it is."""
    greek = divisions(normalise('\u03b1\u1f50\u03c4\u1f78\u03c2', profile), profile, rules)
    assert greek.notes == ('non_latin_script',)
    marks = divisions(normalise('†', profile), profile, rules)
    assert marks.notes == ('no_letters',)
    """Every syllable's span is contiguous, they run in order, and together they cover the word."""
    word = normalise('Aenēās,', profile)
    lattice = divisions(word, profile, rules)
    for division in lattice.divisions:
        pieces = spans(word, division)
        assert pieces[0][0] == 0
        assert pieces[-1][1] == 6
        for (start, end), (next_start, _) in pairwise(pieces):
            assert start < end
            assert end == next_start


def test_a_word_with_no_vowel_has_no_lattice(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """Consonants alone are not a syllable, and the note says so."""
    lattice = divisions(normalise('st', profile), profile, rules)
    assert not lattice.divisions
    assert lattice.notes == ('no_nucleus',)


def test_a_word_with_no_letters_has_no_lattice(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """Punctuation alone produces the empty lattice, with a note."""
    lattice = divisions(normalise('—', profile), profile, rules)
    assert not lattice.divisions
    assert lattice.notes == ('no_letters',)


def test_the_lattice_is_bounded(profile: OrthographyProfile, rules: SyllableRules) -> None:
    """No chosen word comes near the bound, and the bound is declared."""
    for word in ('aeiouaeiouaeiou', 'siluae', 'Amphitryōniadēs'):
        lattice = divisions(normalise(word, profile), profile, rules)
        assert len(lattice.divisions) <= MAX_DIVISIONS


def test_qu_is_never_divided(profile: OrthographyProfile, rules: SyllableRules) -> None:
    """No division of a `qu` word puts a boundary inside `qu`."""
    word = normalise('quae', profile)
    lattice = divisions(word, profile, rules)
    for division in lattice.divisions:
        for cut in division.cuts:
            assert word.normalised[cut - 1 : cut + 1] != 'qu'


def test_a_greek_word_divides_as_its_transliteration(
    greek: OrthographyProfile, rules: SyllableRules
) -> None:
    """Gold divisions of Greek words are reproduced from the transliterated letters."""
    assert _first('ἄνδρα', greek, rules) == ('an', 'dra')
    assert _first('κοινὰ', greek, rules) == ('coi', 'na')
    assert _first('ψυχή', greek, rules) == ('psu', 'che')

    # Gold's division of Ἀλάτριον is morphological: it closes the first syllable with `l` and
    # puts the glide in a syllable of its own. Both are reachable; the ranking prefers the other.
    lattice = divisions(normalise('Ἀλάτριον', greek), greek, rules)
    readings = [syllables(lattice.word, division) for division in lattice.divisions]
    assert ('a', 'la', 'tri', 'on') in readings
    assert readings[0] == ('a', 'latr', 'ion')


def test_the_digraph_consonant_is_one_consonant(
    greek: OrthographyProfile, profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """`ph`, `th` and `ch` are one sound each (Allen p. 40), so the cheapest reading never splits a
    digraph; a division that does split one is present, at a cost."""
    digraphs = ('ph', 'th', 'ch')
    for text, which in (('philosophia', profile), ('ἐφέλκεται', greek), ('Achaea', profile)):
        lattice = divisions(normalise(text, which), which, rules)
        assert lattice.divisions
        cheapest = lattice.divisions[0]
        for cut in cheapest.cuts:
            assert lattice.word.normalised[cut - 1 : cut + 1] not in digraphs
        for division in lattice.divisions:
            if any(lattice.word.normalised[cut - 1 : cut + 1] in digraphs for cut in division.cuts):
                assert division.cost >= 1
        assert any(
            lattice.word.normalised[cut - 1 : cut + 1] in digraphs
            for division in lattice.divisions
            for cut in division.cuts
        )


def test_gold_closes_a_greek_syllable_with_the_digraph(
    greek: OrthographyProfile, rules: SyllableRules
) -> None:
    """The corpus divides ἐφ|έλ|κε|ται, which waits in the lattice behind the onset reading."""
    lattice = divisions(normalise('ἐφέλκεται', greek), greek, rules)
    readings = [
        (syllables(lattice.word, division), division.cost) for division in lattice.divisions
    ]
    assert readings[0] == (('e', 'phel', 'ce', 'tai'), 0)
    assert (('eph', 'el', 'ce', 'tai'), 1) in readings


def test_a_letter_standing_for_two_consonants_goes_left(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """`x` stands for two consonants, so the letter closes the syllable before it.

    The first of its two consonants closes the syllable before (Allen p. 45), so `axis` is `ax|is`
    and the `ax` is heavy by position; the reading that heads the `x`, which the corpus's division
    tool uses, stays in the lattice at a cost.
    """
    lattice = divisions(normalise('axis', profile), profile, rules)
    readings = [(syllables(lattice.word, d), d.cost) for d in lattice.divisions]
    assert readings[0] == (('ax', 'is'), 0)
    assert (('a', 'xis'), 1) in readings
    assert spans(lattice.word, lattice.divisions[0]) == ((0, 2), (2, 4))
    """`u` and `i` before a vowel are open; everything else is settled."""
    assert roles(normalise('siluae', profile)) == (
        'consonant',
        'vowel',
        'consonant',
        'ambiguous',
        'vowel',
        'vowel',
    )
    assert roles(normalise('quae', profile)) == (
        'consonant',
        'consonant',
        'vowel',
        'vowel',
    )
