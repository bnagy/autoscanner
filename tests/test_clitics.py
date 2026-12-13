"""The splitter separates a host from the clitic or contraction a token carries."""

from __future__ import annotations

import sqlite3
from dataclasses import fields
from pathlib import Path

import pytest

from autoscanner.clitics import (
    Analysis,
    Clitic,
    CliticsError,
    Evidence,
    Kind,
    SetIndex,
    SqliteIndex,
    analyse,
    load_clitics,
    normalise,
    restore,
    split,
)
from autoscanner.orthography import KB_ROOT

CLITICS = KB_ROOT / 'clitics' / 'latin.toml'


@pytest.fixture(scope='module')
def clitics() -> tuple[Clitic, ...]:
    """Return the committed clitics.

    Returns:
        The enclitics, longest first.
    """
    return load_clitics(CLITICS)


def test_the_committed_clitics_carry_their_evidence(clitics: tuple[Clitic, ...]) -> None:
    """Every clitic states its spelling, its slot and what its length rests on."""
    assert {clitic.text for clitic in clitics} == {'que', 'ne', 'ue'}
    assert all(clitic.source for clitic in clitics)
    assert all(clitic.lengths for clitic in clitics)
    assert clitics[0].text == 'que'


def test_the_fold_makes_v_and_u_the_same(clitics: tuple[Clitic, ...]) -> None:
    """A text written with v and one written with u normalise alike."""
    assert normalise('vulgus') == normalise('uulgus') == 'uulgus'
    assert normalise('jam') == 'iam'


def test_an_attested_token_is_not_split_at_rank_zero(
    clitics: tuple[Clitic, ...],
) -> None:
    """`usque` and `ave` are words, so their splits rank below leaving them whole."""
    index = SetIndex(['usque', 'ave', 'disquisitione', 'statue'])
    for token in ('usque', 'ave', 'disquisitione', 'statue'):
        found = analyse(token, index, clitics)
        assert all(analysis.rank > 0 for analysis in found), token
        assert all(analysis.evidence is Evidence.ATTESTED_WHOLE for analysis in found), token


def test_the_ave_reading_is_still_offered(clitics: tuple[Clitic, ...]) -> None:
    """`ave` can be `a` plus `-ve`, so the split survives below the whole word."""
    found = analyse('ave', SetIndex(['ave', 'a']), clitics)
    assert [analysis.words for analysis in found] == [('a', 've')]
    assert found[0].rank == 1


def test_an_enclitic_is_split_from_a_known_host(clitics: tuple[Clitic, ...]) -> None:
    """`abitusque` is `abitus` and `que`, and the host is an indexed form."""
    found = split('abitusque', SetIndex(['abitus']), clitics)
    assert found[0].words == ('abitus', 'que')
    assert found[0].evidence is Evidence.HOST_FORM
    assert found[0].rank == 0
    assert found[0].host_end == 6
    assert found[0].clitic is not None
    assert found[0].clitic.text == 'que'


def test_a_lemma_host_is_ranked_below_a_form(clitics: tuple[Clitic, ...]) -> None:
    """A host the index holds only as a lemma is still a host, ranked below a form."""
    found = split('acamasque', SetIndex([], ['acamas']), clitics)
    assert found[0].words == ('acamas', 'que')
    assert found[0].evidence is Evidence.HOST_LEMMA


def test_the_ablative_is_not_split_when_it_is_attested(clitics: tuple[Clitic, ...]) -> None:
    """`disquisitione` is a form, so nothing splits it at rank 0; unattested, it splits."""
    attested = split('disquisitione', SetIndex(['disquisitione']), clitics)
    assert attested
    assert attested[0].rank > 0
    absent = split('disquisitione', SetIndex(['disquisitio']), clitics)
    assert absent[0].words == ('disquisitio', 'ne')
    assert absent[0].rank == 0


def test_a_host_must_be_a_word(clitics: tuple[Clitic, ...]) -> None:
    """`aeque` leaves `ae`, which the index does not know, so no split is offered."""
    assert split('aeque', SetIndex(['rosaque']), clitics) == ()
    found = split('ave', SetIndex(['a']), clitics)
    assert found[0].words == ('a', 've')


def test_the_longest_clitic_is_offered_first(clitics: tuple[Clitic, ...]) -> None:
    """`que` ends in the letters of `ue`, and the coordinating particle is offered first."""
    found = split('abitusque', SetIndex(['abitus', 'abitusq']), clitics)
    assert [analysis.clitic.text for analysis in found if analysis.clitic] == ['que', 'ue']


def test_the_analysis_carries_no_quantity() -> None:
    """The result names words and offsets, and no length, weight or syllable."""
    names = {field.name for field in fields(Analysis)}
    assert names == {'kind', 'words', 'host_end', 'clitic', 'evidence', 'rank'}


def test_prodelision_restores_the_copula(clitics: tuple[Clitic, ...]) -> None:
    """`damnast` is `damna` and `est`, and the host keeps the vowel prodelision leaves."""
    found = restore('damnast', SetIndex(['damna']), clitics)
    assert found[0].kind is Kind.PRODELISION
    assert found[0].words == ('damna', 'est')
    assert found[0].host_end == 5
    assert found[0].clitic is None


def test_prodelision_after_m_and_s(clitics: tuple[Clitic, ...]) -> None:
    """`probatumst` restores a host in `m`, `Interemptust` one in `s` the token hides."""
    after_m = restore('probatumst', SetIndex(['probatum']), clitics)
    assert after_m[0].words == ('probatum', 'est')
    after_s = restore('Interemptust', SetIndex(['Interemptus']), clitics)
    assert after_s[0].words == ('Interemptus', 'est')
    assert after_s[0].host_end == len('Interemptust') - 2


def test_a_contraction_that_is_a_word_is_not_restored(clitics: tuple[Clitic, ...]) -> None:
    """`est` and `post` are words, so nothing is restored at rank 0; `amorst` is no shape."""
    for token in ('est', 'post'):
        found = restore(token, SetIndex([token, 'po', 'e']), clitics)
        assert all(analysis.rank > 0 for analysis in found), token
    assert restore('amorst', SetIndex(['amor']), clitics) == ()


def test_the_splitter_is_pure(clitics: tuple[Clitic, ...]) -> None:
    """The same token and index give the same analyses twice."""
    index = SetIndex(['abitus', 'damna'])
    assert analyse('abitusque', index, clitics) == analyse('abitusque', index, clitics)


def test_a_clitic_without_a_field_is_refused(tmp_path: Path) -> None:
    """A clitic that states no slot is refused rather than guessed at."""
    path = tmp_path / 'clitics.toml'
    path.write_text(
        '[[clitic]]\ntext = "que"\nsource = "x"\n', encoding='utf-8'
    )
    with pytest.raises(CliticsError, match=r'no .slot.'):
        load_clitics(path)


def test_the_sqlite_index_answers_both_questions(tmp_path: Path) -> None:
    """The index reads forms and lemmas from the two tables and closes cleanly."""
    path = tmp_path / 'index.sqlite'
    connection = sqlite3.connect(path)
    connection.execute('CREATE TABLE forms (key TEXT)')
    connection.execute('CREATE TABLE lemmas (key TEXT)')
    connection.execute("INSERT INTO forms VALUES ('abitus')")
    connection.execute("INSERT INTO lemmas VALUES ('acamas')")
    connection.commit()
    connection.close()
    index = SqliteIndex(path)
    assert index.is_form('abitus')
    assert not index.is_form('acamas')
    assert index.is_lemma('acamas')
    assert not index.is_lemma('abitus')
    index.close()


def test_prodelision_when_the_whole_token_is_attested(clitics: tuple[Clitic, ...]) -> None:
    """A token the index knows whole still offers the restored reading, below rank 0."""
    found = restore('damnast', SetIndex(['damnast']), clitics)
    assert found[0].words == ('damna', 'est')
    assert found[0].evidence is Evidence.ATTESTED_WHOLE
    assert found[0].rank == 1


def test_prodelision_from_a_lemma(clitics: tuple[Clitic, ...]) -> None:
    """A host the index holds only as a lemma is still restored."""
    found = restore('damnast', SetIndex([], ['damna']), clitics)
    assert found[0].evidence is Evidence.HOST_LEMMA


def test_an_empty_token_has_no_analysis(clitics: tuple[Clitic, ...]) -> None:
    """A token with no letters is not a word and has no readings."""
    assert analyse('', SetIndex(['abitus']), clitics) == ()
