"""The evaluation contract, fixed before there is anything to measure.

The metric names and the oracle stages live here so that later work reports against a
stable vocabulary instead of inventing names as it goes. Nothing in this module scores
anything yet.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from autoscanner.model import Line, LineFlag, Weight

#: Every evaluation run reports these, and only these, per split, per meter, per author.
METRICS: tuple[str, ...] = (
    'line_exact',
    'line_equivalent',
    'weight_accuracy',
    'elision_precision',
    'elision_recall',
    'unscannable_rate',
    'cost_margin',
)

#: Oracle substitution stages, in the order they are applied to find the error budget.
ORACLE_STAGES: tuple[str, ...] = ('syllabification', 'quantity', 'elision')

#: Flags that take a line out of the headline sample: it cannot be scanned correctly by any
#: scanner, so scoring it would measure the annotation rather than the tool.
EXCLUDED_FLAGS: frozenset[LineFlag] = frozenset({LineFlag.INCERTUM, LineFlag.SOURCE_DEFECT})


def in_headline_sample(line: Line) -> bool:
    """Return whether a line counts towards the headline figures.

    A line is excluded when it carries a flag in :data:`EXCLUDED_FLAGS`, or when any
    syllable has no recorded weight, since the gold has declined to say what that syllable
    is and any scansion would be compared against an absent answer. Excluded lines are not
    discarded: they are reported as their own stratum beside every headline number.

    Args:
        line: The verse to test.

    Returns:
        True if the line belongs in the headline metric sample.
    """
    if any(flag in EXCLUDED_FLAGS for flag in line.flags):
        return False
    return all(
        syllable.weight is not Weight.UNKNOWN
        for word in line.words
        for syllable in word.syllables
    )


@dataclass
class Report:
    """One evaluation run: metric values, and the error budget measured so far."""

    metrics: dict[str, float] = field(default_factory=dict)
    oracle: dict[str, dict[str, float]] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return the report as a JSON-ready mapping.

        Returns:
            A mapping with the metric values and the oracle stages measured so far.
        """
        return {'metrics': dict(self.metrics), 'oracle': dict(self.oracle)}
