"""The profile that says which amount each price took, and what a run records about it."""

from __future__ import annotations

from pathlib import Path

import pytest

from autoscanner import prices
from autoscanner.profiles import Profile, ProfileError, apply, load, names

PROFILE = Path('knowledge/profile/default.toml')


def test_the_effective_profile_is_the_amounts_it_sets() -> None:
    """A profile's effective amounts are the ones it names, copied rather than shared."""
    amounts = {'count_penalty': 3}
    profile = Profile(name='test', amounts=amounts, about={})
    assert profile.effective() == amounts
    assert profile.effective() is not amounts


def test_the_catullus_profile_buys_the_soft_position() -> None:
    """Catullus' profile moves the soft position and keeps its licences cheap."""
    default = load(PROFILE)
    assert 'soft_position_cost' not in default.amounts
    profile = load(Path('knowledge/profile/catullus.toml'))
    assert profile.amounts == {
        'soft_position_cost': 16,
        'synizesis_cost': 4,
        'vhv_synizesis_cost': 5,
        'nonidentical_h_synizesis_cost': 4,
        'ionic_minore_cost': 16,
        'syncopated_cost': 16,
        'aeolic_sw_cost': 1,
        'aeolic_ss_cost': 3,
        'aeolic_ws_cost': 4,
    }
    assert profile.effective() == profile.amounts


def test_the_horace_profile_prices_the_light_aeolic_bases_and_accusative_is() -> None:
    """Horace's profile prices light bases, the light Sapphic fourth, and the archaic accusative."""
    profile = load(Path('knowledge/profile/horace.toml'))
    assert profile.amounts == {
        'aeolic_sw_cost': 10,
        'aeolic_ws_cost': 10,
        'sapphic_light_fourth_cost': 20,
        'accusative_is_cost': 16,
    }


def test_the_default_profile_holds_the_amounts_the_code_holds() -> None:
    """The file and the constants say the same thing until a profile moves one."""
    profile = load(PROFILE)
    for name, value in profile.amounts.items():
        assert getattr(prices, name.upper()) == value
    assert profile.amounts['unknown_vowel_cost'] == 3
    assert profile.amounts['vhv_synizesis_cost'] == 1000
    assert profile.amounts['accusative_is_cost'] == 1000


def test_every_name_a_profile_may_use_is_one_the_price_table_holds() -> None:
    """The vocabulary is the price table's own, so a typo cannot pass as an amount."""
    assert 'count_penalty' in names()
    assert 'spondaic_cost' in names()
    assert 'spondiac_cost' not in names()


def test_an_unknown_amount_is_a_load_error(tmp_path: Path) -> None:
    """A profile that names something the project does not charge is refused."""
    path = tmp_path / 'bad.toml'
    path.write_text('[price]\nspondiac_cost = 4\n', encoding='utf-8')
    with pytest.raises(ProfileError):
        load(path)


def test_an_amount_that_is_not_an_integer_is_a_load_error(tmp_path: Path) -> None:
    """A price is a whole number of points, and a string is not one."""
    path = tmp_path / 'bad.toml'
    path.write_text('[price]\ncount_penalty = "forty"\n', encoding='utf-8')
    with pytest.raises(ProfileError):
        load(path)


def test_a_profile_with_no_amounts_is_a_load_error(tmp_path: Path) -> None:
    """A file that changes nothing is a mistake rather than a profile."""
    path = tmp_path / 'empty.toml'
    path.write_text('[about]\nname = "empty"\n', encoding='utf-8')
    with pytest.raises(ProfileError):
        load(path)


def test_applying_a_profile_moves_the_amount_and_returns_the_vector(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The consumers read the price table at the point of use, so assigning here reaches them."""
    monkeypatch.setattr(prices, 'COUNT_PENALTY', 40)
    vector = apply(Profile(name='half', amounts={'count_penalty': 20}, about={}))
    assert prices.COUNT_PENALTY == 20
    assert vector['COUNT_PENALTY'] == 20
