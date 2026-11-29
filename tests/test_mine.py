"""Rules are mined from part of the corpus and load back as the syllabifier's rules."""

from __future__ import annotations

from pathlib import Path

from autoscanner.mine import mine_syllable_rules, render_rules
from autoscanner.model import Line, Segment, Syllable, Weight, Word
from autoscanner.orthography import KB_ROOT, load_profile
from autoscanner.syllabify import load_rules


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
    profile = load_profile(KB_ROOT / 'orthography' / 'classical.toml')
    lines = [_line('patrem', ('pat', 'rem')), _line('patrem', ('pat', 'rem'))]
    mined = mine_syllable_rules(lines, profile)
    assert mined.clusters['tr'][1] == 2
    assert mined.sounds == 2


def test_the_open_letters_are_counted_by_their_reading() -> None:
    """A vocalic `i` before a vowel counts as a nucleus, a glide counts as an onset."""
    profile = load_profile(KB_ROOT / 'orthography' / 'classical.toml')
    vocalic = mine_syllable_rules([_line('gratia', ('gra', 'ti', 'a'))], profile)
    glide = mine_syllable_rules([_line('gratia', ('gra', 'tia'))], profile)
    assert vocalic.vocalic == 1
    assert vocalic.consonantal == 0
    assert glide.consonantal == 1
    assert glide.vocalic == 0


def test_the_rendered_rules_load_back(tmp_path: Path) -> None:
    """What the miner writes is a rules file the syllabifier can read."""
    profile = load_profile(KB_ROOT / 'orthography' / 'classical.toml')
    lines = [_line('patrem', ('pat', 'rem')), _line('silva', ('sil', 'va'))]
    path = tmp_path / 'rules.toml'
    path.write_text(
        render_rules(mine_syllable_rules(lines, profile), 'a test', minimum=1),
        encoding='utf-8',
    )
    rules = load_rules(path)
    assert 'tr' in rules.clusters
    assert rules.clusters['tr'][0] == 1
    assert 'qu' in rules.indivisible
    assert rules.doubles == frozenset({'x', 'z'})
    assert rules.is_onset('p')
    assert not rules.is_onset('tr')


def test_the_majority_reading_is_the_free_one(tmp_path: Path) -> None:
    """The cost ordering follows the counts rather than a fixed preference."""
    profile = load_profile(KB_ROOT / 'orthography' / 'classical.toml')
    lines = [_line('gratia', ('gra', 'ti', 'a')), _line('gratia', ('gra', 'ti', 'a'))]
    mined = mine_syllable_rules(lines, profile)
    assert mined.vocalic > mined.consonantal
    path = tmp_path / 'rules.toml'
    path.write_text(render_rules(mined, 'a test', minimum=1), encoding='utf-8')
    rules = load_rules(path)
    assert rules.consonantal_cost == 1
    assert rules.vocalic_cost == 0
