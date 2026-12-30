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
    _unsupported,
)
from lattice import Option, Token
from meter import completion_cost
from reader import Reader, _option_sets

from autoscanner import prices


def hypermetric_charge(path: Sequence[Option]) -> int:
    """Return what a line pays for handing its last syllable to the next verse.

    Args:
        path: The options of the hypermetric parse.

    Returns:
        The ordinary amount when the syllable outside the template is the enclitic `-que`, and the
        dearer one otherwise. The syllable itself must already be one that could elide; `_prune`
        refuses any other.
    """
    extra = ''.join(option.extra for option in path)
    return prices.HYPERMETRIC_COST if extra.endswith('que') else prices.HYPERMETRIC_OTHER_COST


def _hypermetric(
    options: Sequence[Sequence[Option]], boundary: Boundary | None
) -> tuple[int, tuple[Option, ...]] | None:
    """Return the cheapest hypermetric parse of the line, with its charge, or None.

    A hypermetric line hands its last syllable to the next verse: the last word loses one
    syllable, and the line pays the charge for the syllable it gives up. The search is the one the
    whole verse uses, so the two accounts can be compared by cost; a whole verse that paid the
    maximum for a reading it should not have does not get to win merely by being whole.

    Args:
        options: One tuple of options per word.
        boundary: What moving from one word to the next costs, or None to price nothing.

    Returns:
        The cost, including the hypermetric charge, and the option chosen for each word; or None
        when no parse leaves a syllable outside the template.
    """
    pruned = (*options[:-1], tuple(item for item in map(_prune, options[-1]) if item is not None))
    if not pruned[-1]:
        return None
    found = _solve(pruned, completion_cost, boundary)
    if found is None:
        return None
    cost, path = found
    return cost + hypermetric_charge(path), path


def scan_line(
    tokens: Sequence[Token],
    reader: Reader,
    alternatives: int = 1,
    boundary: Boundary | None = None,
) -> Scan:
    """Scan one line against the template the meter module has built.

    The line is tried as a whole verse first, with a hypermetric parse compared whenever its last
    word can hand a syllable on, then as one syllable more than a verse, then with the readings the
    knowledge base keeps for a line nothing else will scan, then as a fragment of one. A line that
    is none of those is reported as unscannable rather than forced into the nearest shape. A line
    rescued by a kept reading records which word needed it, so that the tricks stay countable.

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
        elif _unsupported(found[1], options):
            # A whole verse that bought an internal weight from a generic unknown reading is
            # compared with a proper-prefix fragment at the fragment choice price.
            fragment = _fragment(options, boundary)
            if (
                fragment is not None
                and fragment[0] + prices.FRAGMENT_COST < found[0]
            ):
                return replace(
                    _result(
                        (fragment[0] + prices.FRAGMENT_COST, fragment[1]), PARTIAL
                    ),
                    note='a fragment cheaper than a verse over an unsupported weight',
                )
        # A hypermetric line and a whole verse are two accounts of the same words, so compare
        # them at every cost: an ordinary whole-verse parse can be cheap only by contradicting a
        # word's own quantity, which is how a bad whole verse used to hide a cheaper hypermetric.
        hypermetric = _hypermetric(options, boundary)
        if hypermetric is not None and hypermetric[0] < found[0]:
            scan = _result(hypermetric, HYPERMETRIC)
            return replace(
                scan, note='a hypermetric line cheaper than the whole verse'
            )
        scan = replace(_result(found, OK), licences=_licences(tokens, found[1]))
        others: list[Scan] = []
        seen = {scan.marks}
        for cost, path in found_all[1:]:
            other = _result((cost, path), OK)
            if other.marks in seen:
                continue
            seen.add(other.marks)
            others.append(other)
        return replace(scan, others=tuple(others))
    hypermetric = _hypermetric(options, boundary)
    if hypermetric is not None:
        return _result(hypermetric, HYPERMETRIC)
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







