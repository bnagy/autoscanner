"""Compose a line's word options against the template the meter module has built.

The template is whatever `meter.build` last expanded: this module names no meter and reads no
language. The options come from `reader.py`, the search from `decoder.py`, and the driver chooses
the template and reports the record. The same code scans a hexameter and an iambic strophe.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from decoder import (
    HYPERMETRIC,
    OK,
    PARTIAL,
    UNSCANNABLE,
    Boundary,
    Scan,
    _alternatives,
    _fragment,
    _licences,
    _prune,
    _result,
    _solve,
    _stretched,
)
from lattice import Token
from meter import completion_cost
from reader import Reader, _option_sets


def scan_line(
    tokens: Sequence[Token],
    reader: Reader,
    alternatives: int = 1,
    boundary: Boundary | None = None,
) -> Scan:
    """Scan one line against the template the meter module has built.

    The line is tried as a whole verse first, then as one syllable more than a verse, then with the
    readings the knowledge base keeps for a line nothing else will scan, then as a fragment of one.
    A line that is none of those is reported as unscannable rather than forced into the nearest
    shape. A line rescued by a kept reading records which word needed it, so that the tricks stay
    countable.

    Args:
        tokens: The line's words, in order.
        reader: The reader that turns a word into readings.
        alternatives: How many parses to keep. The cheapest is the scan; the rest are recorded in
            ``others``, for a report that wants to see what the next-best readings were.
        boundary: What moving from one word to the next costs, or None to price nothing.

    Returns:
        The scan, whose status is ``ok``, ``hypermetric``, ``partial`` or ``unscannable``.
    """
    if not tokens:
        return Scan(status=UNSCANNABLE, cost=0, options=(), note='no words')
    options = _option_sets(tokens, reader)
    if any(not word for word in options):
        return Scan(status=UNSCANNABLE, cost=0, options=(), note='a word with no reading')
    if alternatives > 1:
        found_all = _alternatives(options, completion_cost, alternatives, boundary)
    else:
        single = _solve(options, completion_cost, boundary)
        found_all = [] if single is None else [single]
    if found_all:
        found = found_all[0]
        if _stretched(found[1]):
            # A verse that needed both licences is compared with the fragment it might be: the
            # fragment is a narrower claim about the words, so it is taken only when it is cheaper.
            fragment = _fragment(options, boundary)
            if fragment is not None and fragment[0] < found[0]:
                return replace(
                    _result(fragment, PARTIAL),
                    note='a fragment cheaper than a verse that needs a licence',
                )
        scan = _result(found, OK)
        others: list[Scan] = []
        seen = {scan.marks}
        for cost, path in found_all[1:]:
            other = _result((cost, path), OK)
            if other.marks in seen:
                continue
            seen.add(other.marks)
            others.append(other)
        return replace(scan, others=tuple(others))
    pruned = (*options[:-1], tuple(item for item in map(_prune, options[-1]) if item is not None))
    if pruned[-1]:
        found = _solve(pruned, completion_cost, boundary)
        if found is not None:
            return _result(found, HYPERMETRIC)
    desperate = _solve(_option_sets(tokens, reader, desperate=True), completion_cost, boundary)
    if desperate is not None:
        return replace(_result(desperate, OK), licences=_licences(tokens, desperate[1]))
    found = _fragment(options, boundary)
    if found is None or sum(len(option.weights) for option in found[1]) < 2:
        return Scan(
            status=UNSCANNABLE,
            cost=0,
            options=tuple(word[0] for word in options),
            note='no prefix of the template',
            path=False,
        )
    return _result(found, PARTIAL)







