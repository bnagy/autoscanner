"""The poem register is data, and renaming a structure descriptor needs no code change."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'spike'))

import poem_shapes  # type: ignore[import-not-found]
import scan_poems  # type: ignore[import-not-found]
import shapes  # type: ignore[import-not-found]


def test_poem_shapes_resolve_through_structures() -> None:
    """Catullus 4 and 29 use the pure trimeter and 52 uses the Senecan trimeter."""
    register = poem_shapes.load_poems()
    assert poem_shapes.lookup('Catullus', 'Poems 4', register).line_shapes == ('pure_ia3',)
    assert poem_shapes.lookup('Catullus', 'Poems 29', register).line_shapes == ('pure_ia3',)
    assert poem_shapes.lookup('Catullus', 'Poems 52', register).line_shapes == ('senarius',)


def test_a_structure_repeats_its_lines_by_index() -> None:
    """The elegiac couplet and the iambic strophe alternate their line shapes by index."""
    register = poem_shapes.load_poems()
    elegy = poem_shapes.lookup('Catullus', 'Poems 65', register)
    assert elegy.shape_for(0) == 'hexameter'
    assert elegy.shape_for(1) == 'pentameter'
    strophe = poem_shapes.lookup('Horace', 'Epodes 1', register)
    assert strophe.shape_for(0) == 'epode_ia3'
    assert strophe.shape_for(1) == 'epode_ia2'


def test_horace_titles_distinguish_books_and_repeated_numbers() -> None:
    """A book and a disambiguated duplicate are part of the poem key."""
    register = poem_shapes.load_poems()
    assert poem_shapes.lookup('Horace', 'Odes 1.1', register).structure == 'first_asclepiad'
    assert poem_shapes.lookup('Horace', 'Odes 2.1', register).structure == 'alcaic_stanza'
    assert (
        poem_shapes.lookup('Horace', 'Odes 4.7', register).structure
        == 'archilochian_first_stanza'
    )
    assert poem_shapes.lookup('Horace', 'Epodes 16', register).structure == 'pythiambic_distich'
    assert poem_shapes.lookup('Horace', 'Epodes 16b', register).structure == 'pythiambic_distich'


def test_read_poems_uses_canonical_titles() -> None:
    """The gold reader keys Odes by book and suffixes repeated Epodes numbers."""
    gold = Path('artefacts/gold')
    if not (gold / 'gold.jsonl').exists():
        pytest.skip('no gold artefact on this machine')
    odes = [title for title, _ in scan_poems.read_poems(gold, 'Horace', 'Odes', None, None, 0)]
    assert len(odes) == len(set(odes))
    assert 'Odes 1.1' in odes
    assert 'Odes 2.1' in odes
    epodes = [title for title, _ in scan_poems.read_poems(gold, 'Horace', 'Epodes', None, None, 0)]
    assert 'Epodes 16' in epodes
    assert 'Epodes 16b' in epodes


def test_a_missing_poem_is_an_error() -> None:
    """An unregistered poem is refused instead of given a nearest shape."""
    with pytest.raises(poem_shapes.RegisterError):
        poem_shapes.lookup('Catullus', 'Poems 999')


def test_renaming_a_descriptor_is_data_only(tmp_path: Path) -> None:
    """Changing a structure descriptor in data leaves the register usable without code edits."""
    structures = tmp_path / 'structures.toml'
    original = poem_shapes.STRUCTURE_PATH.read_text(encoding='utf-8')
    structures.write_text(
        original.replace('glyconic_pherecratean', 'glyconic_and_pherecratean'),
        encoding='utf-8',
    )
    poems = tmp_path / 'poems'
    poems.mkdir()
    for path in poem_shapes.POEM_DIR.glob('*.toml'):
        copy = poems / path.name
        text = path.read_text(encoding='utf-8')
        copy.write_text(
            text.replace('glyconic_pherecratean', 'glyconic_and_pherecratean'),
            encoding='utf-8',
        )
    register = poem_shapes.load_poems(poems, structures)
    plan = poem_shapes.lookup('Catullus', 'Poems 34', register)
    assert plan.structure == 'glyconic_and_pherecratean'


def test_the_elegiambus_states_its_break_and_boundary_final_anceps() -> None:
    """X marks the hemiepes end as free, and # states the boundary after it."""
    table = shapes.load(Path('knowledge/meters/latin.toml'))
    hemiepes = shapes.readings('hemiepes', table)
    assert {variant.free for variant in hemiepes} == {(6,)}
    third = shapes.readings('archilochian_third', table)
    assert all(6 in variant.free and len(variant.weights) - 1 in variant.free for variant in third)
    assert any((7, True, 4) in variant.breaks for variant in third)


def test_author_profiles_are_in_the_poem_register() -> None:
    """The author's register entry names the profile the driver uses."""
    assert poem_shapes.author_profile('Horace').name == 'horace.toml'
    assert poem_shapes.author_profile('Catullus').name == 'catullus.toml'
    assert poem_shapes.author_profile('Vergil') is None


def test_the_register_has_no_python_descriptor_list() -> None:
    """The highest-level descriptor names are only in data files."""
    source = Path(poem_shapes.__file__).read_text(encoding='utf-8')
    for descriptor in poem_shapes.load_structures():
        if descriptor in ('hexameter', 'priapean', 'galliambic'):
            continue
        assert f"'{descriptor}'" not in source
