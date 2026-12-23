"""Known prefix quantities for forms the lexicon does not hold.

A word that starts with a known prefix and continues with a known verb form can be read from the
two halves even when the whole spelling is missing from the lexicon. The prefix table states the
prefix's own lengths, which are not inherited from the unprefixed verb: `dēsinō` has a long `dē-`
although `sinō` starts short.

Only words with no direct lexicon reading are decomposed. The derived reading is provisional and
carries the remainder's lemma and tags, so the decoder still prefers a dictionary reading wherever
one exists.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

from wrappers import LexiconView

from autoscanner.quantity import MORPHOLOGY_COST, Length, Reading
from autoscanner.text import VOWELS


class PrefixError(Exception):
    """A prefix table entry omits or contradicts something the loader needs."""


@dataclass(frozen=True, slots=True)
class Prefix:
    """One known prefix and the quantity of each vowel letter in it."""

    text: str
    lengths: tuple[Length, ...]
    pos: tuple[str, ...]
    source: str


@dataclass(frozen=True, slots=True)
class Prefixes:
    """The prefix table, ordered longest text first."""

    entries: tuple[Prefix, ...]

    def derive(self, key: str, inner: object) -> tuple[Reading, ...]:
        """Return readings composed from a matching prefix and a known remainder.

        Args:
            key: The canonical key of a word with no direct lexicon reading.
            inner: The lexicon that supplies the remainder's readings.

        Returns:
            One derived reading per matching prefix and remainder reading, or empty when no
            prefix leaves a known reading of the permitted part of speech.
        """
        out: list[Reading] = []
        seen: set[tuple[str, str, tuple[str, ...], tuple[Length, ...]]] = set()
        for prefix in self.entries:
            if not key.startswith(prefix.text) or len(key) <= len(prefix.text):
                continue
            remainder = key[len(prefix.text) :]
            readings = inner.readings(remainder)  # type: ignore[attr-defined]
            for reading in readings:
                if prefix.pos and reading.pos not in prefix.pos:
                    continue
                lengths = (*prefix.lengths, *reading.lengths)
                marker = (reading.lemma, reading.pos, reading.tags, lengths)
                if marker in seen:
                    continue
                seen.add(marker)
                out.append(
                    Reading(
                        lemma=reading.lemma,
                        pos=reading.pos,
                        tags=reading.tags,
                        lengths=lengths,
                        source='prefix',
                        evidence=f'{prefix.text}- + {reading.lemma} ({prefix.source})',
                        provisional=True,
                        cost=MORPHOLOGY_COST,
                    )
                )
        return tuple(out)

    @classmethod
    def load(cls, path: Path) -> Prefixes:
        """Read a prefix table.

        Args:
            path: The TOML file whose `[[prefix]]` entries state the prefixes.

        Returns:
            The prefixes, longest text first.

        Raises:
            PrefixError: If an entry lacks a required field, has an invalid length, or its
                lengths do not match the number of vowel letters in its text.
        """
        data = tomllib.loads(path.read_text(encoding='utf-8'))
        out: list[Prefix] = []
        for number, entry in enumerate(data.get('prefix', []), start=1):
            missing = [
                field for field in ('text', 'lengths', 'source') if field not in entry
            ]
            if missing:
                raise PrefixError(f'{path}:{number} needs {missing[0]!r}')
            text = str(entry['text']).lower()
            if not text or not text.isalpha():
                raise PrefixError(f'{path}:{number} has an invalid text {text!r}')
            try:
                lengths = tuple(Length(str(value)) for value in entry['lengths'])
            except ValueError as error:
                raise PrefixError(f'{path}:{number} has an invalid length') from error
            vowels = sum(1 for char in text if char in VOWELS)
            if len(lengths) != vowels:
                raise PrefixError(
                    f'{path}:{number} states {len(lengths)} lengths for {vowels} vowel letters'
                )
            pos = tuple(str(value) for value in entry.get('pos', ()))
            out.append(Prefix(text=text, lengths=lengths, pos=pos, source=str(entry['source'])))
        return cls(entries=tuple(sorted(out, key=lambda prefix: -len(prefix.text))))

    @classmethod
    def empty(cls) -> Prefixes:
        """Return a table with no prefixes.

        Returns:
            An empty prefix table.
        """
        return cls(entries=())


@dataclass(frozen=True, slots=True)
class PrefixedLexicon(LexiconView):
    """A lexicon that derives a reading for unknown words from a known prefix and remainder."""

    prefixes: Prefixes

    def readings(self, key: str) -> tuple[Reading, ...]:
        """Return direct readings, or derived prefix readings when the key is unknown.

        Args:
            key: The word's canonical letters.

        Returns:
            The inner lexicon's readings when it has any; otherwise the readings the prefix table
            derives from known remainders, or an empty tuple.
        """
        base = self.inner.readings(key)
        if base:
            return base
        return self.prefixes.derive(key, self.inner)
