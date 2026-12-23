"""Known prefix quantities for forms the lexicon does not hold."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

from prefixes import (  # type: ignore[import-not-found]
    Prefix,
    PrefixedLexicon,
    PrefixError,
    Prefixes,
)

from autoscanner.quantity import MORPHOLOGY_COST, Length, Lexicon, Reading


def _table() -> Prefixes:
    """Return a table with a long `de-` prefix for verb remainders."""
    return Prefixes(
        entries=(Prefix(text='de', lengths=(Length.LONG,), pos=('verb',), source='test'),)
    )


def test_a_known_prefix_and_verb_remainder_derives_a_reading() -> None:
    """`desissem` is `de-` plus the known `sissem` reading of `sino`."""
    inner = Lexicon(
        entries={
            'sissem': (
                Reading(
                    lemma='sino',
                    pos='verb',
                    tags=('active+first-person+pluperfect+singular+subjunctive',),
                    lengths=(Length.LONG, Length.SHORT),
                    source='wiktionary',
                ),
            )
        }
    )
    readings = PrefixedLexicon(inner, _table()).readings('desissem')
    assert len(readings) == 1
    assert readings[0].lemma == 'sino'
    assert readings[0].pos == 'verb'
    assert readings[0].lengths == (Length.LONG, Length.LONG, Length.SHORT)
    assert readings[0].source == 'prefix'
    assert readings[0].provisional
    assert readings[0].cost == MORPHOLOGY_COST


def test_a_direct_reading_is_never_replaced_by_a_prefix_reading() -> None:
    """A word the lexicon knows is returned unchanged."""
    direct = Reading(
        lemma='direct',
        pos='verb',
        tags=(),
        lengths=(Length.SHORT, Length.SHORT),
    )
    inner = Lexicon(entries={'desino': (direct,), 'sino': ()})
    assert PrefixedLexicon(inner, _table()).readings('desino') == (direct,)


def test_a_remainder_of_the_wrong_part_of_speech_is_not_used() -> None:
    """The prefix states which kinds of remainder it may attach to."""
    inner = Lexicon(
        entries={
            'sissem': (
                Reading(
                    lemma='sissem',
                    pos='noun',
                    tags=(),
                    lengths=(Length.LONG, Length.SHORT),
                ),
            )
        }
    )
    assert PrefixedLexicon(inner, _table()).readings('desissem') == ()


def test_a_remainder_that_is_not_known_derives_nothing() -> None:
    """A prefix alone does not invent a reading for an unknown remainder."""
    inner = Lexicon(entries={})
    assert PrefixedLexicon(inner, _table()).readings('desissem') == ()


def test_the_committed_table_holds_de_and_re() -> None:
    """The knowledge file states the long `dē-` and short `rĕ-` prefixes."""
    table = Prefixes.load(Path('knowledge/quantity/prefixes.toml'))
    by_text = {prefix.text: prefix for prefix in table.entries}
    assert by_text['de'].lengths == (Length.LONG,)
    assert by_text['re'].lengths == (Length.SHORT,)
    assert 'verb' in by_text['de'].pos
    assert 'verb' in by_text['re'].pos


def test_the_table_requires_lengths_for_every_prefix_vowel(tmp_path: Path) -> None:
    """A prefix whose vowel count and length count disagree is refused."""
    path = tmp_path / 'prefixes.toml'
    path.write_text(
        '[[prefix]]\ntext = "de"\nlengths = ["long", "short"]\npos = ["verb"]\n'
        'source = "test"\n',
        encoding='utf-8',
    )
    with pytest.raises(PrefixError):
        Prefixes.load(path)
