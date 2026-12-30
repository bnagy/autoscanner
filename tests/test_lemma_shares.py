"""The lemma-share table from the parse cache and the view that reads it."""

from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import mine_lemmas  # type: ignore[import-not-found]
from lemma_final import LemmaFinalLexicon, LemmaSupportLexicon  # type: ignore[import-not-found]
from lemma_shares import (  # type: ignore[import-not-found]
    LemmaShares,
    LemmaSharesError,
    LemmaStat,
    pos_of,
)

from autoscanner.quantity import Length, Lexicon, Reading


def _collis_readings() -> tuple[Reading, ...]:
    """Return the lexicon's readings for `collis`, with its shared lemmas and unknown row."""
    return (
        Reading(lemma='collis', pos='', tags=(), lengths=(Length.UNKNOWN, Length.UNKNOWN)),
        Reading(
            lemma='collis',
            pos='noun',
            tags=('accusative+plural', 'canonical'),
            lengths=(Length.SHORT, Length.LONG),
        ),
        Reading(
            lemma='collis',
            pos='noun',
            tags=('genitive', 'nominative+singular'),
            lengths=(Length.SHORT, Length.SHORT),
        ),
        Reading(
            lemma='collum',
            pos='noun',
            tags=('ablative+plural',),
            lengths=(Length.SHORT, Length.LONG),
        ),
        Reading(
            lemma='collus',
            pos='noun',
            tags=('ablative+plural',),
            lengths=(Length.SHORT, Length.LONG),
        ),
    )


def _shares(rows: tuple[LemmaStat, ...]) -> LemmaShares:
    """Return a one-form share table."""
    return LemmaShares(entries={'collis': rows})


def test_without_the_table_a_shared_row_is_untouched() -> None:
    """The existing rule refuses `collis` because its row names more than one lemma."""
    view = LemmaFinalLexicon(Lexicon({'collis': _collis_readings()}), 0.5)
    assert [reading.cost for reading in view.readings('collis')] == [0] * 5


def test_the_dominant_analysis_supplies_the_readings_the_rule_charges() -> None:
    """The table chooses `collis` the noun, and the long accusative plural pays half a point."""
    shares = _shares((LemmaStat(lemma='collis', pos='noun', tokens=50),))
    view = LemmaFinalLexicon(Lexicon({'collis': _collis_readings()}), 0.5, shares)
    found = view.readings('collis')
    assert [(reading.pos, reading.lengths, reading.cost) for reading in found] == [
        ('noun', (Length.SHORT, Length.LONG), 0.5),
        ('noun', (Length.SHORT, Length.SHORT), 0.0),
    ]


def test_a_split_form_has_no_dominant_analysis_and_is_untouched() -> None:
    """A share at or below four fifths does not choose between the readings."""
    shares = _shares(
        (
            LemmaStat(lemma='collum', pos='noun', tokens=3),
            LemmaStat(lemma='collis', pos='noun', tokens=2),
        )
    )
    view = LemmaFinalLexicon(Lexicon({'collis': _collis_readings()}), 0.5, shares)
    assert [reading.cost for reading in view.readings('collis')] == [0] * 5


def test_a_dominant_analysis_with_nothing_to_charge_leaves_the_row_alone() -> None:
    """Dropping another lemma's readings is not done when the chosen lemma offers no tie."""
    shares = _shares((LemmaStat(lemma='collum', pos='noun', tokens=50),))
    view = LemmaFinalLexicon(Lexicon({'collis': _collis_readings()}), 0.5, shares)
    assert view.readings('collis') == _collis_readings()


def test_a_source_with_another_earlier_vowel_does_not_switch_off_the_final_charge() -> None:
    """`tonantis` keeps its short-final preference beside Collatinus's long penult."""
    base = (
        Reading(
            lemma='tonans',
            pos='verb',
            tags=('accusative+plural',),
            lengths=(Length.SHORT, Length.SHORT, Length.LONG),
        ),
        Reading(
            lemma='tonans',
            pos='verb',
            tags=('genitive+singular',),
            lengths=(Length.SHORT, Length.SHORT, Length.SHORT),
        ),
        Reading(
            lemma='tonans',
            pos='adj',
            tags=(),
            lengths=(Length.SHORT, Length.LONG, Length.SHORT),
            source='collatinus',
        ),
        Reading(
            lemma='tonans',
            pos='adj',
            tags=(),
            lengths=(Length.SHORT, Length.LONG, Length.LONG),
            source='collatinus',
        ),
        Reading(
            lemma='tono',
            pos='verb',
            tags=(),
            lengths=(Length.SHORT, Length.LONG, Length.SHORT),
            source='collatinus',
        ),
    )
    view = LemmaFinalLexicon(Lexicon({'tonantis': base}), 0.5)
    assert [reading.cost for reading in view.readings('tonantis')] == [0.5, 0.0, 0.0, 0.0, 0.0]


def test_the_artefact_loads_and_its_top_analysis_must_pass_the_share(tmp_path: Path) -> None:
    """The JSONL round trip keeps the counts and applies the strict share and minimum count."""
    source = tmp_path / 'lemmas.jsonl'
    rows = [
        {'key': 'collis', 'lemmas': [['collum', 'noun', 3], ['collis', 'noun', 2]], 'tokens': 5},
        {'key': 'uappa', 'lemmas': [['uappa', 'noun', 5]], 'tokens': 5},
        {'key': 'mulio', 'lemmas': [['mulio', 'noun', 3]], 'tokens': 3},
    ]
    source.write_text(''.join(json.dumps(row) + '\n' for row in rows), encoding='utf-8')
    found = LemmaShares.load(tmp_path)
    assert found.dominant('collis') is None
    assert found.dominant('uappa') == LemmaStat(lemma='uappa', pos='noun', tokens=5)
    assert found.dominant('mulio') is None
    assert found.dominant('absent') is None


def test_a_dominant_short_reading_filters_same_lemma_and_variant_alternatives() -> None:
    """`sed`'s long old-preposition and `se` variant readings lose to the dominant short one."""
    base = (
        Reading(lemma='sĕd', pos='', tags=(), lengths=(Length.SHORT,)),
        Reading(lemma='sēd', pos='', tags=(), lengths=(Length.LONG,)),
        Reading(lemma='se', pos='prep', tags=('alternative',), lengths=(Length.LONG,)),
        Reading(lemma='sed', pos='conj', tags=('headword',), lengths=(Length.SHORT,)),
    )
    shares = LemmaShares(entries={'sed': (LemmaStat(lemma='sed', pos='conj', tokens=50),)})
    view = LemmaFinalLexicon(Lexicon({'sed': base}), 0.5, shares)
    assert view.readings('sed') == (
        Reading(lemma='sed', pos='conj', tags=('headword',), lengths=(Length.SHORT,)),
    )


def test_a_dominant_analysis_does_not_prune_a_genuine_other_lemma() -> None:
    """A tagger's `hic` majority does not prune the same form's `hoc` reading."""
    base = (
        Reading(lemma='hic', pos='det', tags=('neuter',), lengths=(Length.SHORT,)),
        Reading(lemma='hoc', pos='det', tags=('canonical',), lengths=(Length.LONG,)),
    )
    shares = LemmaShares(entries={'hoc': (LemmaStat(lemma='hic', pos='det', tokens=50),)})
    view = LemmaFinalLexicon(Lexicon({'hoc': base}), 0.5, shares)
    assert view.readings('hoc') == base


def test_a_lemma_a_hundred_times_rarer_is_overwhelmingly_rare() -> None:
    """A zero or <=1% lemma is flagged; a merely minority lemma is not."""
    shares = LemmaShares(
        entries={
            'mei': (
                LemmaStat(lemma='meus', pos='det', tokens=300),
                LemmaStat(lemma='ego', pos='pron', tokens=84),
                LemmaStat(lemma='meius', pos='det', tokens=1),
            )
        }
    )
    assert shares.overwhelmingly_rare('mei', 'meum')
    assert shares.overwhelmingly_rare('mei', 'meius')
    assert not shares.overwhelmingly_rare('mei', 'ego')
    assert not shares.overwhelmingly_rare('mei', 'meus')
    assert not shares.overwhelmingly_rare('absent', 'meum')


def test_a_minority_lemma_reading_pays_the_support_charge() -> None:
    """Only a reading from an overwhelmingly rare lemma is charged."""
    shares = LemmaShares(
        entries={
            'mei': (
                LemmaStat(lemma='meus', pos='det', tokens=300),
                LemmaStat(lemma='ego', pos='pron', tokens=84),
            )
        }
    )
    base = (
        Reading(lemma='meus', pos='det', tags=(), lengths=(Length.SHORT, Length.LONG)),
        Reading(lemma='meum', pos='noun', tags=(), lengths=(Length.LONG, Length.LONG)),
    )
    view = LemmaSupportLexicon(Lexicon({'mei': base}), shares, 3.0)
    assert view.readings('mei')[0] == base[0]
    assert view.readings('mei')[1].cost == 3.0
    assert view.readings('mei')[0].cost == 0.0


def test_a_repeated_or_empty_record_is_refused(tmp_path: Path) -> None:
    """A malformed artefact is an error rather than a silent absence."""
    source = tmp_path / 'lemmas.jsonl'
    source.write_text(
        '{"key": "collis", "lemmas": [], "tokens": 5}\n',
        encoding='utf-8',
    )
    with pytest.raises(LemmaSharesError):
        LemmaShares.load(tmp_path)
    source.write_text(
        '{"key": "collis", "lemmas": [["collis", "noun", 1]], "tokens": 1}\n'
        '{"key": "collis", "lemmas": [["collis", "noun", 1]], "tokens": 1}\n',
        encoding='utf-8',
    )
    with pytest.raises(LemmaSharesError):
        LemmaShares.load(tmp_path)


def test_the_miner_folds_the_form_and_keeps_the_part_of_speech(tmp_path: Path) -> None:
    """A `v`-spelled form keys as the lexicon spells it, and its universal tag is mapped."""
    text = (
        '# latinpipe_model = latin-evalatin24-240520\n'
        '# sent_id = 1\n'
        '1\tVappa\tvappa\tNOUN\t_\t_\t0\troot\t_\t_\n'
        '2\tuappa\tuappa\tNOUN\t_\t_\t0\tdep\t_\t_\n'
    )
    (tmp_path / 'catullus_poems_28_sentences_abc.pkl').write_bytes(pickle.dumps(text))
    counts, total, headers = mine_lemmas.mine(tmp_path)
    assert total == 2
    assert counts['uappa'][('uappa', 'noun')] == 2
    assert headers == ('# latinpipe_model = latin-evalatin24-240520',)
    assert pos_of('NOUN') == 'noun'
    assert pos_of('PROPN') == 'name'
