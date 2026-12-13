"""The transfer split withholds whole works and keeps every meter trainable."""

from __future__ import annotations

from collections import Counter

from autoscanner.splits import composition, select_transfer_split


def _profiles() -> dict[tuple[str, str], Counter[str]]:
    """Return a small corpus: ten hexameter works and four comic ones."""
    profiles: dict[tuple[str, str], Counter[str]] = {}
    for index in range(10):
        profiles[('Epicus', f'Carmen {index}')] = Counter({'hexameter': 1000})
    for index in range(4):
        profiles[('Comicus', f'Fabula {index}')] = Counter({'ia6': 400, 'tr7': 100})
    return profiles


def test_a_meter_with_one_work_is_not_held_out() -> None:
    """A meter that only one work carries keeps that work in training."""
    profiles = {
        ('Epicus', 'Carmen 0'): Counter({'hexameter': 1000}),
        ('Epicus', 'Carmen 1'): Counter({'hexameter': 1000}),
        ('Comicus', 'Fabula 0'): Counter({'ia6': 400}),
        ('Comicus', 'Fabula 1'): Counter({'tr7': 100}),
    }
    split = select_transfer_split(profiles)
    assert ('Comicus', 'Fabula 1') not in split


def test_the_split_is_about_a_tenth_of_the_corpus() -> None:
    """The holdout lands near the requested share by line count."""
    profiles = _profiles()
    split = select_transfer_split(profiles)
    total = sum(sum(profile.values()) for profile in profiles.values())
    held = sum(sum(profiles[work].values()) for work in split)
    assert 0.05 <= held / total <= 0.15


def test_whole_works_are_withheld() -> None:
    """Each half accounts for complete works, and together they account for everything."""
    profiles = _profiles()
    split = select_transfer_split(profiles)
    parts = composition(profiles, split)
    assert set(split) <= set(profiles)
    corpus = sum(sum(profile.values()) for profile in profiles.values())
    assert sum(parts['held'].values()) + sum(parts['training'].values()) == corpus
    assert sum(parts['held'].values()) > 0


def test_every_meter_keeps_training_data() -> None:
    """A work is never withheld if it is the last source of its meter."""
    profiles = {
        ('A', 'Only'): Counter({'rare': 500}),
        ('B', 'Common 1'): Counter({'hexameter': 800}),
        ('B', 'Common 2'): Counter({'hexameter': 800}),
        ('B', 'Common 3'): Counter({'hexameter': 800}),
    }
    split = select_transfer_split(profiles)
    assert ('A', 'Only') not in split


def test_selection_is_reproducible() -> None:
    """The same seed produces the same split."""
    profiles = _profiles()
    assert select_transfer_split(profiles) == select_transfer_split(profiles)
