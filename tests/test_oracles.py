"""The second oracle: its slot codes, its reader, and the comparison that uses it."""

from __future__ import annotations

from pathlib import Path

from autoscanner.oracles import PedecertoWord, agree, load_pedecerto, slots_of
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile

XML = """<?xml version="1.0" encoding="UTF-8"?>
<document><body>
<division title="1">
	<line name="1" meter="H" pattern="DDSS">
		<word sy="1A1b" wb="CF">Arma</word>
		<word sy="1c2A2b" wb="CM">virumque</word>
	</line>
	<line name="2" meter="H" pattern="SSDS">
		<word sy="1A" wb="CM">In</word>
	</line>
</division>
</body></document>
"""


def profiles() -> OrthographyProfiles:
    """Return the orthographies a word is read in."""
    return OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )


def test_a_slot_string_names_one_slot_per_letter() -> None:
    """`1A1b1c2A` is four slots rather than one."""
    assert slots_of('1A1b1c2A') == ['1A', '1b', '1c', '2A']


def test_a_letter_no_slot_code_uses_is_left_out() -> None:
    """A code the table does not know is not guessed at."""
    assert slots_of('1A1Z') == ['1A']


def test_an_empty_slot_string_names_nothing() -> None:
    """A word pedecerto did not scan has no slots."""
    assert slots_of('') == []


def test_the_slots_become_the_comparison_letters() -> None:
    """A heavy slot is `S`, a light one `w`, and the line-final anceps `x`."""
    word = PedecertoWord(
        text='Arma', letters='arma', slots=('1A', '1b', '1c', '2X'), wb='CF', mf=''
    )
    assert word.marks == 'Swwx'


def test_the_reader_keys_each_line_by_book_and_number(tmp_path: Path) -> None:
    """A line is found by the division it stands in and its own name."""
    path = tmp_path / 'work.xml'
    path.write_text(XML, encoding='utf-8')
    lines = load_pedecerto(path, profiles())
    assert sorted(lines) == [('1', '1'), ('1', '2')]
    first, second = lines[('1', '1')]
    assert first.text == 'Arma'
    assert first.letters == 'arma'
    assert first.wb == 'CF'
    assert second.marks == 'wSw'


def test_two_sequences_the_same_length_compare_position_by_position() -> None:
    """Every position is compared when no position is free."""
    assert agree('SwSw', 'SwSw')
    assert not agree('SwSw', 'SwwS')


def test_only_the_named_positions_are_free() -> None:
    """A line-final difference is free only when the caller names that position."""
    assert not agree('SwSS', 'SwSw')
    assert agree('SwSS', 'SwSw', free=frozenset({3}))


def test_a_named_boundary_final_anceps_is_left_out() -> None:
    """A position a shape marks X is free."""
    assert not agree('SwSw', 'Swww')
    assert agree('SwSw', 'Swww', free=frozenset({2}))


def test_sequences_of_different_lengths_never_agree() -> None:
    """A missing syllable moves every position after it, so the lengths are compared first."""
    assert not agree('SwS', 'SwSw')
