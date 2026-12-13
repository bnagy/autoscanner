"""Infer a line shape from the scans of a corpus, and count where the lines depart from it.

No meter is named here. The corpus states, for every syllable of every line, whether it scans heavy
or light, and this reads those weights alone: it asks how many positions a line of a given kind has,
which syllables fill one position between them, and which of four symbols describes what stands at
each position. The symbols are the ones a metrical description uses — `S` one heavy syllable,
`w` one light, `R` one heavy or two lights filling the position, `x` one heavy or one light — and
each position takes the symbol that leaves the fewest lines unaccounted for.

The inference alternates. The number of positions is inferred from the shortest line and the smaller
numbers beside it, since a line fills a position with one syllable or two. For a given number, every
way of grouping a line into that many positions is enumerated, the grouping that fits the current
pattern best is taken, the pattern is re-chosen from the groupings, and that repeats until it stops
moving. A line with no syllable to spare has one grouping only, so the first pattern comes from
those lines and nothing about the verse's alternation is assumed.

The design note is `docs/design/infer.md`.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from autoscanner.model import Line, Weight

#: One position's realisation: one weight, or two lights filling it.
Realisation = tuple[str, ...]

#: One line read as a realisation per position.
Grouping = tuple[Realisation, ...]

#: What each symbol accepts as one position's realisation. This is the abstract language the
#: inference reads, where a position may take one syllable or two. `meter.ADMITS` states only the
#: single-syllable readings because its matcher folds one syllable at a time, and
#: `iambic_gaps.SINGLE` fits a pair only where the report's licence allows it; the three agree
#: about `S`, `w` and `x` and differ about where a resolved position may stand.
ACCEPT: Mapping[str, frozenset[Realisation]] = {
    'S': frozenset({('S',)}),
    'w': frozenset({('w',)}),
    'R': frozenset({('S',), ('w', 'w')}),
    'x': frozenset({('S',), ('w',)}),
}

#: The symbols from the narrowest to the widest, which is the order a tie is broken in.
SYMBOLS: tuple[str, ...] = ('S', 'w', 'R', 'x')

#: The share of lines a word end must reach before the break is called customary.
CUSTOMARY = 0.75

#: How many candidate numbers of positions a study tries.
CANDIDATES = 3

#: How many rounds the alternating inference may take before it is reported as it stands.
ROUNDS = 8


def weights_of(line: Line) -> tuple[str, ...] | None:
    """Return a line's weights, one character per syllable, the elided ones dropped.

    Args:
        line: The verse, as the gold reader returns it.

    Returns:
        `S` for a heavy syllable and `w` for a light one, in order, or None when a syllable carries
        no recorded weight, since a weight the corpus does not state cannot be placed.
    """
    out: list[str] = []
    for word in line.words:
        for syllable in word.syllables:
            if syllable.weight is Weight.ELIDED:
                continue
            if syllable.weight is Weight.LONG:
                out.append('S')
            elif syllable.weight is Weight.SHORT:
                out.append('w')
            else:
                return None
    return tuple(out)


def word_ends(line: Line) -> tuple[int, ...]:
    """Return the syllable offsets at which the line's words end.

    The line's own end is not a break within the verse and is left out. An elided syllable adds no
    length, so a word that elides entirely leaves the offset where the word before it left it.

    Args:
        line: The verse, as the gold reader returns it.

    Returns:
        The syllables counted up to each word's end, in order.
    """
    out: list[int] = []
    total = 0
    words = line.words
    for word in words[:-1]:
        live = sum(1 for syllable in word.syllables if syllable.weight is not Weight.ELIDED)
        total += live
        if live:
            out.append(total)
    return tuple(out)


def groupings(weights: Sequence[str], positions: int) -> tuple[Grouping, ...]:
    """Return every way of filling *positions* positions with *weights*.

    A position takes one syllable, or two when both are light: a heavy syllable cannot be half of a
    resolved position, and nothing else is assumed about where a pair may stand.

    The walk is the enumeration `mine_iambic_shape.align` makes over a fixed template; the two stay
    separate until the inference's position count and the miner's licence cap are one rule.

    Args:
        weights: The line's weights, in order.
        positions: How many positions the line must fill.

    Returns:
        One grouping per way, each a realisation per position; empty when the line cannot fill that
        many positions at all.
    """
    out: list[Grouping] = []

    def walk(index: int, left: int, so_far: Grouping) -> None:
        remaining = len(weights) - index
        if left == 0:
            if remaining == 0:
                out.append(so_far)
            return
        if remaining < left or remaining > 2 * left:
            return
        walk(index + 1, left - 1, (*so_far, (weights[index],)))
        if index + 1 < len(weights) and weights[index] == 'w' and weights[index + 1] == 'w':
            walk(index + 2, left - 1, (*so_far, ('w', 'w')))

    walk(0, positions, ())
    return tuple(out)


def misfits(pattern: Sequence[str], grouping: Grouping) -> int:
    """Return how many of a line's positions the pattern fails to account for.

    Args:
        pattern: The symbol standing at each position.
        grouping: How the line fills those positions.

    Returns:
        The number of positions whose realisation the symbol does not accept.
    """
    return sum(
        0 if realised in ACCEPT[symbol] else 1
        for symbol, realised in zip(pattern, grouping, strict=True)
    )


def best_grouping(
    pattern: Sequence[str], weights: Sequence[str], positions: int
) -> Grouping | None:
    """Return the grouping of one line that the pattern accounts for best.

    Args:
        pattern: The symbol standing at each position.
        weights: The line's weights.
        positions: How many positions the line must fill.

    Returns:
        The grouping with the fewest misfits, the first such when several tie, or None when the line
        cannot fill that many positions.
    """
    found: tuple[int, Grouping] | None = None
    for grouping in groupings(weights, positions):
        loss = misfits(pattern, grouping)
        if found is None or loss < found[0]:
            found = (loss, grouping)
    return None if found is None else found[1]


def symbol_for(counts: Mapping[Realisation, int]) -> str:
    """Return the symbol that accounts for the most lines at one position.

    Ties go to the narrower symbol, so that a position the lines never vary is stated as the weight
    it takes rather than as an anceps.

    Args:
        counts: How often each realisation stands at the position.

    Returns:
        The symbol with the fewest misfits, the narrowest of those that tie.
    """
    ranked: list[tuple[tuple[int, int, int], str]] = []
    for symbol in SYMBOLS:
        loss = sum(n for realised, n in counts.items() if realised not in ACCEPT[symbol])
        ranked.append(((loss, len(ACCEPT[symbol]), SYMBOLS.index(symbol)), symbol))
    return min(ranked)[1]


def pattern_for(groupings_of: Sequence[Grouping], positions: int) -> tuple[str, ...]:
    """Return the pattern that best accounts for a set of groupings.

    Args:
        groupings_of: One grouping per line.
        positions: How many positions each grouping fills.

    Returns:
        The best symbol at each position, the narrowest where several tie.
    """
    counts: list[Counter[Realisation]] = [Counter() for _ in range(positions)]
    for grouping in groupings_of:
        for index, realised in enumerate(grouping):
            counts[index][realised] += 1
    return tuple(symbol_for(counts[index]) for index in range(positions))



@dataclass(frozen=True, slots=True)
class Shape:
    """One line shape inferred from a set of scanned lines.

    The pattern's symbols are counted from one when a position is asked for by number, and the
    caesura shares are keyed by the position a word end follows.
    """

    positions: int
    pattern: tuple[str, ...]
    groupings: tuple[Grouping, ...]
    ends: tuple[tuple[int, ...], ...]
    loss: int
    trials: Mapping[int, int | None]

    @property
    def lines(self) -> int:
        """Return how many lines the shape was inferred from.

        Returns:
            The number of lines, which is fewer than the number handed over when a syllable carried
            no recorded weight.
        """
        return len(self.groupings)

    def realisations(self, position: int) -> Counter[Realisation]:
        """Return how often each realisation stands at one position.

        Args:
            position: Which position, counted from one.

        Returns:
            One count per realisation the lines offer there.
        """
        return Counter(grouping[position - 1] for grouping in self.groupings)

    def shares(self) -> tuple[float, ...]:
        """Return the share of lines each position accounts for.

        Returns:
            One share per position, in order.
        """
        lines = self.lines or 1
        return tuple(
            sum(1 for grouping in self.groupings if grouping[index] in ACCEPT[symbol]) / lines
            for index, symbol in enumerate(self.pattern)
        )

    def heavy_share(self, position: int) -> float:
        """Return the share of lines in which a position is one heavy syllable.

        Args:
            position: Which position, counted from one.

        Returns:
            The share, zero on no lines.
        """
        lines = self.lines or 1
        return sum(1 for grouping in self.groupings if grouping[position - 1] == ('S',)) / lines

    def resolution_share(self, position: int) -> float:
        """Return the share of lines that fill a position with two lights.

        Args:
            position: Which position, counted from one.

        Returns:
            The share, zero on no lines.
        """
        lines = self.lines or 1
        return (
            sum(1 for grouping in self.groupings if grouping[position - 1] == ('w', 'w')) / lines
        )



    def caesurae(self) -> dict[int, float]:
        """Return the share of lines with a word end after each position.

        A break counts only where a word ends exactly on a position boundary: one that falls
        inside a resolved position leaves no caesura after it.

        Returns:
            The share per boundary, keyed by the position the break follows.
        """
        hits: Counter[int] = Counter()
        for grouping, ends in zip(self.groupings, self.ends, strict=True):
            at: dict[int, int] = {}
            total = 0
            for index, realised in enumerate(grouping, start=1):
                total += len(realised)
                at[total] = index
            for end in ends:
                where = at.get(end)
                if where is not None and where < self.positions:
                    hits[where] += 1
        lines = self.lines or 1
        return {index: hits[index] / lines for index in range(1, self.positions)}

    def customary(self, threshold: float = CUSTOMARY) -> frozenset[int]:
        """Return the positions a word end follows often enough to be called customary.

        Args:
            threshold: The share a break must exceed.

        Returns:
            The positions, counted from one.
        """
        return frozenset(index for index, share in self.caesurae().items() if share > threshold)


def infer(
    weights: Sequence[Sequence[str]], positions: int, rounds: int = ROUNDS
) -> tuple[tuple[str, ...], tuple[Grouping, ...], int] | None:
    """Return the pattern that best accounts for a set of lines, at a stated position count.

    Args:
        weights: One weight sequence per line.
        positions: How many positions a line fills.
        rounds: How many times the pattern and the groupings may be re-chosen.

    Returns:
        The pattern, the grouping of each line, and the number of positions the pattern fails to
        account for, or None when a line cannot fill that many positions.
    """
    plain = [line for line in weights if len(line) == positions]
    pattern = (
        pattern_for([tuple((weight,) for weight in line) for line in plain], positions)
        if plain
        else tuple('x' for _ in range(positions))
    )
    found: tuple[Grouping, ...] = ()
    for _ in range(rounds):
        seed: list[Grouping] = []
        for line in weights:
            grouping = best_grouping(pattern, line, positions)
            if grouping is None:
                return None
            seed.append(grouping)
        found = tuple(seed)
        chosen = pattern_for(found, positions)
        if chosen == pattern:
            break
        pattern = chosen
    return pattern, found, sum(misfits(pattern, grouping) for grouping in found)


def study(
    lines: Sequence[Line], candidates: int = CANDIDATES, rounds: int = ROUNDS
) -> Shape | None:
    """Return the shape that accounts for a set of lines with the least loss.

    The number of positions is tried from the shortest line's syllable count downwards, since a
    line fills a position with one syllable or two, and the candidate with the least loss wins, the
    larger count winning a tie.

    Args:
        lines: The verses, in the order they are to be read.
        candidates: How many numbers of positions to try.
        rounds: How many times each candidate may re-choose its pattern.

    Returns:
        The shape, or None when no line has known weights or no candidate can be filled.
    """
    usable: list[tuple[tuple[str, ...], tuple[int, ...]]] = []
    for line in lines:
        weights = weights_of(line)
        if weights is not None:
            usable.append((weights, word_ends(line)))
    if not usable:
        return None
    shortest = min(len(weights) for weights, _ in usable)
    trials: dict[int, int | None] = {}
    best: tuple[tuple[int, int], int, tuple[str, ...], tuple[Grouping, ...]] | None = None
    for positions in range(max(1, shortest - candidates + 1), shortest + 1):
        inferred = infer([weights for weights, _ in usable], positions, rounds)
        if inferred is None:
            trials[positions] = None
            continue
        pattern, groupings, loss = inferred
        trials[positions] = loss
        key = (loss, -positions)
        if best is None or key < best[0]:
            best = (key, positions, pattern, groupings)
    if best is None:
        return None
    return Shape(
        positions=best[1],
        pattern=best[2],
        groupings=best[3],
        ends=tuple(ends for _, ends in usable),
        loss=best[0][0],
        trials=trials,
    )

