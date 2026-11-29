"""Selection of the transfer split: whole works withheld from the lexicon.

The split holds out around a tenth of the corpus by volume, chosen so that the metrical
composition of the held-out material resembles the corpus it is drawn from. Works are
atomic: a book of the Aeneid is never in the training half while its siblings are in the
holdout, because books of one poem share an author's habits and the split would test nothing.

Selection is deterministic given the seed, so the split can be regenerated and checked.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Mapping

#: Fixed so that the split is reproducible; the value records the month it was chosen.
DEFAULT_SEED = 20261129

#: Target share of the corpus, by line count.
DEFAULT_FRACTION = 0.10

#: No single work may exceed this many lines, so that one large poem cannot dominate the
#: holdout and turn the measurement into a test of one author.
DEFAULT_CAP = 4500

#: A work counts as atomic under its author and title.
Work = tuple[str, str]


def select_transfer_split(
    profiles: Mapping[Work, Counter[str]],
    fraction: float = DEFAULT_FRACTION,
    cap: int = DEFAULT_CAP,
    seed: int = DEFAULT_SEED,
) -> frozenset[Work]:
    """Choose works to withhold, matching the corpus's metrical composition.

    Works are visited in a seeded random order and the one that brings the holdout closest to
    a proportional share of every meter is added at each step, until the holdout reaches
    *fraction* of the corpus by line count. A work is skipped if it is larger than *cap*, if
    adding it would overshoot the target badly, or if withholding it would leave some meter
    with no training examples at all.

    Args:
        profiles: Line counts per meter, keyed by author and work.
        fraction: Share of the corpus to withhold, by line count.
        cap: Largest work that may be withheld, in lines.
        seed: Seed for the work order, making the result reproducible.

    Returns:
        The set of works in the transfer split.
    """
    corpus: Counter[str] = Counter()
    for profile in profiles.values():
        corpus.update(profile)
    total = sum(corpus.values())
    target = {meter: count * fraction for meter, count in corpus.items()}
    works_per_meter: Counter[str] = Counter()
    for profile in profiles.values():
        for meter in profile:
            works_per_meter[meter] += 1

    remaining = list(profiles.items())
    random.Random(seed).shuffle(remaining)
    held: Counter[str] = Counter()
    chosen: list[Work] = []

    while sum(held.values()) < total * fraction and remaining:
        best: tuple[Work, Counter[str]] | None = None
        best_score: float | None = None
        for work, profile in remaining:
            size = sum(profile.values())
            if size > cap or sum(held.values()) + size > total * (fraction + 0.015):
                continue
            if any(works_per_meter[meter] - 1 <= 0 for meter in profile):
                continue
            trial = held + profile
            score = sum(
                abs(trial.get(meter, 0) - share) / max(share, 1.0)
                for meter, share in target.items()
            )
            if best_score is None or score < best_score:
                best, best_score = (work, profile), score
        if best is None:
            break
        work, profile = best
        held.update(profile)
        chosen.append(work)
        remaining.remove(best)

    return frozenset(chosen)


def composition(
    profiles: Mapping[Work, Counter[str]], split: frozenset[Work]
) -> dict[str, Counter[str]]:
    """Return the line counts of the split and of everything outside it, per meter.

    Args:
        profiles: Line counts per meter, keyed by author and work.
        split: The works withheld.

    Returns:
        A mapping with ``held`` and ``training`` counters, each keyed by meter.
    """
    held: Counter[str] = Counter()
    training: Counter[str] = Counter()
    for work, profile in profiles.items():
        (held if work in split else training).update(profile)
    return {'held': held, 'training': training}
