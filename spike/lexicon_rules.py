"""The two rules the lexicon artefact should have applied when it was built.

The artefact is one row per form, holding every reading either dictionary gave for a spelling. Two
kinds of row survive that process and should not: a reading whose lemma is not a Latin word — the
Wiktionary extract has entries for characters and abbreviations which are mapped onto ordinary keys,
so the exclamation `ō` shares its row with `♂` and the pronoun `tē` with `6te` — and a reading whose
only tag is `alternative`, which is a spelling variant competing on equal terms with the headword it
varies.

Both rules keep a form's readings when dropping would leave the form unreadable, and neither
changes a reading the dictionaries state plainly. The place for them is the build; until then this
view is where they live, so that a scan can be measured with and without them.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from autoscanner.quantity import Lexicon, Reading


def _is_word(lemma: str) -> bool:
    """Return whether a lemma is spelled in letters rather than symbols or digits.

    Args:
        lemma: The lemma as the artefact records it.

    Returns:
        True when every character is a letter or a space, so that `nōn` passes and `Non.`, `6te`
        and `♂` do not.
    """
    return bool(lemma) and all(char.isalpha() or char.isspace() for char in lemma)


@dataclass(frozen=True, slots=True)
class LexiconRules:
    """A lexicon that hides readings which are not words, and variants a headword outranks."""

    inner: Lexicon

    @property
    def entries(self) -> Mapping[str, tuple[Reading, ...]]:
        """Return the lexicon's own entries, for the enclitic index.

        Returns:
            The entries, unchanged: the index wants every form a word may hide in.
        """
        return self.inner.entries

    def readings(self, key: str) -> tuple[Reading, ...]:
        """Return the readings that survive the two rules.

        Args:
            key: The word's normalised letters.

        Returns:
            The readings, with non-word lemmas and alternative-only readings dropped where the
            form has something else to fall back on.
        """
        base = self.inner.readings(key)
        words = tuple(
            reading for reading in base if _is_word(reading.lemma) and reading.pos != 'character'
        )
        base = words or base
        spelled = tuple(reading for reading in base if 'abbreviation' not in reading.tags)
        base = spelled or base
        heads = tuple(reading for reading in base if set(reading.tags) != {'alternative'})
        return heads or base
