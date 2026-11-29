"""Normalisation of the labels and marks used by the gold corpus.

Only two kinds of normalisation happen here: mechanical spelling normalisation of meter
labels, and parsing of the per-syllable weight, resolution and feature marks. Mapping a
label to a meter definition is a human decision and deliberately absent.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field

from autoscanner.model import Feature, Resolution, Weight

#: Mechanical equivalences; every other label is passed through unchanged.
LABEL_EQUIVALENTS: dict[str, str] = {
    'senarii': 'ia6',
    'iambic_trimeter': 'ia6',
    'iambic_strophes': 'iambic_strophe',
}

#: Feature tokens that are modelled, mapped to the member each stands for.
FEATURE_TOKENS: dict[str, Feature] = {
    'synizesis': Feature.SYNIZESIS,
    'hiatus': Feature.HIATUS,
    'semihiatus': Feature.HIATUS,
    'bb': Feature.BREVIS_BREVIANS,
    'systole': Feature.SYSTOLE,
    'diastole': Feature.DIASTOLE,
    'correption': Feature.CORREPTION,
    'icorr': Feature.CORREPTION,
}

#: Meter labels described in docs/reference/meter-labels.md, after normalisation.
KNOWN_LABELS: frozenset[str] = frozenset(
    {
        '2nd_pythiambic', 'alcaic', 'alcmanic_strophe', 'an4', 'an7', 'arch1', 'arch3',
        'arch4', 'asc1', 'asc2', 'asc3', 'asc4', 'ba4', 'cr4', 'elegy', 'galliamb',
        'glyc', 'glycpher', 'hen', 'hendecasyllables', 'hexameter', 'ia4cat', 'ia6',
        'ia6g', 'ia7', 'ia8', 'iambic_strophe', 'pentameter', 'priapean', 'sapadon',
        'scazon', 'tr7', 'trocstrophe', 'vreiz',
    }
)


def normalise_label(raw: str) -> str:
    """Return the mechanical normalisation of a meter label.

    Args:
        raw: The label as the corpus spells it.

    Returns:
        The label case-folded, space-free and with known equivalences applied.
    """
    label = ' '.join(str(raw).split()).casefold().replace(' ', '_')
    return LABEL_EQUIVALENTS.get(label, label)


def parse_weight(raw: str) -> Weight:
    """Return the weight a source token denotes.

    Args:
        raw: A weight token from the corpus.

    Returns:
        The matching member of :class:`~autoscanner.model.Weight`.

    Raises:
        ValueError: If the token is not a known weight.
    """
    try:
        return Weight(str(raw).strip())
    except ValueError as exc:
        raise ValueError(f'unknown weight {raw!r}') from exc


def parse_resolution(raw: object) -> Resolution:
    """Return the resolution a source value denotes.

    Args:
        raw: A resolution value from the corpus, possibly empty or missing.

    Returns:
        The matching member of :class:`~autoscanner.model.Resolution`.

    Raises:
        ValueError: If the value is not a known resolution.
    """
    value = '' if raw is None else str(raw).strip()
    try:
        return Resolution(value)
    except ValueError as exc:
        raise ValueError(f'unknown resolution {raw!r}') from exc


def parse_features(raw: object) -> tuple[Feature, ...]:
    """Return the modelled features present in a raw feature string.

    Tokens that are not modelled are ignored here; callers keep the raw string.

    Args:
        raw: The feature string as the corpus gives it, possibly empty or missing.

    Returns:
        The modelled features it contains, in source order and without duplicates.
    """
    found: list[Feature] = []
    for token in str(raw or '').split(','):
        member = FEATURE_TOKENS.get(token.strip().casefold())
        if member is not None and member not in found:
            found.append(member)
    return tuple(found)


@dataclass
class LabelInventory:
    """Counts of the meter labels the corpus uses."""

    raw: Counter[str] = field(default_factory=Counter)
    normalised: Counter[str] = field(default_factory=Counter)

    def add(self, raw_label: str, count: int = 1) -> None:
        """Record occurrences of a label.

        Args:
            raw_label: The label as the corpus spells it.
            count: How many times it occurred.

        Returns:
            None.
        """
        self.raw[str(raw_label)] += count
        self.normalised[normalise_label(raw_label)] += count

    def unmapped(self, known: Iterable[str] = KNOWN_LABELS) -> list[tuple[str, int]]:
        """Return normalised labels with no description in the reference glossary.

        Args:
            known: The labels the glossary describes.

        Returns:
            ``(label, count)`` pairs, most frequent first.
        """
        described = set(known)
        return sorted(
            ((label, count) for label, count in self.normalised.items() if label not in described),
            key=lambda item: (-item[1], item[0]),
        )
