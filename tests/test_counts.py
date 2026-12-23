"""The syllable count a corpus uses a form with, where the letters leave it open."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from autoscanner.counts import (
    COUNTS_NAME,
    MANIFEST_NAME,
    Count,
    Counts,
    CountsError,
    ambiguous,
    capitalised_forms,
    cuts_of,
    looks_greek,
    mine_counts,
    write_counts,
)
from autoscanner.model import Line, Segment, Syllable, Weight, Word
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile

PROFILES = OrthographyProfiles(
    latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
    greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
)

FIXTURE_DIR = Path(__file__).parent / 'fixtures'


def test_a_count_without_a_key_is_refused(tmp_path: Path) -> None:
    """A counts record with no key is an error."""
    path = tmp_path / 'counts.jsonl'
    path.write_text(
        '{"key": "", "syllables": 1, "tokens": 1, "share": 1.0, "division": ""}\n',
        encoding='utf-8',
    )
    with pytest.raises(CountsError, match='has no key'):
        Counts.load(path)


def word(text: str, *syllables: str) -> Word:
    """Build a word whose syllables are the strings given."""
    return Word(
        text=text,
        syllables=tuple(Syllable(text=part, weight=Weight.SHORT) for part in syllables),
    )


def line(*words: Word) -> Line:
    """Build a line holding the words given."""
    return Line(
        index=0,
        number='1',
        meter='hexameter',
        segments=(Segment(speaker='', words=words),),
    )


def test_ambiguous_reads_the_letters() -> None:
    """A consonantal i or u and a vowel pair open the count; a plain word does not."""
    assert ambiguous('maria')
    assert ambiguous('troia')
    assert ambiguous('cui')
    assert ambiguous('quae')
    assert not ambiguous('arma')
    assert not ambiguous('sunt')
    assert not ambiguous('quod')
    assert not ambiguous('equus')


def test_mining_keeps_a_form_the_corpus_uses_one_way() -> None:
    """A form used with one count on every token is recorded, with its evidence."""
    lines = [line(word('maria', 'ma', 'ri', 'a')) for _ in range(3)]
    mined = mine_counts(lines, PROFILES, minimum_tokens=2)
    assert [count.key for count in mined.counts] == ['maria']
    count = mined.counts[0]
    assert count.syllables == 3
    assert count.tokens == 3
    assert count.share == 1.0
    assert count.division == 'ma|ri|a'


def test_mining_drops_a_form_used_two_ways() -> None:
    """A form the corpus uses both together and apart is not evidence for either."""
    lines = [line(word('troia', 'tro', 'ia'))] * 18 + [line(word('troia', 'tro', 'i', 'a'))] * 2
    mined = mine_counts(lines, PROFILES, minimum_tokens=2)
    assert mined.forms == 1
    assert mined.counts == ()


def test_mining_ignores_a_form_the_letters_settle() -> None:
    """A form whose letters fix the count is not recorded, since it would repeat them."""
    mined = mine_counts([line(word('arma', 'ar', 'ma'))] * 5, PROFILES, minimum_tokens=1)
    assert mined.forms == 0
    assert mined.counts == ()


def test_mining_honours_the_minimum_and_the_limit() -> None:
    """A form below the threshold is dropped, and the bound keeps the most frequent forms."""
    lines = [line(word('maria', 'ma', 'ri', 'a'))] * 3
    lines += [line(word('cui', 'cui'))] * 5
    lines += [line(word('seu', 'seu'))]
    mined = mine_counts(lines, PROFILES, minimum_tokens=2, limit=1)
    assert [count.key for count in mined.counts] == ['cui']
    assert mined.tokens == 9
    assert mined.kept_tokens == 5


def test_counts_round_trip_through_the_artefact(tmp_path: Path) -> None:
    """What is written is what is read, and the manifest digests the file."""
    mined = mine_counts([line(word('cui', 'cui'))] * 2, PROFILES, minimum_tokens=1)
    manifest = write_counts(mined, tmp_path, 'a fixture')
    assert (tmp_path / COUNTS_NAME).exists()
    assert (tmp_path / MANIFEST_NAME).exists()
    assert manifest['counts'] == {
        'forms': 1,
        'tokens': 2,
        'kept_forms': 1,
        'kept_tokens': 2,
    }
    loaded = Counts.load(tmp_path / COUNTS_NAME)
    assert loaded.of('cui') == Count(key='cui', syllables=1, tokens=2, share=1.0, division='cui')
    assert loaded.of('maria') is None


def test_loading_a_malformed_record_raises(tmp_path: Path) -> None:
    """A record missing a field is a load error rather than a silent default."""
    path = tmp_path / COUNTS_NAME
    path.write_text(json.dumps({'key': 'cui', 'syllables': 1}) + '\n', encoding='utf-8')
    with pytest.raises(CountsError):
        Counts.load(path)


def test_looks_greek_reads_the_borrowed_letters() -> None:
    """`y` and the onsets Latin does not use mark a name as Greek; plain Latin letters do not."""
    assert looks_greek('phoebus')
    assert looks_greek('cynthia')
    assert looks_greek('thalamos')
    assert looks_greek('euander')
    assert not looks_greek('ipse')
    assert not looks_greek('omnia')
    assert not looks_greek('canis')


def test_loading_a_duplicate_key_raises(tmp_path: Path) -> None:
    """Two records for one form is a load error, since one of them would be lost."""
    path = tmp_path / COUNTS_NAME
    record = json.dumps(
        {'key': 'cui', 'syllables': 1, 'tokens': 2, 'share': 1.0, 'division': 'cui'}
    )
    path.write_text(record + '\n' + record + '\n', encoding='utf-8')
    with pytest.raises(CountsError):
        Counts.load(path)


def test_capitalised_forms_proposes_names_but_not_line_starts() -> None:
    """A capital mid-line proposes a form; the capital every line begins with does not."""
    lines = [
        line(
            word('rēx', 'rēx'),
            word('Aeoliam', 'Ae', 'o', 'li', 'am'),
            word('Aeolus', 'Ae', 'o', 'lus'),
        ),
        line(word('Deos', 'De', 'ōs'), word('aeoliam', 'Ae', 'o', 'li', 'am')),
    ]
    proposed = capitalised_forms(lines, PROFILES)
    assert proposed == {'aeoliam', 'aeolus'}


def test_empty_counts_knows_nothing() -> None:
    """A record with no entries leaves every count to the division."""
    assert Counts.empty().of('cui') is None


def test_a_recorded_division_becomes_the_offsets_it_cuts_at() -> None:
    """`pul|vis` states a boundary after three letters, whatever was printed for the consonant."""
    assert cuts_of('pul|vis', 'puluis') == (3,)


def test_a_division_of_three_syllables_states_two_offsets() -> None:
    """Every syllable after the first begins at an offset, and the last one needs none."""
    assert cuts_of('me|di|ā|que', 'mediaque') == (2, 4, 5)


def test_macra_are_folded_away_before_the_division_is_read() -> None:
    """The artefact prints lengths, and a boundary is not a length."""
    assert cuts_of('mē|di|us', 'medius') == (2, 4)


def test_a_division_describing_other_letters_is_refused() -> None:
    """A division that does not spell the word is not evidence about the word."""
    assert cuts_of('pul|vis', 'puluus') is None


def test_a_division_with_no_letters_is_refused() -> None:
    """An empty division describes nothing rather than cutting at zero."""
    assert cuts_of('|', 'puluus') is None
