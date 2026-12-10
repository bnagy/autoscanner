"""A profile is the vector of amounts a run was charged at, named and written down.

The amounts themselves live in `prices.py`, which is the code's record of what each one was fitted
to. A profile is the same numbers as data, so that a run can say which vector it used, a second
profile can vary one entry without restating the rest, and two runs at different prices can be told
apart by their records rather than by their date.

Two rules make a delta safe. A profile names only the amounts it changes, and it says which
statement of the defaults it was written against; without that, editing the defaults would change
what an author profile means with nobody noticing. And every name is checked against the price
table, so a typo is a load error rather than an amount that quietly never applies.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

from autoscanner import prices


class ProfileError(Exception):
    """A profile names something the price table does not hold."""


@dataclass(frozen=True, slots=True)
class Profile:
    """One named vector of amounts, and where it came from."""

    name: str
    amounts: dict[str, int]
    about: dict[str, str]

    def effective(self) -> dict[str, int]:
        """Return the amounts this profile sets, keyed by the name the file uses.

        Returns:
            One entry per amount the profile changes.
        """
        return dict(self.amounts)


def names() -> frozenset[str]:
    """Return every amount a profile may name.

    Returns:
        The price table's own names, in lower case, as a profile writes them.
    """
    return frozenset(name.lower() for name in vars(prices) if name.isupper())


def load(path: Path) -> Profile:
    """Return the profile a file holds.

    Args:
        path: The TOML file, whose `[price]` table holds one amount per entry.

    Returns:
        The profile.

    Raises:
        ProfileError: If an entry names an amount the price table does not hold, or is not an
            integer.
    """
    data = tomllib.loads(path.read_text(encoding='utf-8'))
    known = names()
    amounts: dict[str, int] = {}
    for name, value in (data.get('price') or {}).items():
        if name not in known:
            raise ProfileError(f'{path}: {name!r} is not a price this project charges')
        if not isinstance(value, int) or isinstance(value, bool):
            raise ProfileError(f'{path}: {name!r} is not an integer: {value!r}')
        amounts[str(name)] = value
    if not amounts:
        raise ProfileError(f'{path}: holds no amounts')
    about = {str(key): str(value) for key, value in (data.get('about') or {}).items()}
    return Profile(name=path.stem, amounts=amounts, about=about)


def apply(profile: Profile) -> dict[str, int]:
    """Set every amount the profile names, and return the vector the run will be charged at.

    The consumers read `prices.COUNT_PENALTY` at the point of use rather than holding a copy, so
    assigning here reaches the decoder, the lattice and the tables alike, and the returned vector is
    what a run records beside its records.

    Args:
        profile: The amounts to charge.

    Returns:
        The price table as it now stands, keyed by the constant's name in upper case.
    """
    for name, value in profile.amounts.items():
        setattr(prices, name.upper(), value)
    return {name: int(getattr(prices, name)) for name in vars(prices) if name.isupper()}
