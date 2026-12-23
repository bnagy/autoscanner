"""The nuclei artefact, and the price a joined pair is charged at."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from autoscanner.nuclei import Nuclei, NucleiError, NucleusChoice, NucleusPair
from autoscanner.prices import NUCLEUS_MAX_COST


def write(tmp_path: Path, records: list[dict[str, object]]) -> Path:
    """Return a directory holding the records as an artefact."""
    (tmp_path / 'nuclei.jsonl').write_text(
        ''.join(json.dumps(record) + '\n' for record in records), encoding='utf-8'
    )
    return tmp_path


def record(letters: str, final: bool, tokens: int, joined: int) -> dict[str, object]:
    """Return one artefact record."""
    return {'letters': letters, 'final': final, 'tokens': tokens, 'joined': joined}


def test_a_pair_the_corpus_always_joins_is_free(tmp_path: Path) -> None:
    """A join the corpus makes on every token costs nothing."""
    table = Nuclei.load(write(tmp_path, [record('ae', False, 10, 10)]))
    assert table.charge('ae', False, NucleusChoice.JOINED) == 0


def test_a_pair_the_corpus_never_joins_costs_the_ceiling(tmp_path: Path) -> None:
    """A join the corpus never makes costs the whole of the ceiling."""
    table = Nuclei.load(write(tmp_path, [record('io', False, 10, 0)]))
    assert table.charge('io', False, NucleusChoice.JOINED) == NUCLEUS_MAX_COST


def test_a_weight_choice_with_no_weighed_tokens_is_unpriced(tmp_path: Path) -> None:
    """A table that has weighed nothing cannot price a heavy or light choice."""
    table = Nuclei.load(write(tmp_path, [record('ae', False, 10, 5)]))
    assert table.charge('ae', False, NucleusChoice.HEAVY) is None


def test_a_pair_is_charged_in_proportion_to_the_share_that_divides_it(tmp_path: Path) -> None:
    """Three tokens in four dividing a pair leaves a quarter of the ceiling."""
    table = Nuclei.load(write(tmp_path, [record('ui', False, 4, 1)]))
    assert table.charge('ui', False, NucleusChoice.JOINED) == round(NUCLEUS_MAX_COST * 0.75)


def test_a_split_is_charged_in_proportion_to_the_share_that_joins(tmp_path: Path) -> None:
    """A split at a word's head is charged the share of the corpus that keeps the pair whole."""
    table = Nuclei.load(
        write(
            tmp_path,
            [{'letters': 'eu', 'final': False, 'tokens': 4, 'joined': 3, 'initial': True}],
        )
    )
    assert table.charge('eu', False, NucleusChoice.SPLIT, initial=True) == round(
        NUCLEUS_MAX_COST * 0.75
    )


def test_the_weight_a_join_took_is_charged_by_the_share_of_the_other(tmp_path: Path) -> None:
    """A heavy join pays the share of the light ones, and a light join the share of the heavy."""
    table = Nuclei.load(
        write(
            tmp_path,
            [record('ui', False, 10, 10) | {'heavy': 8, 'light': 2}],
        )
    )
    assert table.charge('ui', False, NucleusChoice.HEAVY) == round(NUCLEUS_MAX_COST * 0.2)
    assert table.charge('ui', False, NucleusChoice.LIGHT) == round(NUCLEUS_MAX_COST * 0.8)


def test_the_position_asked_for_is_tried_first_and_the_other_stands_in(tmp_path: Path) -> None:
    """A pair recorded at one position answers for the other rather than going silent."""
    table = Nuclei.load(write(tmp_path, [record('io', True, 10, 9)]))
    assert table.of('io', False) == NucleusPair('io', True, 10, 9)


def test_a_pair_the_corpus_never_shows_is_unknown_rather_than_free(tmp_path: Path) -> None:
    """Silence is not a price of nothing, so an absent pair returns None."""
    table = Nuclei.load(write(tmp_path, [record('ae', False, 10, 10)]))
    assert table.charge('eu', False, NucleusChoice.JOINED) is None


def test_only_a_weighed_pair_the_spelling_leaves_open_can_be_light(tmp_path: Path) -> None:
    """A profile diphthong and a pair with no weighed token are not offered a light reading."""
    table = Nuclei.load(
        write(
            tmp_path,
            [
                record('ae', False, 10, 10) | {'heavy': 9, 'light': 1},
                record('ui', False, 10, 10) | {'heavy': 8, 'light': 2},
                record('io', False, 10, 0),
            ],
        )
    )
    assert table.light_pairs('aeui', frozenset({'ae'})) == frozenset({'ui'})


def test_an_absent_artefact_knows_nothing(tmp_path: Path) -> None:
    """A directory with no nuclei file is an empty table, not an error."""
    assert Nuclei.load(tmp_path).charge('ae', False, NucleusChoice.JOINED) is None


def test_a_malformed_record_is_a_load_error(tmp_path: Path) -> None:
    """A record missing its count will not guess one."""
    with pytest.raises(NucleiError):
        Nuclei.load(write(tmp_path, [{'letters': 'ae', 'final': False}]))


def test_a_pair_repeated_at_one_position_is_a_load_error(tmp_path: Path) -> None:
    """Two records for one pair would make the table's answer arbitrary."""
    with pytest.raises(NucleiError):
        Nuclei.load(write(tmp_path, [record('ae', False, 3, 3), record('ae', False, 5, 5)]))
