"""The syllable count a word form is used with, where its letters leave the count open.

Most Latin words divide the same way wherever they appear, and the letters say so: `arma` is two
syllables because it has two vowels. A minority do not, and those are the words that cost a scanner
its lines. `Troia` has two vowels that may stand apart or together, `cui` has a `u` that may be a
consonant or part of the nucleus, and `studiis` has two `i` that are usually two syllables and
occasionally one. Nothing in the spelling decides any of them; the meter of a particular line does,
and a scanner that has only the letters and a price is guessing.

A poet's practice is the missing evidence, and it is a fact about the word rather than about the
line. This module records it: for each form whose letters leave the count open, the count the corpus
uses it with, how many tokens that rests on, and how uniform its practice is. A scanner consults it
the way it consults the lexicon, and a reading that disagrees with it pays a price.

Three limits are deliberate. Nothing here states a vowel's length or a syllable's weight, because a
count is a much weaker claim and a much safer one. Nothing here records a form whose letters settle
the count already, since the entry would only repeat the letters. And nothing here records a form
the corpus uses with more than one count on any scale, because `Troia` is two syllables in
twenty-seven lines and three in nine, and a record that had to choose between them would be
inventing a fact.
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

from autoscanner.model import Line
from autoscanner.orthography import OrthographyProfiles, normalise
from autoscanner.quantity import SCANSION_COST, Length, Reading
from autoscanner.text import VOWELS


class CountsError(Exception):
    """A counts artefact omits something the loader refuses to guess."""


#: Version of the artefact layout, raised whenever the record shape changes.
SCHEMA_VERSION = 1

COUNTS_NAME = 'counts.jsonl'
SCANSIONS_NAME = 'scansions.jsonl'
MANIFEST_NAME = 'manifest.json'



def ambiguous(key: str) -> bool:
    """Return whether a form's letters leave its syllable count open.

    Two things open it. A `u` or `i` before a vowel may be a consonant or a nucleus, which is the
    role question, and two vowels side by side may be one nucleus or two, which is the synizesis
    question. The `u` of `qu` is part of the consonant before it and open to neither.

    Args:
        key: A form's normalised letters.

    Returns:
        True when the letters admit more than one count.
    """
    for index, char in enumerate(key):
        following = key[index + 1 : index + 2]
        after_q = char == 'u' and index and key[index - 1] == 'q'
        if after_q or following not in VOWELS:
            continue
        if char in 'iu' or char in VOWELS:
            return True
    return False


@dataclass(frozen=True, slots=True)
class Count:
    """One form's syllable count, with the evidence behind it."""

    key: str
    syllables: int
    tokens: int
    share: float
    division: str

    def as_dict(self) -> dict[str, Any]:
        """Return the count as a JSON-ready mapping.

        Returns:
            A mapping with string keys, ready to serialise.
        """
        return {
            'key': self.key,
            'syllables': self.syllables,
            'tokens': self.tokens,
            'share': round(self.share, 6),
            'division': self.division,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Count:
        """Build a count from its mapping form.

        Args:
            data: A mapping in the form :meth:`as_dict` produces.

        Returns:
            The count that mapping describes.

        Raises:
            CountsError: If a field is missing.
        """
        try:
            return cls(
                key=str(data['key']),
                syllables=int(data['syllables']),
                tokens=int(data['tokens']),
                share=float(data['share']),
                division=str(data['division']),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise CountsError(f'a count is malformed: {data!r}') from error


@dataclass(frozen=True, slots=True)
class Counts:
    """The counts in force, keyed by the letters of the form they belong to."""

    entries: Mapping[str, Count]

    def of(self, key: str) -> Count | None:
        """Return the count recorded for a form.

        Args:
            key: The form's normalised letters.

        Returns:
            The count, or None when the corpus said nothing about the form.
        """
        return self.entries.get(key)

    @classmethod
    def empty(cls) -> Counts:
        """Return a record that knows nothing.

        Returns:
            A record with no entries, which leaves every count to the division.
        """
        return cls(entries={})

    @classmethod
    def load(cls, path: Path) -> Counts:
        """Read a counts artefact.

        Args:
            path: The JSONL file to read.

        Returns:
            The counts it describes.

        Raises:
            CountsError: If a record is malformed or a key repeats.
        """
        entries: dict[str, Count] = {}
        with path.open(encoding='utf-8') as handle:
            for number, raw in enumerate(handle, start=1):
                record = json.loads(raw)
                count = Count.from_dict(record)
                if not count.key:
                    raise CountsError(f'{path}:{number} has no key')
                if count.key in entries:
                    raise CountsError(f'{path}:{number} repeats {count.key!r}')
                entries[count.key] = count
        return cls(entries=entries)


@dataclass(frozen=True, slots=True)
class MinedCounts:
    """What mining found, and what it kept."""

    counts: tuple[Count, ...]
    forms: int
    tokens: int
    minimum_tokens: int
    share: float
    limit: int

    @property
    def kept_tokens(self) -> int:
        """Return how many tokens the kept forms account for.

        Returns:
            The sum of the kept forms' token counts.
        """
        return sum(count.tokens for count in self.counts)


def cuts_of(division: str, letters: str) -> tuple[int, ...] | None:
    """Return the syllable boundaries an artefact records, as offsets in the word's letters.

    The artefact keeps the division as the corpus printed it, so `pul|vis` folds to `pul|uis` and
    the boundary stays where it was. What is read here is where the cut falls and not how the
    letters were spelled, because the corpus writes `v` and `u` both ways and neither spelling is
    evidence about which of them is a vowel.

    Args:
        division: The division as the artefact records it, syllables joined by ``|``.
        letters: The word's normalised letters, which the division must describe.

    Returns:
        The offsets at which every syllable after the first begins, or None when the division
        describes a word these letters are not.
    """
    parts = []
    for part in division.split('|'):
        flat = unicodedata.normalize('NFD', part.lower())
        flat = ''.join(char for char in flat if not unicodedata.combining(char))
        clean = ''.join({'v': 'u', 'j': 'i'}.get(char, char) for char in flat if char.isalpha())
        if clean:
            parts.append(clean)
    if not parts or ''.join(parts) != letters:
        return None
    out = []
    offset = 0
    for part in parts[:-1]:
        offset += len(part)
        out.append(offset)
    return tuple(out)


def capitalised_forms(lines: Iterable[Line], profiles: OrthographyProfiles) -> frozenset[str]:
    """Return the forms a capital anywhere but the start of a line proposes as names.

    Edited texts capitalise named entities, so a capital is how an inflected name the dictionaries
    do not list is found at all. It only proposes: every line's first word carries a capital
    whether or not it is a name, and `Deos` at the head of a line says nothing about `deos`. A form
    proposed here is then counted over every occurrence it has, so a common word that a sentence
    start wrongly proposed still ends up with the count its occurrences agree on.

    Args:
        lines: The verses to read.
        profiles: The orthographies words are read in.

    Returns:
        The forms that at least one mid-line capital proposes.
    """
    proposed: set[str] = set()
    for line in lines:
        for index, word in enumerate(line.words):
            if index == 0 or not word.text[:1].isupper():
                continue
            proposed.add(normalise(word.text, profiles.for_text(word.text)).normalised)
    return frozenset(proposed)


#: The onsets Latin spelling does not use, which mark a form as borrowed.
GREEK_ONSETS = frozenset({'ch', 'th', 'ph', 'rh', 'mn', 'pt', 'ps', 'x', 'z'})


def looks_greek(key: str) -> bool:
    """Return whether a form's letters mark it as a Greek name.

    Latin spelling has no `y`, begins no word with `eu`, and begins no word with `ch`, `th`, `ph`,
    `rh`, `mn`, `pt` or `ps`, so any of them is evidence that the form was borrowed rather than
    inherited. It is a hint for choosing what to mine and not a decision about how to scan:
    `Euander` and `Eurōque` are both Greek, and the corpus divides the `Eu` of one and joins the
    `Eu` of the other.

    Args:
        key: A form's normalised letters.

    Returns:
        True when the form carries a `y`, opens `eu`, or opens with a Greek onset.
    """
    onset = ''
    for char in key:
        if char in VOWELS:
            break
        onset += char
    return 'y' in key or key.startswith('eu') or onset in GREEK_ONSETS


def mine_counts(
    lines: Iterable[Line],
    profiles: OrthographyProfiles,
    minimum_tokens: int = 20,
    share: float = 0.95,
    limit: int = 1000,
    allowed: frozenset[str] | None = None,
    greek_only: bool = False,
) -> MinedCounts:
    """Return the syllable count of every hard form the corpus uses plainly.

    A form is kept when its letters leave the count open, when the corpus shows it at least
    *minimum_tokens* times, and when one count accounts for at least *share* of those tokens. The
    rest of the corpus is then discarded, which is the point: a form used with two counts is not
    evidence for either, and recording one of them would be inventing a fact.

    Forms are ranked by how often the corpus uses them, so that a bound on how many may be kept
    keeps the ones that matter.

    Args:
        lines: The verses to mine, already chosen by the caller.
        profiles: The orthographies words are read in.
        minimum_tokens: How often a form must appear before its count may be recorded.
        share: How much of a form's usage one count must account for.
        limit: How many forms to keep, the most frequent first.
        allowed: The forms worth recording, or None for every form the corpus has evidence for.
        greek_only: Whether to mine the Greek names alone, which are kept whether or not their
            letters leave the count open, because a borrowed name's scansion is worth having.

    Returns:
        The counts, with the totals that say how much of the corpus they came from.
    """
    counts: dict[str, Counter[int]] = {}
    divisions: dict[str, Counter[str]] = {}
    seen = 0
    for line in lines:
        for word in line.words:
            profile = profiles.for_text(word.text)
            key = normalise(word.text, profile).normalised
            wanted = looks_greek(key) if greek_only else ambiguous(key)
            if (allowed is not None and key not in allowed) or not wanted:
                continue

            seen += 1
            tally = counts.get(key)
            if tally is None:
                tally = counts[key] = Counter()
            tally[len(word.syllables)] += 1
            division = '|'.join(syllable.text for syllable in word.syllables)
            marks = divisions.get(key)
            if marks is None:
                marks = divisions[key] = Counter()
            marks[division] += 1
    kept: list[Count] = []
    for key, tally in counts.items():
        total = sum(tally.values())
        syllables, commonest = tally.most_common(1)[0]
        proportion = commonest / total
        if total < minimum_tokens or proportion < share:
            continue
        kept.append(
            Count(
                key=key,
                syllables=syllables,
                tokens=total,
                share=proportion,
                division=divisions[key].most_common(1)[0][0],
            )
        )
    kept.sort(key=lambda count: (-count.tokens, count.key))
    return MinedCounts(
        counts=tuple(kept[:limit]),
        forms=len(counts),
        tokens=seen,
        minimum_tokens=minimum_tokens,
        share=share,
        limit=limit,
    )


def write_counts(mined: MinedCounts, out: Path, origin: str) -> dict[str, Any]:
    """Write the counts and their manifest, and return the manifest.

    The artefact is generated rather than authored, so it is written beside a manifest that
    records its digest, what it was mined from and the thresholds that produced it.

    Args:
        mined: The counts to write.
        out: The directory to write into.
        origin: What the counts were mined from, for the manifest.

    Returns:
        The manifest, as it was written.
    """
    out.mkdir(parents=True, exist_ok=True)
    name = out / COUNTS_NAME
    with name.open('w', encoding='utf-8') as handle:
        for count in mined.counts:
            handle.write(json.dumps(count.as_dict(), ensure_ascii=False) + '\n')
    digest = hashlib.sha256(name.read_bytes()).hexdigest()
    manifest: dict[str, Any] = {
        'schema': SCHEMA_VERSION,
        'generator': 'autoscanner mine-scan-counts',
        'source': {'path': origin},
        'thresholds': {
            'minimum_tokens': mined.minimum_tokens,
            'share': mined.share,
            'limit': mined.limit,
        },
        'counts': {
            'forms': mined.forms,
            'tokens': mined.tokens,
            'kept_forms': len(mined.counts),
            'kept_tokens': mined.kept_tokens,
        },
        'artefact': {
            'name': COUNTS_NAME,
            'bytes': name.stat().st_size,
            'sha256': digest,
        },
    }
    (out / MANIFEST_NAME).write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8'
    )
    return manifest


class ScansionsError(Exception):
    """A scansions artefact omits something the loader refuses to guess."""


@dataclass(frozen=True, slots=True)
class Scansion:
    """One name form's attested divisions and weights, commonest first, with the evidence."""

    key: str
    variants: tuple[tuple[tuple[str, ...], str, int], ...]
    tokens: int
    share: float
    source: str = ''

    @property
    def syllables(self) -> tuple[str, ...]:
        """Return the standard division's syllables.

        Returns:
            The syllables of the commonest division the corpus gives the form.
        """
        return self.variants[0][0]

    @property
    def weights(self) -> str:
        """Return the standard division's weights, all but the last syllable.

        Returns:
            One ``S`` or ``w`` per covered syllable of the commonest division.
        """
        return self.variants[0][1]

    def cuts(self, letters: str) -> tuple[int, ...] | None:
        """Return the standard division's boundaries, as offsets in *letters*.

        Args:
            letters: The word's normalised letters.

        Returns:
            The offsets at which every syllable after the first begins, or None when the entry's
            division does not describe these letters.
        """
        return cuts_of('|'.join(self.syllables), letters)

    def readings(self, letters: str) -> tuple[Reading, ...]:
        """Return one reading per attested division, the commonest division first.

        A form the corpus scans two ways is offered both, because the line may need either: `Pelei`
        is `Pē|le|ī` in most of the corpus and `Pē|lei` in the line that needs two syllables, and a
        standard that could not give way would break the second. Each reading states the lengths
        of every syllable but its own last, which the word alone cannot settle.

        Args:
            letters: The word's normalised letters.

        Returns:
            The readings, in the order the corpus attests them.
        """
        out = []
        for syllables, weights, _ in self.variants:
            reading = self._reading(letters, syllables, weights)
            if reading is not None:
                out.append(reading)
        return tuple(out)

    def _reading(
        self, letters: str, syllables: tuple[str, ...], weights: str
    ) -> Reading | None:
        """Return one variant's vowel lengths as a lexicon reading.

        Args:
            letters: The word's normalised letters.
            syllables: The variant's division.
            weights: The variant's weights, all but the last syllable.

        Returns:
            The reading, or None when the division does not describe these letters.
        """
        vowels = tuple(
            index
            for index, char in enumerate(letters)
            if char in VOWELS and not (char == 'u' and index and letters[index - 1] == 'q')
        )
        lengths = [Length.UNKNOWN] * len(vowels)
        cuts = cuts_of('|'.join(syllables), letters)
        if cuts is None:
            return None
        spans = list(pairwise((0, *cuts, len(letters))))
        for index, (start, end) in enumerate(spans[:-1]):
            if index >= len(weights):
                break
            inside = [place for place in vowels if start <= place < end]
            if not inside:
                continue
            mark = weights[index]
            closed = bool(letters[inside[-1] + 1 : end])
            if mark == 'w':
                # A light syllable stays light under either reading of a pair: whether the
                # first letter heads the syllable or the pair is a nucleus, neither vowel is
                # long, so both are stated short and the weight does not depend on the role.
                for place in inside:
                    lengths[vowels.index(place)] = Length.SHORT
            elif len(inside) > 1 or not closed:
                # A heavy open syllable is heavy by its nucleus. State every vowel in the
                # syllable long, because the same syllable is `ia` when the first letter is a
                # nucleus and `ja` when it is a glide onset; the weight belongs to the
                # syllable, not to one of the two possible roles of its first letter.
                for place in inside:
                    lengths[vowels.index(place)] = Length.LONG
        return Reading(
            lemma=self.key,
            pos='name',
            tags=('scansion',),
            lengths=tuple(lengths),
            source='names',
            evidence=self.source,
            # A scansion the corpus is nearly unanimous about outranks every lexicon reading; one
            # the corpus itself splits on only ties with the lexicon, because the line may need the
            # reading the corpus uses less often: Pelei is Pē|lei in the verse that needs two
            # syllables, and a standard that always won would break it.
            cost=SCANSION_COST if self.share >= 0.9 else 0,
        )


@dataclass(frozen=True, slots=True)
class Scansions:
    """The standard division and weights the corpus gives each name form."""

    entries: Mapping[str, Scansion]

    def of(self, key: str) -> Scansion | None:
        """Return the scansion the artefact holds for *key*.

        Args:
            key: The form's normalised letters.

        Returns:
            The scansion, or None when the form is not a name the corpus scans.
        """
        return self.entries.get(key)

    @classmethod
    def load(cls, path: Path) -> Scansions:
        """Read a scansions artefact, empty when the file is not there.

        Args:
            path: The JSONL file the name miner wrote.

        Returns:
            The scansions, keyed by the form's normalised letters.

        Raises:
            ScansionsError: If a record is malformed.
        """
        if not path.exists():
            return cls(entries={})
        entries: dict[str, Scansion] = {}
        with path.open(encoding='utf-8') as handle:
            for number, raw in enumerate(handle, start=1):
                try:
                    record = json.loads(raw)
                    scansion = Scansion(
                        key=str(record['key']),
                        variants=tuple(
                            (
                                tuple(str(part) for part in variant[0]),
                                str(variant[1]),
                                int(variant[2]),
                            )
                            for variant in record['variants']
                        ),
                        tokens=int(record['tokens']),
                        share=float(record['share']),
                        source=str(record.get('source') or ''),
                    )
                except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
                    raise ScansionsError(f'{path}:{number} is malformed: {raw!r}') from error
                entries[scansion.key] = scansion
        return cls(entries=entries)

