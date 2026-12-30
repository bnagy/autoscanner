"""The decoder: placing a line's options in the meter, and naming the rung it reaches.

Given the options each word offers, the decoder folds them against the template and returns
the cheapest way the line can be read, or the best fragment of it when no whole verse exists.
It also owns the vocabulary a line is reported with, because the rung a line reaches is the
decoder's verdict rather than the meter's: `whole`, `whole:alternative`, `beyond:runs-on`, a
`fragment`, `beyond:closed`, or `nothing`, and only the last is a failure.

Nothing here reads a word. The options arrive already built, so this module can be read as a
claim about the meter rather than about Latin, and the two halves can be tested apart.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

import meter
from lattice import (
    NONE,
    Elided,
    Elision,
    Option,
    Pending,
    Token,
    _elidable_end,
    _fits,
    _pending_for,
)

from autoscanner import prices
from autoscanner.model import Weight

#: A parse is ranked by what it costs. An anceps is where the meter admits either weight, and the
#: shape prices the heavy reading itself (`prices.ANCEPS_HEAVY_*`), so the claim a heavy syllable
#: makes there is in the score rather than in a tie-break: a token amount makes the light reading
#: the cheaper of two otherwise equal parses, position by position, and a profile can tune it. A
#: tie-break that preferred the fewer heavy pairs stood here until 2026-12-11 and was removed
#: rather than fitted.
Rank = int

#: What a boundary price needs to know about the words before the one being placed: whether a live
#: word has been seen, whether its last syllable could demand a lengthening from what follows, and
#: the onsets the silent words since then have left behind.
Before = tuple[bool, bool, str]

#: What moving from one word to the next costs, and the state it leaves behind. The decoder knows
#: nothing of the language, so a caller that wants the boundary priced supplies this.
Boundary = Callable[[Before, Option], tuple[int, Before]]

#: The state a boundary price starts from: no live word seen, nothing pending, no gap.
START_BEFORE: Before = (False, False, '')


def _no_boundary(before: Before, _option: Option) -> tuple[int, Before]:
    """Return no charge and leave the state unchanged.

    Args:
        before: The state as it stood.
        _option: The option about to be placed, which a run pricing nothing ignores.

    Returns:
        Zero and the state unchanged.
    """
    return 0, before


#: The statuses a line may have, in the order the scanner tries them.
OK = 'ok'
HYPERMETRIC = 'hypermetric'
PARTIAL = 'partial'
UNSCANNABLE = 'unscannable'
@dataclass(frozen=True, slots=True)
class Scan:
    """What the scanner made of one line.

    ``path`` is false when no parse exists and the options are each word's cheapest reading
    instead: they are a diagnosis of the failure, not a scansion of the line, and nothing may
    read them as one.
    """

    status: str
    cost: int
    options: tuple[Option, ...]
    marks: str = ''
    feet: tuple[int, ...] = ()
    metra: tuple[int, ...] = ()
    extra: str = ''
    reached: int = 0
    note: str = ''
    path: bool = True
    licences: tuple[str, ...] = ()
    spondaic: bool = False
    #: Positions marked `X` in the shape, whose weight the oracle comparison leaves free.
    free: tuple[int, ...] = ()
    #: The next-cheapest parses, when the run asked for more than one, cheapest first.
    others: tuple[Scan, ...] = ()

    @property
    def syllables(self) -> int:
        """Return how many syllables the scan put in the line.

        Returns:
            The length of the weight sequence, after any elision.
        """
        return sum(len(option.weights) for option in self.options)

    @property
    def elisions(self) -> tuple[Elided, ...]:
        """Return the elisions the scan used, in word order.

        Returns:
            One record per syllable that left the sequence.
        """
        return tuple(option.elision for option in self.options if option.elision is not None)



def _solve(
    options: Sequence[Sequence[Option]],
    terminal: Callable[[meter.State, frozenset[int]], int | None],
    boundary: Boundary | None = None,
) -> tuple[int, tuple[Option, ...]] | None:
    """Return the cheapest way to fill the template, or None when there is none.

    This is :func:`_alternatives` asked for one parse, so the two searches cannot drift apart.
    One continuation per state is enough for the cheapest line, because everything the boundary
    charge and the template completion depend on is carried in the key beside the position.
    The search keeps, for each word and each position of the template, only the cheapest way of
    arriving there, which is what makes the cost of a line linear in its words. What the template
    itself costs is charged once, at the end, on whichever reading of it the parse completed, and
    with it what that reading owes for the word ends it asks for: the offsets a shape names are
    carried in the key beside the position, because two paths that reach the same place with word
    ends in different places do not owe the same.

    Args:
        options: One tuple of options per word.
        terminal: What completing the template costs from a state and a set of word ends, or None if
            it cannot be filled.
        boundary: What moving from one word to the next costs, or None to price nothing.

    Returns:
        The cost of the parse and the option chosen for each word, or None.
    """
    found = _alternatives(options, terminal, 1, boundary)
    return found[0] if found else None


def _alternatives(
    options: Sequence[Sequence[Option]],
    terminal: Callable[[meter.State, frozenset[int]], int | None],
    wanted: int,
    boundary: Boundary | None = None,
) -> list[tuple[Rank, tuple[Option, ...]]]:
    """Return the cheapest few ways to fill the template, cheapest first.

    The same search as :func:`_solve`, except that each state keeps its *wanted* cheapest
    continuations instead of only the cheapest. A state that reached the same place owes the same
    for whatever follows, so the cheapest few at each state are enough for the cheapest few of the
    line, which is what makes this exact rather than a beam.

    Args:
        options: One tuple of options per word.
        terminal: What completing the template costs from a state and a set of word ends, or None if
            it cannot be filled.
        wanted: How many parses to keep.
        boundary: What moving from one word to the next costs, or None to price nothing. Whatever of
            the words before a transition the price depends on is carried beside the position, so
            two paths that reach the same place with different histories are not merged.

    Returns:
        The parses, cheapest first; empty when the template cannot be filled.
    """
    count = len(options)
    edge = boundary or _no_boundary
    memo: dict[
        tuple[int, meter.State, Pending, Weight | None, frozenset[int], Before],
        list[tuple[Rank, tuple[Option, ...]]],
    ] = {}

    def best(
        index: int,
        state: meter.State,
        pending: Pending,
        last: Weight | None,
        met: frozenset[int],
        before: Before,
    ) -> list[tuple[Rank, tuple[Option, ...]]]:
        if index == count:
            if pending != NONE:
                return []
            closing = terminal(state, met)
            return [] if closing is None else [(closing, ())]
        key = (index, state, pending, last, met, before)
        if key in memo:
            return memo[key]
        found: list[tuple[Rank, tuple[Option, ...]]] = []
        for option in options[index]:
            if not _fits(option, pending):
                continue
            following = meter.advance(state, option.weights)
            if following is None:
                continue
            charge, after = edge(before, option)
            start = min(offset for _, offset in state)
            seen = met
            kind = option.elision.kind if option.elision is not None else None
            ends_at = start + len(option.weights)
            if kind is Elision.PRODELISION:
                seen = seen - {start}
                if start in meter.ARSIS_OFFSETS:
                    seen = seen | {-(start + 1)}
            elif kind is Elision.STANDARD:
                if ends_at in meter.ARSIS_OFFSETS:
                    seen = seen | {-(ends_at + 1)}
            elif option.weights and ends_at in meter.TRACKED_OFFSETS:
                seen = seen | {ends_at}
            ends = option.weights[-1] if option.weights else last
            rest = best(index + 1, following, _pending_for(option), ends, seen, after)
            for rank, path in rest:
                found.append((option.cost + charge + rank, (option, *path)))
        found.sort(key=lambda item: item[0])
        memo[key] = found[:wanted]
        return memo[key]

    return best(0, meter.START, NONE, None, frozenset(), START_BEFORE)



def fragment_cost(state: meter.State) -> int:
    """Return what a fragment pays for where it stops.

    A break one syllable into a foot falls after the arsis, which is where a caesura falls, so it is
    free; a break two syllables into a foot is rare and costs half; a break at a foot end is the
    shape gold uses least and costs the whole charge.

    Args:
        state: The positions the matcher has reached.

    Returns:
        The charge, zero when every live variant stops after an arsis.
    """
    found = prices.CAESURA_COST
    for variant, offset in state:
        starts = (0, *meter.BOUNDARIES[variant])
        if offset in starts:
            continue
        before = max(start for start in starts if start < offset)
        found = min(found, 0 if offset - before == 1 else prices.CAESURA_COST // 2)
    return found


def _heavy_final_options(options: Sequence[Option]) -> tuple[Option, ...]:
    """Allow a final syllable to be heavy when it could be heavy.

    A final syllable may become heavy by position if it has a coda and a hypothetical following
    consonant closes the next syllable. It may also be heavy when another lexical reading of the
    same word states a heavy final, as the ablative `Trōjā` does for `Troja`. The heavy variant
    costs no more than the reading it extends; the old trimming branch left the syllable outside
    the template entirely, which hid the quantity instead of placing it.

    Args:
        options: The readings offered for the line's last word.

    Returns:
        The original readings plus a heavy-final variant where one is licensed.
    """
    known_heavy = any(
        option.weights
        and option.weights[-1] is Weight.LONG
        and not any(rule == 'unknown' for rule in option.rules)
        for option in options
    )
    out: list[Option] = []
    for option in options:
        out.append(option)
        if not option.weights or option.weights[-1] is Weight.LONG or not option.syllables:
            continue
        text = ''.join(
            char
            for char in unicodedata.normalize('NFD', option.syllables[-1].lower())
            if char.isalpha()
        )
        coda = ''
        for char in reversed(text):
            if char in 'aeiouy':
                break
            coda = char + coda
        if known_heavy or any(char != 'h' for char in coda):
            out.append(
                replace(
                    option,
                    weights=(*option.weights[:-1], Weight.LONG),
                    rules=(*option.rules, 'heavy-final'),
                )
            )
    return tuple(out)


def _fragment(
    options: Sequence[Sequence[Option]], boundary: Boundary | None = None
) -> tuple[int, tuple[Option, ...]] | None:
    """Return the cheapest parse of a line that is a proper prefix of the template.

    A fragment is a verse whose words stop before the template is filled. Its last syllable is
    still placed in the template when it could be heavy by position or a lexical reading gives it a
    heavy final; only then is the line a readable prefix. The old trimming branch left the final
    syllable outside the template, which let a full line become artificially cheap and hid a
    quantity the fragment could carry.

    Args:
        options: One tuple of options per word.
        boundary: What moving from one word to the next costs, or None to price nothing.

    Returns:
        The cost of the parse and the option chosen for each word, or None when no parse places.
    """
    augmented = (*options[:-1], _heavy_final_options(options[-1]))
    return _solve(augmented, lambda state, _met: fragment_cost(state), boundary)


def _prune(option: Option) -> Option | None:
    """Return the same option with its last syllable left outside the template.

    A line is hypermetric only when its last syllable runs into the first of the next line, which no
    syllable can do unless it ends in a vowel or in ``m``: `fātur:` cannot shed ``tur``, since ``r``
    closes it. The syllable left outside is the one that elides.

    Args:
        option: An option of the line's last word.

    Returns:
        The option with one syllable fewer, or None when it has none to give or the one it could
        give could not elide.
    """
    if len(option.weights) < 2 or not _elidable_end(option.syllables[-1]):
        return None
    return replace(
        option,
        weights=option.weights[:-1],
        syllables=option.syllables[:-1],
        extra=option.syllables[-1],
    )


def _state_of(path: Sequence[Option]) -> meter.State | None:
    """Return the template position a parse leaves the matcher in.

    Args:
        path: The option chosen for each word.

    Returns:
        The state, or None if the parse does not fit the template at all.
    """
    state: meter.State | None = meter.START
    for option in path:
        if state is None:
            return None
        state = meter.advance(state, option.weights)
    return state


def _feet(state: meter.State, count: int) -> tuple[int, ...]:
    """Return the foot each syllable of a filled template falls in.

    Args:
        state: The state left after the last word.
        count: How many syllables the parse used.

    Returns:
        One foot number per syllable, counting from one; empty when no template is filled.
    """
    for variant, offset in state:
        if offset == len(meter.VARIANTS[variant]):
            boundaries = meter.BOUNDARIES[variant]
            return tuple(
                1 + sum(1 for boundary in boundaries if boundary <= place) for place in range(count)
            )
    return ()


def _metra(state: meter.State, weights: str) -> tuple[int, ...]:
    """Return the syllable each metron of the filled template ends at.

    A shape is written as its metra, so the offsets at which its components end are the counts a
    line's metra run to, and the scan reports them rather than leaving a reader to recover them from
    the weights. A resolution lengthens a metron, which is why the counts are syllables and not
    positions.

    Args:
        state: The state left after the last word.
        weights: The line's weights, one character per syllable that fills the template.

    Returns:
        One entry per metron, the count of syllables it ends after; empty when no reading of the
        template holds exactly that weight sequence, which is every line the template does not fill.
    """
    found = [
        meter.BOUNDARIES[variant]
        for variant, offset in state
        if offset == len(meter.VARIANTS[variant]) and meter.VARIANTS[variant] == weights
    ]
    return min(found) if found else ()


def _free(state: meter.State, weights: str) -> tuple[int, ...]:
    """Return the boundary-final anceps positions of the filled template.

    The shape marks a boundary-final anceps with `X`; the scanner reads either weight there, and
    the report leaves the position out of the oracle comparison, as it leaves the line's last
    position out.

    Args:
        state: The state left after the last word.
        weights: The line's weights, one character per syllable that fills the template.

    Returns:
        The zero-based positions marked `X` in the template the parse completed on; empty when no
        reading matches or the shape marks none.
    """
    found = [
        meter.FREE[variant]
        for variant, offset in state
        if offset == len(meter.VARIANTS[variant]) and meter.VARIANTS[variant] == weights
    ]
    return min(found) if found else ()


def _spondaic(state: meter.State) -> bool:
    """Return whether a filled template ends in a spondaic fifth foot.

    The fifth foot is the hexameter's, and it is the only shape whose components are feet: a shape
    that states fewer than five has none to be spondaic, since its components end elsewhere.

    Args:
        state: The state left after the last word.

    Returns:
        True when the template the parse completed has two syllables in its fifth foot.
    """
    for variant, offset in state:
        if offset == len(meter.VARIANTS[variant]):
            boundaries = meter.BOUNDARIES[variant]
            if len(boundaries) < 5:
                return False
            return boundaries[4] - boundaries[3] == 2
    return False


def _survives(options: tuple[Option, ...], index: int) -> bool:
    """Return whether the word break after a word is still a break.

    A standard elision destroys the break it stood at, and so does a prodelision, because in both
    the two words are one stretch of sound. An enclitic elision does not, which is the claim this
    project wants to test rather than assume, so it is recorded as surviving.

    Args:
        options: The option chosen for each word.
        index: Which word the break follows.

    Returns:
        True when the boundary is still a word break.
    """
    if index + 1 >= len(options):
        return True
    mine = options[index].elision
    if mine is not None and mine.kind is Elision.STANDARD:
        return False
    following = options[index + 1].elision
    return not (following is not None and following.kind is Elision.PRODELISION)


def _result(found: tuple[int, tuple[Option, ...]], status: str) -> Scan:
    """Assemble the record of one scanned line.

    Args:
        found: The cost of the parse and the option chosen for each word.
        status: What the line turned out to be.

    Returns:
        The scan.
    """
    cost, path = found
    options = tuple(
        replace(option, elision=replace(option.elision, break_at=index + 1))
        if option.elision is not None
        else option
        for index, option in enumerate(path)
    )
    marks = ''.join(
        ''.join('S' if weight is Weight.LONG else 'w' for weight in option.weights)
        + ('.' if _survives(options, index) else '')
        for index, option in enumerate(options)
    )
    state = _state_of(options)
    count = sum(len(option.weights) for option in options)
    weights = marks.replace('.', '')
    filled = status in (OK, HYPERMETRIC) and state is not None
    return Scan(
        status=status,
        cost=cost,
        options=options,
        marks=marks + '|',
        feet=_feet(state, count) if filled and state is not None else (),
        metra=_metra(state, weights) if filled and state is not None else (),
        spondaic=_spondaic(state) if filled and state is not None else False,
        free=_free(state, weights) if filled and state is not None else (),
        extra=''.join(option.extra for option in options),
        reached=meter.feet_filled(state) if state is not None else 0,
    )


def _licences(tokens: Sequence[Token], path: Sequence[Option]) -> tuple[str, ...]:
    """Return the licences a parse needed, naming the word and the reading that rescued it.

    Args:
        tokens: The line's words.
        path: The option chosen for each word.

    Returns:
        One ``word:licence`` entry per licensed reading, empty when the parse needed none.
    """
    return tuple(
        f'{token.text}:{name}'
        for token, option in zip(tokens, path, strict=False)
        for name in option.rules
        if name in ('compression', 'licence')
    )


def _stretched(path: Sequence[Option]) -> bool:
    """Return whether a whole-verse parse bought its shape rather than found it.

    Two things can be paid for that a hexameter would rather not do: a spondaic fifth foot, and a
    syllable count the corpus contradicts. Either alone is a price the meter may pay, but a verse
    that pays both has spent its evidence to fill the template, and a fragment that stops short —
    leaving its last syllable outside the template, where nothing follows to settle it — is the
    better account of what the words are: `Dardanis et dīvae Veneris nurus` is a hemistich, and
    reading it as twelve syllables needs a spondaic fifth foot and four syllables in `Veneris`
    against the three the corpus uses it with.

    Ablated 2026-12-13: without the comparison the Aeneid agrees on two fewer lines, and the Epodes
    and Seneca's `ia6g` do not move.

    Args:
        path: The option chosen for each word.

    Returns:
        True when the parse is spondaic and contradicts a count.
    """
    state = _state_of(path)
    return (
        state is not None
        and _spondaic(state)
        and any(rule.startswith('count:') for option in path for rule in option.rules)
    )


def _unsupported(path: Sequence[Option], options: Sequence[Sequence[Option]]) -> bool:
    """Return whether a whole verse chose a completely unsupported internal weight.

    A generic unknown reading can override a lexical reading of the same word when the meter needs
    an internal weight the lexicon does not license. `mihi` as `SS` at Catullus 95b.1 is the case:
    the first syllable is long against the lexical short, while the fragment has the lexical
    reading. A final-syllable difference alone is not this trigger, because the final syllable is
    where a fragment may legitimately stop.

    Args:
        path: The option chosen for each word.
        options: The options each word offers.

    Returns:
        True when some chosen option is a generic unknown reading whose internal weight differs
        from a lexical alternative of the same word.
    """
    return any(
        any(rule == 'unknown' for rule in chosen.rules)
        and any(
            all(rule != 'unknown' for rule in alternative.rules)
            and len(alternative.weights) == len(chosen.weights)
            and alternative.weights[:-1] != chosen.weights[:-1]
            for alternative in choices
        )
        for chosen, choices in zip(path, options, strict=False)
    )


