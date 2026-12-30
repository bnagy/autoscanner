"""The hexameter as a template, and the state a matcher keeps against it.

A template is every weight sequence the meter admits, with the price of each: the shapes come from
`knowledge/meters/latin.toml`, where the hexameter is stated as four feet, a fifth and a close, and
this module expands them into the 64 concrete readings a matcher folds a line against. The state is
the set of positions those readings have reached, one entry per template still alive, so matching is
a fold over the line rather than a search over analyses.

The shape of a line is preferred without being enforced: an alternative carries what it costs, so a
spondaic fifth foot still scans at a price that names it.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from shapes import Variant, load, readings

from autoscanner import prices, profiles
from autoscanner.model import Weight

#: Where the meter is stated, relative to the repository root rather than to the working directory.
SHAPES = Path(__file__).resolve().parent.parent / 'knowledge' / 'meters' / 'latin.toml'

#: What each position of a template admits. This is the streaming matcher's table, so a position
#: takes exactly one syllable and `R` has no entry: a resolved position is written out as two shorts
#: in the shape file rather than admitted here. `mismatches.SINGLE` and `infer.ACCEPT` state the
#: same symbols over a report template and an inferred grouping, where `R` exists because a position
#: may take two syllables; none of the three can serve as another's table.
ADMITS: dict[str, tuple[Weight, ...]] = {
    'S': (Weight.LONG,),
    'w': (Weight.SHORT,),
    'x': (Weight.LONG, Weight.SHORT),
}

#: The set of positions the matcher has reached, one offset per template still alive.
State = frozenset[tuple[int, int]]

@dataclass(frozen=True, slots=True)
class Template:
    """One expanded shape: its readings, their weights and prices, foot bounds and break wishes."""

    readings: tuple[Variant, ...]
    variants: tuple[str, ...]
    costs: tuple[int, ...]
    boundaries: tuple[tuple[int, ...], ...]
    breaks: tuple[tuple[tuple[int, bool, int], ...], ...]
    free: tuple[tuple[int, ...], ...]


def _build(name: str) -> Template:
    """Return the readings of one shape, and the six tables a matcher indexes by position.

    Args:
        name: The shape to expand, as `knowledge/meters/latin.toml` names it.

    Returns:
        The readings themselves, their weight sequences, their costs, the offsets at which their
        feet end, the word ends each of them asks for, and their boundary-final anceps positions.
    """
    readings_of = readings(name, load(SHAPES))
    return Template(
        readings=readings_of,
        variants=tuple(reading.weights for reading in readings_of),
        costs=tuple(reading.cost for reading in readings_of),
        boundaries=tuple(reading.bounds for reading in readings_of),
        breaks=tuple(reading.breaks for reading in readings_of),
        free=tuple(reading.free for reading in readings_of),
    )


READINGS: tuple[Variant, ...] = ()
VARIANTS: tuple[str, ...] = ()
VARIANT_COST: tuple[int, ...] = ()
BOUNDARIES: tuple[tuple[int, ...], ...] = ()

#: The word ends each variant asks for, and every offset any of them names.
BREAKS: tuple[tuple[tuple[int, bool, int], ...], ...] = ()
BREAK_OFFSETS: frozenset[int] = frozenset()

#: The positions each variant marks as boundary-final anceps `X`.
FREE: tuple[tuple[int, ...], ...] = ()

#: The shape the template was built from, and the offsets after the arsis of feet 2, 3 and 4.
SHAPE: str = ''
ARSIS_OFFSETS: frozenset[int] = frozenset()

#: Every offset the search carries, whether a shape break or an arsis position.
TRACKED_OFFSETS: frozenset[int] = frozenset()

#: Every state the matcher can begin in: each variant at its first position.
START: State = frozenset()

#: The templates already expanded, so that a run alternating between two shapes reads the file once.
_TEMPLATES: dict[str, Template] = {}


def build(profile: Path | None = None, name: str = 'hexameter') -> None:
    """Expand the meter from the shape file, charging a named profile first.

    The template is rebuilt rather than fixed at import, because the amounts a shape names are the
    profile's and not the file's: expansion resolves `@spondaic` when it runs, so applying a profile
    beforehand is what makes an author's amounts reach the meter. The decoder reads these names
    through this module, which is why rebuilding them here reaches it.

    Args:
        profile: The profile to charge, or None to leave the price table as it stands.
        name: The shape to expand, as `knowledge/meters/latin.toml` names it. A run that scans more
            than one line shape rebuilds this module per line and calls again with the shape it
            wants.
    """
    global READINGS, VARIANTS, VARIANT_COST, BOUNDARIES, BREAKS, BREAK_OFFSETS, FREE, START
    global SHAPE, ARSIS_OFFSETS, TRACKED_OFFSETS
    if profile is not None:
        path = Path(profile)
        if path.suffix == '.json':
            vector = json.loads(path.read_text(encoding='utf-8'))
            for key, value in vector.items():
                setattr(prices, key.upper(), float(value))
        else:
            profiles.apply(profiles.load(path))
        _TEMPLATES.clear()
    if name not in _TEMPLATES:
        _TEMPLATES[name] = _build(name)
    expanded = _TEMPLATES[name]
    READINGS, VARIANTS, VARIANT_COST, BOUNDARIES, BREAKS, FREE = (
        expanded.readings,
        expanded.variants,
        expanded.costs,
        expanded.boundaries,
        expanded.breaks,
        expanded.free,
    )
    SHAPE = name
    BREAK_OFFSETS = frozenset(offset for breaks in BREAKS for offset, _, _ in breaks)
    ARSIS_OFFSETS = (
        frozenset(
            bounds[index] + 1
            for bounds in BOUNDARIES
            for index in range(min(3, len(bounds)))
        )
        if name == 'hexameter'
        else frozenset()
    )
    TRACKED_OFFSETS = BREAK_OFFSETS | ARSIS_OFFSETS
    START = frozenset((index, 0) for index in range(len(VARIANTS)))


build()


def advance(state: State, weights: Sequence[Weight]) -> State | None:
    """Return the state after consuming *weights*, or None if the template admits no such line.

    Args:
        state: The positions the matcher has reached in each variant still alive.
        weights: The weights the next word contributes.

    Returns:
        The next state, or None when every variant has failed.
    """
    for weight in weights:
        state = frozenset(
            (variant, offset + 1)
            for variant, offset in state
            if offset < len(VARIANTS[variant]) and weight in ADMITS[VARIANTS[variant][offset]]
        )
        if not state:
            return None
    return state


def complete(state: State) -> bool:
    """Return whether the template is filled exactly.

    Args:
        state: The positions the matcher has reached.

    Returns:
        True if some variant has consumed the whole sequence.
    """
    return any(offset == len(VARIANTS[variant]) for variant, offset in state)


def break_charge(variant: int, met: frozenset[int]) -> int:
    """Return what one reading of the template owes for the word ends it asks for.

    A shape may want a word end at a position, or want none there, and the parse pays for each of
    those it gets wrong: a wanted break that the parse has no word end at costs what the shape
    named, and a refused one costs the same when a word end does fall there.

    Args:
        variant: The reading of the template the parse completed on.
        met: The offsets at which the parse has a word end.

    Returns:
        The sum of the charges for the breaks the parse got wrong.
    """
    return sum(cost for offset, wanted, cost in BREAKS[variant] if (offset in met) != wanted)


def caesura_charge(variant: int, met: frozenset[int]) -> int:
    """Return what a hexameter parse owes for a strong caesura lost to an elision.

    A negative entry in *met* names the offset after an elided non-enclitic word; a non-negative
    entry is a word end that survives. A strong caesura falls after the arsis of the second, third
    or fourth foot. Losing a third-foot strong caesura to a non-enclitic elision pays the
    third-foot amount, and where no strong third-foot caesura survives, losing a second- or
    fourth-foot one pays the ordinary caesura amount for each.

    Args:
        variant: The reading of the template the parse completed on.
        met: The tracked offsets, with negative entries for elided non-enclitic word ends.

    Returns:
        The charge, zero when the shape is not the hexameter or no strong caesura was lost.
    """
    if SHAPE != 'hexameter':
        return 0
    bounds = BOUNDARIES[variant]
    if len(bounds) < 3:
        return 0
    strong3 = bounds[1] + 1
    strong2 = bounds[0] + 1
    strong4 = bounds[2] + 1
    ends = {offset for offset in met if offset >= 0}
    lost = {-offset - 1 for offset in met if offset < 0}
    charge = prices.THIRD_FOOT_CAESURA if strong3 in lost else 0
    if strong3 not in ends:
        charge += prices.CAESURA_COST * sum(1 for offset in (strong2, strong4) if offset in lost)
    return charge


def completion_cost(state: State, met: frozenset[int] = frozenset()) -> int | None:
    """Return what the cheapest template in *state* costs, or None if none is complete.

    Args:
        state: The positions the matcher has reached.
        met: The tracked offsets: surviving word ends and negative entries for elided
            non-enclitic word ends, which decide what its breaks and caesurae owe.

    Returns:
        The price of the cheapest completed variant together with what its breaks and caesurae
        cost, or None when the line is not filled.
    """
    costs = [
        VARIANT_COST[variant] + break_charge(variant, met) + caesura_charge(variant, met)
        for variant, offset in state
        if offset == len(VARIANTS[variant])
    ]
    return min(costs) if costs else None


def feet_filled(state: State) -> int:
    """Return how many whole feet the furthest live variant has filled.

    Args:
        state: The positions the matcher has reached.

    Returns:
        The largest number of complete feet any path still alive has reached.
    """
    return max(
        sum(1 for boundary in BOUNDARIES[variant] if boundary <= offset)
        for variant, offset in state
    )


