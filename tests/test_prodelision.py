"""Prodelision before `est` is one reading, and only the silent `est` can follow it."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import reader  # type: ignore[import-not-found]
from lattice import (  # type: ignore[import-not-found]
    PRODELIDED,
    Elision,
    _fits,
    _pending_for,
    token_of,
)

from autoscanner.counts import Counts
from autoscanner.model import Weight
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile
from autoscanner.quantity import Length, Lexicon, Reading, load_position_rules
from autoscanner.syllabify import load_rules


def _reader() -> reader.Reader:
    """Return a reader whose lexicon states `data` as two short syllables."""
    profiles = OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )
    lexicon = Lexicon(
        {
            'data': (
                Reading(
                    lemma='datum',
                    pos='noun',
                    tags=(),
                    lengths=(Length.SHORT, Length.SHORT),
                ),
            )
        }
    )
    return reader.Reader(
        profiles,
        load_rules(KB_ROOT / 'syllabify' / 'latin.toml'),
        load_position_rules(KB_ROOT / 'quantity' / 'position.toml'),
        lexicon,
        Counts.empty(),
    )


def test_prodelision_is_the_only_elision_offered_before_est() -> None:
    """`data est` offers prodelision and hiatus, not an ordinary elision of the host vowel."""
    scan_reader = _reader()
    tokens = [token_of('data', scan_reader.profiles), token_of('est', scan_reader.profiles)]
    options = reader._option_sets(tokens, scan_reader)
    assert any(option.prodelides for option in options[0])
    assert not any(
        option.elision is not None and option.elision.kind is Elision.STANDARD
        for option in options[0]
    )




def test_prodelision_closes_the_host_syllable_with_the_s_tail() -> None:
    """`data est` leaves the host's final syllable heavy by the `st` it absorbs."""
    scan_reader = _reader()
    tokens = [token_of('data', scan_reader.profiles), token_of('est', scan_reader.profiles)]
    options = reader._option_sets(tokens, scan_reader)
    host = next(option for option in options[0] if option.prodelides)
    assert host.weights[-1] is Weight.LONG


def test_a_prodeliding_host_keeps_its_opening_role() -> None:
    """A prodelision does not turn the host's initial `v` into a vowel for its predecessor."""
    scan_reader = _reader()
    tokens = [token_of('vena', scan_reader.profiles), token_of('est', scan_reader.profiles)]
    options = reader._option_sets(tokens, scan_reader)
    host = next(option for option in options[0] if option.prodelides)
    plain = next(option for option in options[0] if option.weights and not option.prodelides)
    assert host.starts is not None
    assert host.starts == plain.starts


def test_a_silent_est_requires_a_prodeliding_host() -> None:
    """An `est` that loses its `e` cannot follow a host that did not absorb `st`."""
    scan_reader = _reader()
    tokens = [token_of('data', scan_reader.profiles), token_of('est', scan_reader.profiles)]
    options = reader._option_sets(tokens, scan_reader)
    plain = next(option for option in options[0] if option.weights and not option.prodelides)
    silent = next(
        option
        for option in options[1]
        if option.silent and option.elision is not None
        and option.elision.kind is Elision.PRODELISION
    )
    assert not _fits(silent, _pending_for(plain))


def test_a_prodeliding_host_pairs_only_with_the_silent_est() -> None:
    """The host requires the following `est` to leave no syllable, and the `est` ends there."""
    scan_reader = _reader()
    tokens = [token_of('data', scan_reader.profiles), token_of('est', scan_reader.profiles)]
    options = reader._option_sets(tokens, scan_reader)
    host = next(option for option in options[0] if option.prodelides)
    silent = next(
        option
        for option in options[1]
        if option.silent
        and option.elision is not None
        and option.elision.kind is Elision.PRODELISION
    )
    assert _pending_for(host) == PRODELIDED
    assert _fits(silent, _pending_for(host))
    assert _pending_for(silent) != PRODELIDED
    assert not any(
        option.weights and _fits(option, _pending_for(host)) for option in options[1]
    )
