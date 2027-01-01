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
from dataclasses import dataclass, replace
from itertools import product
from pathlib import Path

from autoscanner import prices

#: Where the amounts come from, and the amounts themselves once the profile has been applied.
PROFILE = Path(__file__).resolve().parent.parent / 'knowledge' / 'profile' / 'default.toml'

#: The amounts an `@name` in a shape may mean, read at the moment a shape is expanded, because a
#: run applies its profile before the meter is built rather than after.
NAMED: dict[str, str] = {
    'spondaic': 'SPONDAIC_COST',
    'molossus': 'MOLOSSUS_COST',
    'loose_close': 'LOOSE_CLOSE_COST',
    'third_foot_caesura': 'THIRD_FOOT_CAESURA',
    'caesura': 'CAESURA_COST',
    'resolution_long': 'RESOLUTION_LONG',
    'resolution_first': 'RESOLUTION_FIRST',
    'anceps_heavy_first': 'ANCEPS_HEAVY_FIRST',
    'anceps_heavy_rest': 'ANCEPS_HEAVY_REST',
    'anceps_heavy_open': 'ANCEPS_HEAVY_OPEN',
    'ionic_minore': 'IONIC_MINORE_COST',
    'syncopated': 'SYNCOPATED_COST',
    'aeolic_ss': 'AEOLIC_SS_COST',
    'aeolic_sw': 'AEOLIC_SW_COST',
    'aeolic_ws': 'AEOLIC_WS_COST',
    'sapphic_light_fourth': 'SAPPHIC_LIGHT_FOURTH_COST',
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

#: Tokens that state a break or a line end rather than a weight. `#` wants a word end where it
#: stands and `~` wants none; `;` ends a line and is not read yet.
STRUCTURE = frozenset({'#', '~', ';'})

#: What a break token's first character says about the word end it names.
BREAKS: dict[str, bool] = {'#': True, '~': False}


@dataclass(frozen=True, slots=True)
class Variant:
    """One concrete weight sequence a shape admits.

    ``bounds`` are the offsets at which the shape's components end, which is where a foot begins.
    ``breaks`` are the word ends the shape asks for or refuses, as the offset the break falls at, a
    flag saying whether it is wanted, and what missing it costs; a foot at `#caesura` pays the
    profile's `caesura` amount when the parse has no word end there. ``free`` are the offsets of
    boundary-final anceps positions written `X`, which the scanner reads as either weight and a
    report leaves out of the oracle comparison.
    """

    weights: str
    cost: int
    bounds: tuple[int, ...]
    breaks: tuple[tuple[int, bool, int], ...] = ()
    free: tuple[int, ...] = ()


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
        if token[:1] in BREAKS:
            # A break stands between two positions, so its offset is the syllables counted so far.
            partial = [
                replace(
                    head,
                    breaks=(
                        *head.breaks,
                        (
                            len(head.weights),
                            BREAKS[token[0]],
                            price_of(token[1:]) if token[1:] else prices.CAESURA_COST,
                        ),
                    ),
                )
                for head in partial
            ]
            continue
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
                    # A token is one component, so it contributes one bound, its own end: the
                    # positions inside a component are not boundaries of the shape, and a metron
                    # written as several positions still ends once. Its breaks are carried out with
                    # it, shifted into the coordinates of the whole expression.
                    at = len(head.weights)
                    end = (at + tail.bounds[-1],) if tail.bounds else ()
                    grown.append(
                        Variant(
                            weights=head.weights + tail.weights,
                            cost=head.cost + tail.cost,
                            bounds=(*head.bounds, *end),
                            breaks=(
                                *head.breaks,
                                *(
                                    (at + offset, wanted, price)
                                    for offset, wanted, price in tail.breaks
                                ),
                            ),
                            free=(
                                *head.free,
                                *(at + offset for offset in tail.free),
                            ),
                        )
                    )
            partial = grown
    return tuple(
        Variant(
            weights=item.weights,
            cost=item.cost + cost,
            bounds=item.bounds,
            breaks=item.breaks,
            free=item.free,
        )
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
        The variants, each with a bound ending where the token ends and the offsets of any `X`
        positions the token contains.
    """
    if token and set(token) <= {'S', 'w', 'x', 'X'}:
        out: list[Variant] = []
        for choice in product(
            *[('S', 'w') if char in ('x', 'X') else (char,) for char in token]
        ):
            out.append(
                Variant(
                    weights=''.join(choice),
                    cost=0,
                    bounds=(len(token),),
                    free=tuple(index for index, char in enumerate(token) if char == 'X'),
                )
            )
        return tuple(out)
    if token in table:
        return readings(token, table, seen)
    raise KeyError(f'{token!r} is neither a weight nor a shape')
