"""The roles artefact, and the price a choice between a letter's two roles is charged at."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from autoscanner.prices import NUCLEUS_MAX_COST
from autoscanner.roles import RoleCounts, Roles, RolesError


def write(tmp_path: Path, records: list[dict[str, object]]) -> Path:
    """Return a directory holding the records as an artefact."""
    (tmp_path / 'roles.jsonl').write_text(
        ''.join(json.dumps(record) + '\n' for record in records), encoding='utf-8'
    )
    return tmp_path


def role(letter: str, initial: bool, consonant: int, vowel: int) -> dict[str, object]:
    """Return one role record."""
    return {
        'kind': 'role',
        'letter': letter,
        'initial': initial,
        'consonant': consonant,
        'vowel': vowel,
    }


def test_the_two_choices_at_one_position_are_priced_from_the_other_share(tmp_path: Path) -> None:
    """A consonant pays the vowels' share, and a vowel the consonants'."""
    table = Roles.load(write(tmp_path, [role('u', True, 999, 1)]))
    assert table.charge('u', True, True) == round(NUCLEUS_MAX_COST * 0.001)
    assert table.charge('u', True, False) == round(NUCLEUS_MAX_COST * 0.999)


def test_an_internal_letter_is_priced_on_its_own_record(tmp_path: Path) -> None:
    """The same letter has a different record inside a word, and is priced on it."""
    table = Roles.load(write(tmp_path, [role('u', False, 3, 1), role('u', True, 999, 1)]))
    assert table.charge('u', False, True) == round(NUCLEUS_MAX_COST * 0.25)
    assert table.charge('u', False, False) == round(NUCLEUS_MAX_COST * 0.75)


def test_a_position_with_no_tokens_has_no_share() -> None:
    """A record with no tokens has a share of zero rather than a division error."""
    assert RoleCounts(letter='u', initial=False, consonant=0, vowel=0).consonant_share == 0.0


def test_a_repeated_boundary_is_refused(tmp_path: Path) -> None:
    """Two boundary records are refused because the table has one boundary."""
    boundary = {'kind': 'boundary', 'heavy': 1, 'light': 1}
    with pytest.raises(RolesError, match='repeats the boundary'):
        Roles.load(write(tmp_path, [boundary, boundary]))


def test_an_unknown_kind_is_refused(tmp_path: Path) -> None:
    """A record whose kind is not role or boundary is refused."""
    with pytest.raises(RolesError, match='unknown kind'):
        Roles.load(write(tmp_path, [{'kind': 'nonsense'}]))


def test_a_letter_the_corpus_never_shows_is_unknown_rather_than_free(tmp_path: Path) -> None:
    """Silence is not a price of nothing, so an absent letter returns None."""
    table = Roles.load(write(tmp_path, [role('i', False, 1, 1)]))
    assert table.charge('u', False, True) is None


def test_the_boundary_charge_is_the_share_that_made_the_syllable_heavy(tmp_path: Path) -> None:
    """A light syllable before a printed consonant pays the share that made it heavy."""
    table = Roles.load(
        write(tmp_path, [{'kind': 'boundary', 'letter': 'vj', 'heavy': 24, 'light': 4}])
    )
    assert table.entailed() == round(NUCLEUS_MAX_COST * 24 / 28)


def test_an_absent_boundary_is_unknown_rather_than_free(tmp_path: Path) -> None:
    """A table with no boundary record charges nothing and claims nothing."""
    table = Roles.load(write(tmp_path, [role('i', False, 1, 1)]))
    assert table.entailed() is None


def test_an_absent_artefact_knows_nothing(tmp_path: Path) -> None:
    """A directory with no roles file is an empty table, not an error."""
    assert Roles.load(tmp_path).charge('u', True, True) is None


def test_a_malformed_record_is_a_load_error(tmp_path: Path) -> None:
    """A role missing its counts will not guess them."""
    with pytest.raises(RolesError):
        Roles.load(write(tmp_path, [{'kind': 'role', 'letter': 'u', 'initial': True}]))


def test_a_role_repeated_at_one_position_is_a_load_error(tmp_path: Path) -> None:
    """Two records for one position would make the table's answer arbitrary."""
    with pytest.raises(RolesError):
        Roles.load(write(tmp_path, [role('u', False, 1, 1), role('u', False, 2, 2)]))
