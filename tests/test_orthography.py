"""Profiles are data, and a word's letters do not depend on how it was printed."""

from __future__ import annotations

from pathlib import Path

import pytest

from autoscanner.orthography import (
    KB_ROOT,
    OrthographyProfile,
    OrthographyProfiles,
    ProfileError,
    detect,
    load_profile,
    normalise,
)

CLASSICAL = KB_ROOT / 'orthography' / 'classical.toml'
MEDIEVAL = KB_ROOT / 'orthography' / 'medieval.toml'
GREEK = KB_ROOT / 'orthography' / 'greek.toml'


def test_a_profile_without_a_profile_table_is_refused(tmp_path: Path) -> None:
    """A file that does not start with `[profile]` is refused."""
    path = tmp_path / 'profile.toml'
    path.write_text('[nucleus]\n', encoding='utf-8')
    with pytest.raises(ProfileError, match=r'no .profile. table'):
        load_profile(path)


def test_a_nucleus_without_a_join_cost_is_refused(tmp_path: Path) -> None:
    """A nucleus entry with no `join_cost` is refused."""
    path = tmp_path / 'profile.toml'
    path.write_text(
        '[profile]\nname = "test"\n\n[[nucleus]]\nletters = "ae"\nsource = "x"\n',
        encoding='utf-8',
    )
    with pytest.raises(ProfileError, match=r'no .join_cost.'):
        load_profile(path)


def test_a_ligature_is_counted() -> None:
    """A ligature is a letter the report counts."""
    assert detect(['æ']).ligatures == 1


def test_a_printed_j_is_consonantal() -> None:
    """A `j` is a consonant whatever follows it."""
    assert detect(['j']).consonants_written_i == 1


def test_an_i_before_a_vowel_is_consonantal() -> None:
    """An `i` before another vowel is read as the consonant it may stand for."""
    assert detect(['iam']).consonants_written_i == 1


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


@pytest.fixture(scope='module')
def greek() -> OrthographyProfile:
    """Return the profile Greek script is read through.

    Returns:
        The Greek transliteration profile.
    """
    return load_profile(GREEK)


def test_the_corpus_profiles_load(
    classical: OrthographyProfile, medieval: OrthographyProfile
) -> None:
    """Both profiles load, carry their name, and every entry carries its evidence."""
    assert classical.name == 'classical'
    assert medieval.name == 'medieval'
    for profile in (classical, medieval):
        assert profile.normalisations
        assert all(entry.evidence for entry in profile.normalisations)
        assert all(entry.evidence for entry in profile.nuclei)


def test_consonantal_spellings_normalise_to_the_vowel_letter(classical: OrthographyProfile) -> None:
    """`v` becomes `u` and `j` becomes `i`, and the printed character is kept."""
    word = normalise('silva', classical)
    assert word.normalised == 'silua'
    assert [letter.source for letter in word.letters] == list('silva')
    assert word.letters[3].char == 'u'


def test_macra_are_recorded_and_removed(classical: OrthographyProfile) -> None:
    """A long vowel keeps its mark as a flag and loses it as a character."""
    word = normalise('siluā', classical)
    assert word.normalised == 'silua'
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
    assert word.normalised == 'siluae'
    assert word.dropped == ((',', 6),)


def test_a_ligature_expands_into_two_letters(medieval: OrthographyProfile) -> None:
    """`æ` stands for `ae`, and both letters share the span of the character printed."""
    word = normalise('sæpe', medieval)
    assert word.normalised == 'saepe'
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
    assert one.normalised == other.normalised
    assert [letter.char for letter in one.letters] == [letter.char for letter in other.letters]
    assert [(letter.start, letter.end) for letter in one.letters] == [
        (letter.start, letter.end) for letter in other.letters
    ]


def test_a_pair_the_profile_is_silent_about_costs_one(classical: OrthographyProfile) -> None:
    """Silence is not evidence for a diphthong; an unlisted pair is two nuclei by default."""
    assert classical.join_cost('ae') == 0
    assert classical.join_cost('ei') == 1
    assert classical.join_cost('ii') == 1


def test_the_profile_names_the_pairs_it_reads_as_one_nucleus(
    classical: OrthographyProfile,
) -> None:
    """The pairs read as one nucleus at no cost are the profile's diphthongs."""
    assert classical.diphthongs == frozenset({'ae', 'au', 'oe'})


def test_the_loader_refuses_an_entry_without_a_source(tmp_path: Path) -> None:
    """An entry that cannot say where it came from is an error, not a default."""
    path = tmp_path / 'bad.toml'
    path.write_text(
        '[profile]\nname = "bad"\n\n[[normalise]]\nfrom = "v"\nto = "u"\n',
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


def test_the_greek_profile_loads(greek: OrthographyProfile) -> None:
    """The Greek profile names itself, and every entry carries its evidence."""
    assert greek.name == 'greek'
    assert all(entry.evidence for entry in greek.normalisations)
    assert all(entry.evidence for entry in greek.nuclei)
    assert greek.join_cost('ai') == 0
    assert greek.join_cost('ui') == 1


def test_a_greek_word_reduces_to_latin_letters(greek: OrthographyProfile) -> None:
    """Accents and breathings are dropped, and every letter keeps the character it came from."""
    word = normalise('ἄνδρα', greek)
    assert word.normalised == 'andra'
    assert [letter.source for letter in word.letters] == list('ἄνδρα')
    assert [(letter.start, letter.end) for letter in word.letters] == [
        (index, index + 1) for index in range(5)
    ]


def test_the_iota_subscript_is_a_second_letter(greek: OrthographyProfile) -> None:
    """`ῷ` is omega with an iota written under it, and the iota is read as a letter."""
    word = normalise('κοινῷ', greek)
    assert word.normalised == 'coinoi'
    assert word.letters[-1].char == 'i'
    assert word.letters[-1].source == 'ῷ'
    assert ('\u0342', 4) in word.dropped


def test_a_latin_profile_reads_no_greek(
    classical: OrthographyProfile, greek: OrthographyProfile
) -> None:
    """The same letters are nothing to a profile that has no normalisation for them."""
    assert normalise('ἄνδρα', greek).normalised == 'andra'
    assert normalise('ἄνδρα', classical).normalised == ''
    assert len(normalise('ἄνδρα', classical).dropped) == 5


def test_a_script_chooses_the_profile(
    classical: OrthographyProfile, greek: OrthographyProfile
) -> None:
    """A word is read in the script it is printed in, and one Greek letter decides it."""
    profiles = OrthographyProfiles(latin=classical, greek=greek)
    assert profiles.for_text('arma') is classical
    assert profiles.for_text('ἄνδρα') is greek
    assert profiles.for_text('σαπρoφαγεῖς') is greek  # noqa: RUF001


def test_a_homoglyph_is_read_as_the_letter_it_looks_like(greek: OrthographyProfile) -> None:
    """A Cyrillic omicron is a defect in the source; it is read as omicron and flagged."""
    word = normalise('πρоπίνειν', greek)
    assert word.normalised == 'propinein'
    assert any(normalisation.provisional for normalisation in greek.normalisations)


def test_the_report_counts_the_words_in_greek_script() -> None:
    """The detection report says how much of the text is Greek, since it is read differently."""
    report = detect(['arma', 'ἄνδρα', 'σαπρoφαγεῖς'])  # noqa: RUF001
    assert report.greek_words == 2
    assert report.foreign_words == 2

