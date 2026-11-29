"""The evaluation contract, fixed before there is anything to measure.

The metric names and the oracle stages live here so that later work reports against a
stable vocabulary instead of inventing names as it goes. Nothing in this module scores
anything yet.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from autoscanner.model import Line, LineFlag, Weight
from autoscanner.orthography import OrthographyProfile, normalise
from autoscanner.syllabify import SyllableRules, divisions, syllables

#: Every evaluation run reports these, and only these, per split, per meter, per author.
#:
#: The first two measure different things and are never collapsed. ``line_strict`` is
#: agreement with the annotation, read as annotator agreement: the source is a human
#: scanning, and in comedy a human may be wrong. ``line_legal_declared_meter`` asks only
#: whether our scansion is legal for the meter the *source* gives the line. It must never be
#: computed against the meter we chose, since a scanner can satisfy any line by relabelling
#: it; ``meter_agreement`` is reported alongside so that relabelling is visible.
METRICS: tuple[str, ...] = (
    'line_strict',
    'line_legal_declared_meter',
    'meter_agreement',
    'syllable_count_accuracy',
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


def in_legality_sample(line: Line, defined_meters: frozenset[str]) -> bool:
    """Return whether a line can be scored for legality under its declared meter.

    Legality needs a definition to test against, so a line whose declared meter has none
    cannot contribute to that figure. Such lines stay in the strict metric, which compares
    against the annotation and needs no definition, and their number is reported with every
    legality figure so that the two headlines are never compared as though they shared a
    denominator.

    Args:
        line: The verse to test.
        defined_meters: The meters the project has a definition for.

    Returns:
        True if the line belongs in the legality metric sample.
    """
    return in_headline_sample(line) and line.meter in defined_meters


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


#: Substitutions the medieval transform applies, in order. Each one removes information a
#: text may no longer carry, which is why the result is a test input and never a reading of
#: the corpus: `ae` and `e` are not recoverable from `e`.
MEDIEVAL_STEPS: tuple[tuple[str, str], ...] = (
    ('qu', 'cu'),
    ('ae', 'e'),
    ('oe', 'e'),
    ('ti', 'ci'),
    ('v', 'u'),
    ('j', 'i'),
    ('h', ''),
)


def medievalise(text: str) -> str:
    """Rewrite a word the way a medieval scribe might have written it.

    The transform is deterministic and applied identically to a word and to its syllables,
    so that a scansion recorded against the classical spelling can be carried over to the
    rewritten text. It is a test input, not a reading: it exists so that coverage can be
    measured on text that does not distinguish what the corpus distinguishes.

    Args:
        text: A word or syllable as the corpus prints it.

    Returns:
        The same text in a medieval spelling.
    """
    out = text.lower()
    for source, target in MEDIEVAL_STEPS:
        out = out.replace(source, target)
    for letter in 'bcdfglmnprst':
        out = out.replace(letter + letter, letter)
    return out


@dataclass(frozen=True, slots=True)
class CoverageReport:
    """How much of the gold division the syllabifier's candidates account for."""

    words: int
    covered: int
    count_present: int
    count_cheapest: int
    top1: int
    lattice_sizes: tuple[tuple[int, int], ...]
    skipped: tuple[tuple[str, int], ...]
    examples: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...]

    @property
    def coverage(self) -> float:
        """Return the share of words whose gold division is among the candidates.

        Returns:
            The coverage, between 0 and 1.
        """
        return self.covered / self.words if self.words else 0.0

    @property
    def syllable_count_rate(self) -> float:
        """Return the share of words whose gold syllable count is among the candidates.

        This is a statement about the lattice, not about the analysis: whenever gold's
        division is present its count is present too, so the figure is bounded below by
        coverage and says almost nothing on its own. It is reported because the lattice has
        to contain the count before a decoder can choose it; what the decoder would choose
        is :attr:`syllable_count_top1_rate`.

        Returns:
            The share, between 0 and 1.
        """
        return self.count_present / self.words if self.words else 0.0

    @property
    def syllable_count_top1_rate(self) -> float:
        """Return the share of words whose cheapest candidate has the gold syllable count.

        This is the count the analyser would report with no metre to guide it, so it is the
        figure that predicts the decoder rather than the lattice. A word can have the gold
        count available and still not have it cheapest, which is what makes the two worth
        reporting separately.

        Returns:
            The share, between 0 and 1.
        """
        return self.count_cheapest / self.words if self.words else 0.0

    @property
    def top1_rate(self) -> float:
        """Return the share of words whose cheapest candidate is the gold division.

        Returns:
            The top-1 agreement, between 0 and 1.
        """
        return self.top1 / self.words if self.words else 0.0

    def as_dict(self) -> dict[str, Any]:
        """Return the report as a JSON-ready mapping.

        Returns:
            A mapping with the counts, the rates and the strata.
        """
        return {
            'words': self.words,
            'covered': self.covered,
            'count_present': self.count_present,
            'count_cheapest': self.count_cheapest,
            'top1': self.top1,
            'coverage': self.coverage,
            'syllable_count_rate': self.syllable_count_rate,
            'top1_rate': self.top1_rate,
            'lattice_sizes': dict(self.lattice_sizes),
            'skipped': dict(self.skipped),
        }

def measure_coverage(
    lines: Iterable[Line],
    profile: OrthographyProfile,
    rules: SyllableRules,
    medieval: bool = False,
    examples: int = 10,
) -> CoverageReport:
    """Measure how much of the gold division the candidate lattice accounts for.

    A word is covered when the division gold gives it appears among the candidates, compared
    on letters rather than offsets so that punctuation and the ``u``/``v`` distinction do not
    enter. The syllable count is counted separately, because a candidate that moves a
    boundary without changing the count still scans.

    Words that cannot be measured are reported as their own strata rather than dropped: a
    word with no letters, one with no nucleus, a lattice that hit its bound, and a word whose
    syllables do not spell it.

    Args:
        lines: The verses to measure, already sampled by the caller.
        profile: The orthography to read the text in.
        rules: The syllable rules in force.
        medieval: Whether to rewrite the text into a medieval spelling first.
        examples: How many missed words to keep as illustrations.

    Returns:
        The report.
    """
    counts: Counter[str] = Counter()
    sizes: Counter[int] = Counter()
    misses: list[tuple[str, tuple[str, ...], tuple[str, ...]]] = []
    words = covered = count_present = count_cheapest = top1 = 0
    for line in lines:
        if not in_headline_sample(line):
            counts['line_excluded'] += 1
            continue
        for word in line.words:
            surface = medievalise(word.text) if medieval else word.text
            parts = [medievalise(part.text) for part in word.syllables] if medieval else [
                part.text for part in word.syllables
            ]
            lattice = divisions(normalise(surface, profile), profile, rules)
            if lattice.notes:
                counts[lattice.notes[0]] += 1
                continue
            gold = tuple(normalise(part, profile).folded for part in parts)
            if any(not part for part in gold):
                counts['empty_syllable'] += 1
                continue
            if ''.join(gold) != lattice.word.folded:
                counts['rewrite_merges_boundary' if medieval else 'letters_differ'] += 1
                continue
            words += 1
            candidates = [syllables(lattice.word, division) for division in lattice.divisions]
            sizes[len(lattice.divisions)] += 1
            if len(gold) in {len(candidate) for candidate in candidates}:
                count_present += 1
            if len(candidates[0]) == len(gold):
                count_cheapest += 1
            if gold in candidates:
                covered += 1
            elif len(misses) < examples:
                misses.append((surface, gold, candidates[0]))
            if candidates[0] == gold:
                top1 += 1
    return CoverageReport(
        words=words,
        covered=covered,
        count_present=count_present,
        count_cheapest=count_cheapest,
        top1=top1,
        lattice_sizes=tuple(sorted(sizes.items())),
        skipped=tuple(sorted(counts.items())),
        examples=tuple(misses),
    )
