"""Rules are mined from part of the corpus and load back as the syllabifier's rules."""

from __future__ import annotations

from pathlib import Path

from autoscanner.mine import mine_syllable_rules, render_rules, write_rules
from autoscanner.model import Line, Segment, Syllable, Weight, Word
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile
from autoscanner.syllabify import load_rules


def _profiles() -> OrthographyProfiles:
    """Return the two profiles a document is read through.

    Returns:
        The Latin and Greek profiles, with the choice between them.
    """
    return OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )


def _line(text: str, syllables: tuple[str, ...]) -> Line:
    """Return a one-word line.

    Args:
        text: The word as printed.
        syllables: The syllable texts gold gives it.

    Returns:
        The line.
    """
    word = Word(
        text=text,
        syllables=tuple(Syllable(text=s, weight=Weight.LONG) for s in syllables),
    )
    segment = Segment(speaker='', words=(word,))
    return Line(index=0, number='1', meter='hexameter', segments=(segment,))


def test_a_cluster_is_counted_where_gold_splits_it() -> None:
    """`patrem` gives `tr` shared one and one only if gold says so, and the count is kept."""
    lines = [_line('patrem', ('pat', 'rem')), _line('patrem', ('pat', 'rem'))]
    mined = mine_syllable_rules(lines, _profiles())
    assert mined.clusters['tr'][1] == 2
    assert mined.sounds == 2


def test_the_open_letters_are_counted_by_their_reading() -> None:
    """A vocalic `i` before a vowel counts as a nucleus, a consonantal one as an onset."""
    vocalic = mine_syllable_rules([_line('gratia', ('gra', 'ti', 'a'))], _profiles())
    consonantal = mine_syllable_rules([_line('gratia', ('gra', 'tia'))], _profiles())
    assert vocalic.vocalic == 1
    assert vocalic.consonantal == 0
    assert consonantal.consonantal == 1
    assert consonantal.vocalic == 0


def test_a_greek_word_is_mined_as_its_transliteration() -> None:
    """Greek is read through its own profile, so a Greek word's clusters are counted too."""
    mined = mine_syllable_rules([_line('ἄνδρα', ('ἄν', 'δρα'))], _profiles())
    assert mined.sounds == 1
    assert mined.clusters['ndr'][1] == 1


def test_the_rendered_rules_carry_the_digraph_consonants(tmp_path: Path) -> None:
    """`ph`, `th` and `ch` are rules rather than counts, so they are in every mined file."""
    path = tmp_path / 'rules.toml'
    path.write_text(
        render_rules(mine_syllable_rules([_line('silva', ('sil', 'va'))], _profiles()), 'a test'),
        encoding='utf-8',
    )
    assert load_rules(path).singles == frozenset({'ph', 'th', 'ch'})


def test_the_rendered_rules_load_back(tmp_path: Path) -> None:
    """What the miner writes is a rules file the syllabifier can read."""
    lines = [_line('patrem', ('pat', 'rem')), _line('silva', ('sil', 'va'))]
    path = tmp_path / 'rules.toml'
    path.write_text(
        render_rules(mine_syllable_rules(lines, _profiles()), 'a test', minimum=1),
        encoding='utf-8',
    )
    rules = load_rules(path)
    assert 'tr' in rules.clusters
    assert rules.clusters['tr'][0] == 1
    assert 'qu' in rules.indivisible
    assert rules.singles == frozenset({'ph', 'th', 'ch'})
    assert rules.is_onset('p')
    assert not rules.is_onset('tr')


def test_the_majority_reading_is_the_free_one(tmp_path: Path) -> None:
    """The cost ordering follows the counts rather than a fixed preference."""
    lines = [_line('gratia', ('gra', 'ti', 'a')), _line('gratia', ('gra', 'ti', 'a'))]
    mined = mine_syllable_rules(lines, _profiles())
    assert mined.vocalic > mined.consonantal
    path = tmp_path / 'rules.toml'
    path.write_text(render_rules(mined, 'a test', minimum=1), encoding='utf-8')
    rules = load_rules(path)
    assert rules.consonantal_cost == 1
    assert rules.vocalic_cost == 0


def test_a_word_the_syllables_do_not_spell_is_skipped() -> None:
    """A word whose syllables do not join to it contributes nothing."""
    assert mine_syllable_rules([_line('patrem', ('pat', 'rem', 'x'))], _profiles()).sounds == 0


def test_a_syllable_with_no_vowel_has_no_boundary() -> None:
    """A consonant-only syllable cannot supply a vowel for the cluster count."""
    assert mine_syllable_rules([_line('silva', ('s', 'ilva'))], _profiles()).sounds == 1


def test_the_consonantal_letter_inside_qu_and_gu_is_counted() -> None:
    """A division inside `qu` or `gu` is counted rather than treated as an onset."""
    assert mine_syllable_rules([_line('quae', ('q', 'uae'))], _profiles()).sounds == 1


def test_a_cluster_with_a_second_reading_renders_it(tmp_path: Path) -> None:
    """A cluster the corpus cuts two ways records both, the second as `also`."""
    lines = [_line('patrem', ('pat', 'rem')), _line('patrem', ('pa', 'trem'))]
    mined = mine_syllable_rules(lines, _profiles())
    assert len(mined.clusters['tr']) >= 2
    path = tmp_path / 'rules.toml'
    path.write_text(render_rules(mined, 'a test', minimum=1), encoding='utf-8')
    assert 'also =' in path.read_text(encoding='utf-8')


def test_write_rules_writes_the_file(tmp_path: Path) -> None:
    """`write_rules` writes what `render_rules` renders and returns the path."""
    mined = mine_syllable_rules([_line('patrem', ('pat', 'rem'))], _profiles())
    path = write_rules(mined, tmp_path / 'rules.toml', 'a test')
    assert path.exists()
    assert '[[onset]]' in path.read_text(encoding='utf-8')
