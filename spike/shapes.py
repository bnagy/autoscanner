"""The shape language from the meters note, read from a file.

A shape is an expression over components, whitespace separated: adjacency concatenates, `|`
alternates, `name*n` repeats, `name@price` says an alternative is legal but charged, `#` is a word
end the meter wants, `~` one it does not, and `;` ends a line. This module expands one shape into
the concrete weight sequences a matcher needs, with the price of each and the offset at which each
component ends.

It is a proof of concept: it reads the two tables it needs and does not check their sources, does
not resolve conventions, and does not know what a selector is. The note says what those checks are
and this is the half that has to exist before the decoder can be told where a meter comes from.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from itertools import product
from pathlib import Path

from autoscanner import prices

#: Where the amounts come from, and the amounts themselves once the profile has been applied.
PROFILE = Path(__file__).resolve().parent.parent / 'knowledge' / 'profile' / 'default.toml'

#: The amounts an `@name` in a shape may mean, read at the moment a shape is expanded, because a
#: run applies its profile before the metre is built rather than after.
NAMED: dict[str, str] = {
    'spondaic': 'SPONDAIC_COST',
    'loose_close': 'LOOSE_CLOSE_COST',
    'third_foot_caesura': 'THIRD_FOOT_CAESURA',
}


def price_of(name: str) -> int:
    """Return what an `@name` in a shape costs.

    Args:
        name: The name written after the `@`.

    Returns:
        The amount the price table holds for it.

    Raises:
        KeyError: If the name is not one a shape may use.
    """
    return int(getattr(prices, NAMED[name]))

#: Tokens that state a break or a line end rather than a weight.
STRUCTURE = frozenset({'#', '~', ';'})


@dataclass(frozen=True, slots=True)
class Variant:
    """One concrete weight sequence a shape admits."""

    weights: str
    cost: int
    bounds: tuple[int, ...]


def load(path: Path) -> dict[str, tuple[tuple[str, int], ...]]:
    """Return the shapes a file holds, each as its alternatives and their prices.

    Args:
        path: The TOML file, whose `[shape]` table holds one expression per name.

    Returns:
        One entry per name, in file order, each a pair of expression and cost, where a name with
        alternatives contributes one entry per alternative.

    Raises:
        KeyError: If the file has no `[shape]` table.
    """
    data = tomllib.loads(path.read_text(encoding='utf-8'))['shape']
    table: dict[str, tuple[tuple[str, int], ...]] = {}
    for name, expression in data.items():
        table[str(name)] = alternatives(str(expression))
    return table


def alternatives(expression: str) -> tuple[tuple[str, int], ...]:
    """Return each alternative an expression offers, with its price.

    Args:
        expression: One right-hand side of the `[shape]` table.

    Returns:
        A pair of text and cost per alternative, the cost zero unless the alternative names one.
    """
    out = []
    for piece in expression.split('|'):
        text = piece.strip()
        cost = 0
        if '@' in text:
            text, _, named = text.rpartition('@')
            text = text.strip()
            cost = price_of(named.strip())
        out.append((text, cost))
    return tuple(out)


def readings(
    name: str, table: dict[str, tuple[tuple[str, int], ...]], seen: tuple[str, ...] = ()
) -> tuple[Variant, ...]:
    """Return every concrete sequence the named shape admits.

    Args:
        name: The shape to expand.
        table: The shapes the file holds.
        seen: The names already being expanded, so that a cycle can be refused.

    Returns:
        One variant per concrete reading, each with its cost and its component bounds.

    Raises:
        KeyError: If the name is not in the table.
        RecursionError: If a shape refers to itself.
    """
    if name in seen:
        raise RecursionError(f'{name} refers to itself')
    out = []
    for expression, cost in table[name]:
        out.extend(_expand(expression, table, cost, (*seen, name)))
    return tuple(out)


def _expand(
    expression: str,
    table: dict[str, tuple[tuple[str, int], ...]],
    cost: int,
    seen: tuple[str, ...],
) -> tuple[Variant, ...]:
    """Return the variants one expression admits, its own cost added to each.

    Args:
        expression: The expression to expand.
        table: The shapes the file holds.
        cost: What this alternative already costs.
        seen: The names being expanded, for the cycle check.

    Returns:
        The variants.
    """
    partial: list[Variant] = [Variant(weights='', cost=0, bounds=())]
    for token in expression.split():
        if token in STRUCTURE:
            continue
        repeat = 1
        if '*' in token:
            token, _, times = token.partition('*')
            repeat = int(times)
        for _ in range(repeat):
            grown: list[Variant] = []
            for head in partial:
                for tail in _piece(token, table, seen):
                    grown.append(
                        Variant(
                            weights=head.weights + tail.weights,
                            cost=head.cost + tail.cost,
                            bounds=(*head.bounds, *(
                                len(head.weights) + bound for bound in tail.bounds
                            )),
                        )
                    )
            partial = grown
    return tuple(
        Variant(weights=item.weights, cost=item.cost + cost, bounds=item.bounds)
        for item in partial
    )


def _piece(
    token: str, table: dict[str, tuple[tuple[str, int], ...]], seen: tuple[str, ...]
) -> tuple[Variant, ...]:
    """Return the variants one token contributes, its bound stated in its own coordinates.

    Args:
        token: A name, or a weight literal.
        table: The shapes the file holds.
        seen: The names being expanded, for the cycle check.

    Returns:
        The variants, each with a bound ending where the token ends.
    """
    if token and set(token) <= {'S', 'w', 'x'}:
        out: list[Variant] = []
        for choice in product(*[('S', 'w') if char == 'x' else (char,) for char in token]):
            out.append(Variant(weights=''.join(choice), cost=0, bounds=(len(token),)))
        return tuple(out)
    if token in table:
        return readings(token, table, seen)
    raise KeyError(f'{token!r} is neither a weight nor a shape')
