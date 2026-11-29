"""Smoke tests for the package skeleton."""

from __future__ import annotations

import autoscanner


def test_version_is_exposed() -> None:
    """The package exposes a version string."""
    assert autoscanner.__version__ == "0.0.0"
