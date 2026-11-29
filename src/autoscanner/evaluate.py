"""The evaluation contract, fixed before there is anything to measure.

The metric names and the oracle stages live here so that later work reports against a
stable vocabulary instead of inventing names as it goes. Nothing in this module scores
anything yet.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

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
