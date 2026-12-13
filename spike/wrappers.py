"""The bases the priced views share, so each one states only what it changes.

Every priced lexicon view answers around another lexicon: it returns that lexicon's entries
unchanged, for the enclitic index and for a caller that wants what was mined, and changes only what
a form's readings are. The delegation is one property here rather than one per view, so the views
can be read as the statements they make rather than as boilerplate.

`CountsView` does the same for the counts record that a division view answers around.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from autoscanner.counts import Count, Counts
from autoscanner.quantity import Lexicon, Reading


@dataclass(frozen=True, slots=True)
class LexiconView:
    """A lexicon whose entries are another lexicon's, and whose readings a subclass prices."""

    inner: Lexicon

    @property
    def entries(self) -> Mapping[str, tuple[Reading, ...]]:
        """Return the inner lexicon's entries, for the enclitic index.

        Returns:
            The entries, unchanged: the index wants every form a word may hide in.
        """
        return self.inner.entries


@dataclass(frozen=True, slots=True)
class CountsView:
    """A counts record whose entries are another record's, and whose counts a subclass states."""

    counts: Counts

    @property
    def entries(self) -> Mapping[str, Count]:
        """Return the counts record's own entries, for a caller that wants what was mined.

        Returns:
            The entries the artefact holds, unchanged.
        """
        return self.counts.entries
