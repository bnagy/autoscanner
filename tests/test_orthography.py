"""Profiles are data, and a word's letters do not depend on how it was printed."""

from __future__ import annotations

from pathlib import Path

import pytest

from autoscanner.orthography import (
    KB_ROOT,
    OrthographyProfile,
    ProfileError,
    detect,
    load_profile,
    normalise,
)

CLASSICAL = KB_ROOT / 'orthography' / 'classical.toml'
MEDIEVAL = KB_ROOT / 'orthography' / 'medieval.toml'


@pytest.fixture(scope='module')
def classical() -> OrthographyProfile:
    """Return the classical profile.

    Returns:
        The profile the corpus is written in.
    """
    return load_profile(CLASSICAL)


@pytest.fixture(scope='module')
def medieval() -> OrthographyProfile:
    """Return the medieval profile.

    Returns:
        The profile for text that does not distinguish the pairs.
    """
    return load_profile(MEDIEVAL)


def test_the_corpus_profiles_load(
    classical: OrthographyProfile, medieval: OrthographyProfile
) -> None:
    """Both profiles load, carry their name, and every entry carries its evidence."""
    assert classical.name == 'classical'
    assert medieval.name == 'medieval'
    for profile in (classical, medieval):
        assert profile.folds
        assert all(entry.evidence for entry in profile.folds)
        assert all(entry.evidence for entry in profile.nuclei)


def test_consonantal_spellings_fold_to_the_vowel_letter(classical: OrthographyProfile) -> None:
    """`v` becomes `u` and `j` becomes `i`, and the printed character is kept."""
    word = normalise('silva', classical)
    assert word.folded == 'silua'
    assert [letter.source for letter in word.letters] == list('silva')
    assert word.letters[3].char == 'u'


def test_macra_are_recorded_and_removed(classical: OrthographyProfile) -> None:
    """A long vowel keeps its mark as a flag and loses it as a character."""
    word = normalise('siluā', classical)
    assert word.folded == 'silua'
    assert [letter.long for letter in word.letters] == [False, False, False, False, True]


def test_spans_point_back_into_the_printed_word(classical: OrthographyProfile) -> None:
    """Every letter's span recovers the character it came from."""
    for surface in ('silvae', 'Aenēās,', '†', '...', 'pinguis'):
        word = normalise(surface, classical)
        for letter in word.letters:
            assert surface[letter.start : letter.end] == letter.source
        assert [letter.start for letter in word.letters] == sorted(
            letter.start for letter in word.letters
        )


def test_non_letters_are_dropped_with_their_offsets(classical: OrthographyProfile) -> None:
    """Punctuation and editorial marks are recorded rather than silently lost."""
    word = normalise('silvae,', classical)
    assert word.folded == 'siluae'
    assert word.dropped == ((',', 6),)


def test_a_ligature_expands_into_two_letters(medieval: OrthographyProfile) -> None:
    """`æ` stands for `ae`, and both letters share the span of the character printed."""
    word = normalise('sæpe', medieval)
    assert word.folded == 'saepe'
    assert [(letter.char, letter.start, letter.end) for letter in word.letters[1:3]] == [
        ('a', 1, 2),
        ('e', 1, 2),
    ]


@pytest.mark.parametrize(
    ('first', 'second'),
    [
        ('silvae', 'siluae'),
        ('cuius', 'cujus'),
        ('Troia', 'Troja'),
        ('iam', 'jam'),
    ],
)
def test_the_spelling_is_not_read(
    classical: OrthographyProfile, first: str, second: str
) -> None:
    """Two spellings of one word reduce to the same letters, differing only in what was printed."""
    one = normalise(first, classical)
    other = normalise(second, classical)
    assert one.folded == other.folded
    assert [letter.char for letter in one.letters] == [letter.char for letter in other.letters]
    assert [(letter.start, letter.end) for letter in one.letters] == [
        (letter.start, letter.end) for letter in other.letters
    ]


def test_a_pair_the_profile_is_silent_about_costs_one(classical: OrthographyProfile) -> None:
    """Silence is not evidence for a diphthong; an unlisted pair is two nuclei by default."""
    assert classical.join_cost('ae') == 0
    assert classical.join_cost('ei') == 1
    assert classical.join_cost('ii') == 1


def test_the_loader_refuses_an_entry_without_a_source(tmp_path: Path) -> None:
    """An entry that cannot say where it came from is an error, not a default."""
    path = tmp_path / 'bad.toml'
    path.write_text(
        '[profile]\nname = "bad"\n\n[[fold]]\nfrom = "v"\nto = "u"\n',
        encoding='utf-8',
    )
    with pytest.raises(ProfileError):
        load_profile(path)


def test_the_loader_refuses_a_profile_without_a_name(tmp_path: Path) -> None:
    """A profile has to say what it describes."""
    path = tmp_path / 'bad.toml'
    path.write_text('[profile]\ndescription = "nameless"\n', encoding='utf-8')
    with pytest.raises(ProfileError):
        load_profile(path)


def test_the_loader_refuses_a_non_integer_join_cost(tmp_path: Path) -> None:
    """A cost is a number; text where a number belongs is an error."""
    path = tmp_path / 'bad.toml'
    path.write_text(
        '[profile]\nname = "bad"\n\n[[nucleus]]\nletters = "ae"\njoin_cost = "free"\n'
        'source = "nowhere"\n',
        encoding='utf-8',
    )
    with pytest.raises(ProfileError):
        load_profile(path)


def test_the_report_describes_how_a_text_spells() -> None:
    """The detection report counts the spellings a reader has to know about."""
    greek = '\u03b1\u1f50\u03c4\u1f78\u03c2'
    report = detect(['silvae', 'siluae', 'caelum', 'Aen\u0113\u0101s,', greek])
    assert report.words == 5
    assert report.consonants_written_u == 2
    assert report.vowels_written_u == 1
    assert report.macra_words == 1
    assert report.foreign_words == 1
    assert ('ae', 4) in report.digraphs
    assert (',', 1) in report.outside_alphabet


def test_the_report_is_json_ready() -> None:
    """The report serialises, and carries the digraph counts."""
    payload = detect(['caelum']).as_dict()
    assert payload['words'] == 1
    assert payload['digraphs']['ae'] == 1

