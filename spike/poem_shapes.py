"""Read the human-facing poem register and the structures built from line shapes.

The register has three data layers. `knowledge/meters/latin.toml` defines the line shapes;
`knowledge/meters/structures.toml` defines a poem-level structure as a `;`-separated sequence of
line-shape names; and `knowledge/poems/*.toml` maps poem numbers to structure names. A structure
name is a poem descriptor, not a Python identifier: changing it in the data is a data edit only.

The loader checks that every referenced line shape exists, that poem numbers are not listed twice
and that a poem name resolves to exactly one structure. It never holds a list of descriptor names.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

import shapes

KB_ROOT = Path(__file__).resolve().parent.parent / 'knowledge'
METER_PATH = KB_ROOT / 'meters' / 'latin.toml'
STRUCTURE_PATH = KB_ROOT / 'meters' / 'structures.toml'
SETTINGS_PATH = KB_ROOT / 'meters' / 'settings.toml'
LABEL_PATH = KB_ROOT / 'meters' / 'labels.toml'
POEM_DIR = KB_ROOT / 'poems'


class RegisterError(Exception):
    """A poem, structure or line label cannot be resolved from the register data."""


@dataclass(frozen=True, slots=True)
class PoemShapes:
    """The structure a poem repeats across its lines."""

    author: str
    work: str
    poem: str
    structure: str
    line_shapes: tuple[str, ...]
    source: str = ''

    def shape_for(self, index: int) -> str:
        """Return the line shape at *index* in the repeated structure.

        Args:
            index: The zero-based line index within the poem.

        Returns:
            The line-shape name for that line.
        """
        return self.line_shapes[index % len(self.line_shapes)]


def _numbers(entry: dict[str, object], where: Path) -> list[str]:
    """Return every poem number a register entry covers, expanding numeric ranges.

    Args:
        entry: One TOML poem entry.
        where: The file the entry came from, named in an error.

    Returns:
        The poem numbers in order.

    Raises:
        RegisterError: If the entry has neither a number, numbers or a malformed range.
    """
    raw = entry.get('numbers', entry.get('number'))
    if raw is None:
        raise RegisterError(f'{where}: poem entry has no number')
    values = [raw] if isinstance(raw, str) else raw
    if not isinstance(values, list):
        raise RegisterError(f'{where}: numbers must be a string or a list')
    out: list[str] = []
    for value in values:
        text = str(value)
        if '-' not in text:
            out.append(text)
            continue
        low, _, high = text.partition('-')
        if not low.isdigit() or not high.isdigit() or int(low) > int(high):
            raise RegisterError(f'{where}: malformed poem range {text!r}')
        out.extend(str(number) for number in range(int(low), int(high) + 1))
    return out


def load_structures(path: Path = STRUCTURE_PATH) -> dict[str, tuple[str, ...]]:
    """Return each structure as the line shapes of its stanza.

    Args:
        path: The structure TOML file.

    Returns:
        One tuple of line-shape names per structure, in stanza order.

    Raises:
        RegisterError: If a structure is empty or names a missing line shape.
    """
    data = tomllib.loads(path.read_text(encoding='utf-8'))
    table = data.get('structure')
    if not isinstance(table, dict):
        raise RegisterError(f'{path}: no [structure] table')
    known = set(shapes.load(METER_PATH))
    out: dict[str, tuple[str, ...]] = {}
    for name, expression in table.items():
        parts = tuple(piece.strip() for piece in str(expression).split(';') if piece.strip())
        if not parts:
            raise RegisterError(f'{path}: structure {name!r} has no lines')
        missing = [part for part in parts if part not in known]
        if missing:
            raise RegisterError(
                f'{path}: structure {name!r} names unknown line shape {missing[0]!r}'
            )
        out[str(name)] = parts
    return out


def load_poems(
    directory: Path = POEM_DIR,
    structure_path: Path = STRUCTURE_PATH,
) -> dict[tuple[str, str, str], PoemShapes]:
    """Return the poem register loaded from every TOML file in a directory.

    Args:
        directory: The directory holding one register file per work.
        structure_path: The structure table the poem files refer to.

    Returns:
        A mapping from ``(author, work, poem number)`` to its structure.

    Raises:
        RegisterError: If a poem is listed twice or names an unknown structure.
    """
    structures = load_structures(structure_path)
    out: dict[tuple[str, str, str], PoemShapes] = {}
    for path in sorted(directory.glob('*.toml')):
        data = tomllib.loads(path.read_text(encoding='utf-8'))
        work = data.get('work')
        if not isinstance(work, dict):
            raise RegisterError(f'{path}: missing [work] table')
        author = str(work.get('author') or '')
        title = str(work.get('title') or '')
        for entry in data.get('poem') or []:
            if not isinstance(entry, dict):
                raise RegisterError(f'{path}: malformed [[poem]] entry')
            structure = str(entry.get('structure') or '')
            line_shapes = structures.get(structure)
            if line_shapes is None:
                raise RegisterError(f'{path}: unknown structure {structure!r}')
            for number in _numbers(entry, path):
                key = (author, title, number)
                if key in out:
                    raise RegisterError(f'{path}: poem {author} {title} {number} is listed twice')
                out[key] = PoemShapes(
                    author=author,
                    work=title,
                    poem=number,
                    structure=structure,
                    line_shapes=line_shapes,
                    source=str(entry.get('source') or ''),
                )
    return out


def lookup(
    author: str,
    work: str,
    poem: str,
    register: dict[tuple[str, str, str], PoemShapes] | None = None,
) -> PoemShapes:
    """Return the shape plan for one poem, raising when the poem is not registered.

    Args:
        author: The author the corpus files the work under.
        work: The work as the corpus names it.
        poem: The poem number.
        register: The register to consult, or the loaded default.

    Returns:
        The poem's shape plan.

    Raises:
        RegisterError: If the poem has no register entry.
    """
    table = register if register is not None else load_poems()
    key = (author, work, str(poem))
    found = table.get(key)
    if found is None:
        raise RegisterError(f'no shape register for {author} {work} {poem}')
    return found


def load_settings(path: Path = SETTINGS_PATH) -> dict[str, object]:
    """Return the shape-specific data settings.

    Args:
        path: The settings TOML file.

    Returns:
        The settings tables, keyed by table name.
    """
    return tomllib.loads(path.read_text(encoding='utf-8'))


def soft_shapes(settings: dict[str, object] | None = None) -> frozenset[str]:
    """Return the line shapes that may take the soft-position licence.

    Args:
        settings: The parsed settings, or the loaded default.

    Returns:
        The names of shapes with soft position enabled in the settings table.
    """
    data = settings if settings is not None else load_settings()
    table = data.get('soft_position') or {}
    if not isinstance(table, dict):
        return frozenset()
    return frozenset(str(name) for name, enabled in table.items() if bool(enabled))


def label_shape(label: str, path: Path = LABEL_PATH) -> str | None:
    """Return the line shape a corpus line label maps to in data.

    Args:
        label: The corpus line label.
        path: The label mapping file.

    Returns:
        The line-shape name, or None when the label has no data mapping.
    """
    data = tomllib.loads(path.read_text(encoding='utf-8'))
    table = data.get('label') or {}
    return str(table[label]) if isinstance(table, dict) and label in table else None
