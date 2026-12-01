"""Split a Latin token into the host and the clitic or contraction it carries.

Latin writes an enclitic as part of the word before it, so `abitusque` is one token and absent
from every dictionary that lists `abitus`. This module answers two questions about spelling, and
nothing else: where a clitic begins, and where a contraction has hidden the copula. It computes no
lengths and no weights, decides no meter, tokenises nothing and builds no text, so that a consumer
outside this repository can depend on it without depending on the analysis.

The decision is a ranking rather than a verdict. A token that the index already knows as a word is
never split at rank 0, which keeps `usque`, `ave`, `statue` and `disquisitione` whole; the split is
still offered below that, because `ave` is two words in some texts and the meter decides at M3.
"""

from __future__ import annotations

import sqlite3
import tomllib
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol


class CliticsError(Exception):
    """A clitics file omits something the loader refuses to guess."""


class Evidence(StrEnum):
    """What makes one reading of a token better than another."""

    ATTESTED_WHOLE = 'attested-whole'
    HOST_FORM = 'host-form'
    HOST_LEMMA = 'host-lemma'


class Kind(StrEnum):
    """Which spelling phenomenon an analysis reports."""

    ENCLITIC = 'enclitic'
    PRODELISION = 'prodelision'


@dataclass(frozen=True, slots=True)
class Clitic:
    """One enclitic, as the knowledge base states it."""

    text: str                  # normalised: 'que', 'ne', 'ue'
    written: str               # as printed: 'que', 'ne', 've'
    slot: str                  # what the particle is: coordinating, interrogative, disjunctive
    lengths: tuple[str, ...]   # its own vowel lengths as text, for a consumer that needs them
    source: str


@dataclass(frozen=True, slots=True)
class Analysis:
    """One reading of a token as more than one word, with what supports it."""

    kind: Kind
    words: tuple[str, ...]     # the words the token becomes, in order: ('abitus', 'que')
    host_end: int              # offset where the clitic or the contraction begins
    clitic: Clitic | None      # the enclitic, or None when the copula was restored
    evidence: Evidence
    rank: int                  # 0 is the best-supported reading of this token


class Index(Protocol):
    """What the splitter needs to know about the language."""

    def is_form(self, key: str) -> bool:
        """Return whether the index holds *key* as an inflected form.

        Args:
            key: A normalised key.

        Returns:
            True if the key is an indexed form.
        """
        ...

    def is_lemma(self, key: str) -> bool:
        """Return whether the index holds *key* as a lemma.

        Args:
            key: A normalised key.

        Returns:
            True if the key is an indexed lemma.
        """
        ...


#: The letters that end a host which can prodelide the copula (Allen, note to pp. 78 f.).
PRODELISION_VOWELS = frozenset('aeiouy')


def normalise(token: str) -> str:
    """Return *token* as the letters the index keys on.

    Case and combining marks are set aside, and `v` and `j` become `u` and `i`, so that a text
    already written with `u` and `i` and a dictionary that prints `v` and `j` compare equal.

    Args:
        token: A word as printed.

    Returns:
        Its normalised letters.
    """
    decomposed = unicodedata.normalize('NFD', token.lower())
    plain = ''.join(char for char in decomposed if unicodedata.category(char) != 'Mn')
    return ''.join({'v': 'u', 'j': 'i'}.get(char, char) for char in plain if char.isalpha())


def load_clitics(path: Path) -> tuple[Clitic, ...]:
    """Read the enclitics a knowledge file states.

    Args:
        path: The TOML file to read.

    Returns:
        The clitics, longest text first.

    Raises:
        CliticsError: If a clitic omits a field the loader will not guess.
    """
    data = tomllib.loads(path.read_text(encoding='utf-8'))
    out: list[Clitic] = []
    for entry in data.get('clitic', []):
        missing = [field for field in ('text', 'slot', 'source') if field not in entry]
        if missing:
            raise CliticsError(f'{path} has a clitic with no {missing[0]!r}')
        text = str(entry['text'])
        out.append(
            Clitic(
                text=text,
                written=str(entry.get('written', text)),
                slot=str(entry['slot']),
                lengths=tuple(str(value) for value in entry.get('lengths', ())),
                source=str(entry['source']),
            )
        )
    return tuple(sorted(out, key=lambda clitic: -len(clitic.text)))


class SqliteIndex:
    """The Wiktionary index, read-only, as the splitter's view of the language."""

    def __init__(self, path: Path) -> None:
        """Open the index for reading.

        Args:
            path: The SQLite file the index holds.
        """
        self._connection = sqlite3.connect(f'file:{path}?mode=ro', uri=True)

    def close(self) -> None:
        """Close the connection."""
        self._connection.close()

    def is_form(self, key: str) -> bool:
        """Return whether the index holds *key* as an inflected form.

        Args:
            key: A normalised key.

        Returns:
            True if the key is an indexed form.
        """
        row = self._connection.execute('SELECT 1 FROM forms WHERE key = ? LIMIT 1', (key,))
        return row.fetchone() is not None

    def is_lemma(self, key: str) -> bool:
        """Return whether the index holds *key* as a lemma.

        Args:
            key: A normalised key.

        Returns:
            True if the key is an indexed lemma.
        """
        row = self._connection.execute('SELECT 1 FROM lemmas WHERE key = ? LIMIT 1', (key,))
        return row.fetchone() is not None


class SetIndex:
    """A fixed vocabulary, for a caller that has no index of its own."""

    def __init__(self, forms: Iterable[str], lemmas: Iterable[str] = ()) -> None:
        """Record the words the splitter may treat as attested.

        Args:
            forms: The forms the caller knows.
            lemmas: The lemmas the caller knows.
        """
        self._forms = {normalise(word) for word in forms}
        self._lemmas = {normalise(word) for word in lemmas}

    def is_form(self, key: str) -> bool:
        """Return whether *key* is one of the forms the caller supplied.

        Args:
            key: A normalised key.

        Returns:
            True if the key is a known form.
        """
        return key in self._forms

    def is_lemma(self, key: str) -> bool:
        """Return whether *key* is one of the lemmas the caller supplied.

        Args:
            key: A normalised key.

        Returns:
            True if the key is a known lemma.
        """
        return key in self._lemmas


def _enclitic_readings(
    token: str, folded: str, index: Index, clitics: tuple[Clitic, ...], attested: bool
) -> list[Analysis]:
    """Return the readings of *token* as a host plus one of *clitics*.

    Args:
        token: The word as printed.
        folded: Its normalised letters.
        index: The language's vocabulary.
        clitics: The enclitics in force, longest first.
        attested: Whether the whole token is already a word the index knows.

    Returns:
        One analysis per reading that can be supported, best first.
    """
    out: list[Analysis] = []
    for clitic in clitics:
        if not folded.endswith(clitic.text) or len(folded) <= len(clitic.text):
            continue
        host_folded = folded[: -len(clitic.text)]
        host = token[: len(token) - len(clitic.text)]
        if attested:
            evidence = Evidence.ATTESTED_WHOLE
        elif index.is_form(host_folded):
            evidence = Evidence.HOST_FORM
        elif index.is_lemma(host_folded):
            evidence = Evidence.HOST_LEMMA
        else:
            continue
        out.append(
            Analysis(
                kind=Kind.ENCLITIC,
                words=(host, token[len(host) :]),
                host_end=len(host),
                clitic=clitic,
                evidence=evidence,
                rank=0,
            )
        )
    return out


def _prodelision_readings(token: str, folded: str, index: Index, attested: bool) -> list[Analysis]:
    """Return the readings of *token* as a host plus the prodelided copula.

    Allen states the environment in the supplementary note to pp. 78 f.: a final vowel, the
    nasalised vowel of a final `-m`, and the junction of a final `s` with `est`, where the written
    form keeps the copula's `s` and loses the host's.

    Args:
        token: The word as printed.
        folded: Its normalised letters.
        index: The language's vocabulary.
        attested: Whether the whole token is already a word the index knows.

    Returns:
        The analysis, when the token can be read that way, and nothing otherwise.
    """
    if not folded.endswith('st') or len(folded) <= 4:
        return []
    remainder = folded[:-2]
    candidates: list[tuple[str, str]] = []
    if remainder[-1] in PRODELISION_VOWELS or remainder[-1] == 'm':
        candidates.append((remainder, token[:-2]))
    if remainder.endswith('u'):
        candidates.append((f'{remainder}s', token[:-1]))
    for host_folded, host in candidates:
        if attested:
            evidence = Evidence.ATTESTED_WHOLE
        elif index.is_form(host_folded):
            evidence = Evidence.HOST_FORM
        elif index.is_lemma(host_folded):
            evidence = Evidence.HOST_LEMMA
        else:
            continue
        return [
            Analysis(
                kind=Kind.PRODELISION,
                words=(host, 'est'),
                host_end=len(token) - 2,
                clitic=None,
                evidence=evidence,
                rank=0,
            )
        ]
    return []


def analyse(token: str, index: Index, clitics: tuple[Clitic, ...]) -> tuple[Analysis, ...]:
    """Return every way *token* can be read as more than one word, best first.

    A token the index already knows as a word is never split at rank 0: its readings are ranked
    below an unsplit one, so a caller that takes the best reading leaves it whole and a caller
    that wants the alternatives can still see them.

    Args:
        token: A word as printed.
        index: The language's vocabulary.
        clitics: The enclitics in force, from :func:`load_clitics`.

    Returns:
        The analyses, ranked; empty when the token is not clitic-final and holds no contraction.
    """
    folded = normalise(token)
    if not folded:
        return ()
    attested = index.is_form(folded) or index.is_lemma(folded)
    found = _enclitic_readings(token, folded, index, clitics, attested)
    found.extend(_prodelision_readings(token, folded, index, attested))
    order = {Evidence.HOST_FORM: 0, Evidence.HOST_LEMMA: 1, Evidence.ATTESTED_WHOLE: 2}
    found.sort(key=lambda analysis: (order[analysis.evidence], len(analysis.words[0])))
    first = 1 if attested else 0
    return tuple(
        Analysis(
            kind=analysis.kind,
            words=analysis.words,
            host_end=analysis.host_end,
            clitic=analysis.clitic,
            evidence=analysis.evidence,
            rank=first + position,
        )
        for position, analysis in enumerate(found)
    )


def split(token: str, index: Index, clitics: tuple[Clitic, ...]) -> tuple[Analysis, ...]:
    """Return the readings of *token* as a host plus an enclitic.

    Args:
        token: A word as printed.
        index: The language's vocabulary.
        clitics: The enclitics in force, from :func:`load_clitics`.

    Returns:
        The enclitic readings, ranked.
    """
    return tuple(a for a in analyse(token, index, clitics) if a.kind is Kind.ENCLITIC)


def restore(token: str, index: Index, clitics: tuple[Clitic, ...]) -> tuple[Analysis, ...]:
    """Return the readings of *token* as a host plus the prodelided copula.

    Args:
        token: A word as printed.
        index: The language's vocabulary.
        clitics: The enclitics in force, from :func:`load_clitics`.

    Returns:
        The prodelision readings, ranked.
    """
    return tuple(a for a in analyse(token, index, clitics) if a.kind is Kind.PRODELISION)


