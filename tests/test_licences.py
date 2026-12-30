"""Licensed poetic scansions offered beside the ordinary readings."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import reader  # type: ignore[import-not-found]
from lattice import Licence, LicenceError, load_licences, token_of  # type: ignore[import-not-found]

from autoscanner import prices
from autoscanner.model import Weight
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile
from autoscanner.quantity import Lexicon, load_position_rules
from autoscanner.syllabify import load_rules


def _profiles() -> OrthographyProfiles:
    """Return the classical and Greek orthographies.

    Returns:
        The orthography profiles the reader uses.
    """
    return OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )


def _reader(licences: dict[str, tuple[Licence, ...]] | None = None) -> reader.Reader:
    """Return a reader with the rules and the supplied licences.

    Args:
        licences: The licensed scansions to carry.

    Returns:
        The reader.
    """
    return reader.Reader(
        _profiles(),
        load_rules(KB_ROOT / 'syllabify' / 'latin.toml'),
        load_position_rules(KB_ROOT / 'quantity' / 'position.toml'),
        Lexicon.empty(),
        licences=licences,
    )


def test_the_exceptions_file_licenses_io_as_jo() -> None:
    """The exclamation `io` has a sourced monosyllabic scansion."""
    licences = load_licences(KB_ROOT / 'exceptions.toml')
    assert licences['io'] == (
        Licence(syllables=('jo',), weights=(Weight.LONG,), price='synizesis_cost'),
    )


def test_a_licensed_scansion_is_offered_at_its_price(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`Io` before `Hymen` gets a heavy `jo` reading at the profile price."""
    monkeypatch.setattr(prices, 'SYNIZESIS_COST', 4)
    profiles = _profiles()
    scan_reader = _reader(load_licences(KB_ROOT / 'exceptions.toml'))
    options = scan_reader.options(
        token_of('\u2018Io', profiles),
        'h',
        token_of('Hymen', profiles),
        False,
    )
    licensed = [option for option in options if 'licence' in option.rules]
    assert len(licensed) == 1
    assert licensed[0].syllables == ('jo',)
    assert licensed[0].weights == (Weight.LONG,)
    assert licensed[0].cost == 4
    assert licensed[0].starts == 'consonant'


def test_a_licence_without_a_price_is_refused(tmp_path: Path) -> None:
    """A malformed entry is a load error rather than silent knowledge."""
    path = tmp_path / 'exceptions.toml'
    path.write_text(
        '[[licence]]\nletters = "io"\nsyllables = ["jo"]\nweights = "S"\nsource = "test"\n',
        encoding='utf-8',
    )
    with pytest.raises(LicenceError, match='needs'):
        load_licences(path)
