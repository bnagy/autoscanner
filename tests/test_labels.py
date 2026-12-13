"""The label and mark normalisation rules."""

from __future__ import annotations

import pytest

from autoscanner.corpus.labels import (
    LabelInventory,
    normalise_label,
    parse_features,
    parse_resolution,
    parse_weight,
)
from autoscanner.model import Feature, Resolution, Weight


def test_labels_normalise_case_and_spacing() -> None:
    """Labels are case-folded and their spaces become underscores."""
    assert normalise_label('Hexameter') == 'hexameter'
    assert normalise_label(' Iambic Trimeter ') == 'ia6'
    assert normalise_label('asc1') == 'asc1'


def test_labels_apply_mechanical_equivalences() -> None:
    """The few known equivalences are applied, and nothing else."""
    assert normalise_label('senarii') == 'ia6'
    assert normalise_label('iambic_strophes') == 'iambic_strophe'
    assert normalise_label('glycpher') == 'glycpher'


def test_an_unknown_resolution_is_refused() -> None:
    """A resolution value the model does not know is an error."""
    with pytest.raises(ValueError, match='unknown resolution'):
        parse_resolution('third')


def test_weights_parse_and_unknown_raises() -> None:
    """Every weight token has a member, and an unknown one is an error."""
    assert parse_weight('long') is Weight.LONG
    assert parse_weight('unk') is Weight.UNKNOWN
    with pytest.raises(ValueError, match='unknown weight'):
        parse_weight('heavy')


def test_resolutions_parse() -> None:
    """Resolution values map to members, including the empty string."""
    assert parse_resolution('') is Resolution.NONE
    assert parse_resolution(None) is Resolution.NONE
    assert parse_resolution('2') is Resolution.SECOND


def test_features_map_modelled_tokens_only() -> None:
    """Modelled tokens map to members; unmodelled ones are ignored."""
    assert parse_features('hiatus, ph') == (Feature.HIATUS,)
    assert parse_features('semihiatus') == (Feature.HIATUS,)
    assert parse_features('icorr') == (Feature.CORREPTION,)
    assert parse_features('orlong, dihaeresis') == ()
    assert parse_features('') == ()


def test_inventory_counts_raw_and_normalised() -> None:
    """The inventory keeps both spellings and reports what it cannot describe."""
    inventory = LabelInventory()
    inventory.add('Senarii')
    inventory.add('senarii')
    inventory.add('grammatici')
    assert inventory.raw['Senarii'] == 1
    assert inventory.normalised['ia6'] == 2
    assert inventory.unmapped() == [('grammatici', 1)]
