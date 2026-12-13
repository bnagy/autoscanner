"""Derive a regular form's vowel lengths from its lemma and its ending.

The lexicon answers for a form when a dictionary lists it, and 4,253 of the 29,298 held-out word
types are of that shape or not. Most of them are ordinary inflections of ordinary words, so this
module builds an artefact of derived readings for the forms the dictionaries leave silent: the
lemma is found from the form's stem, and the lengths come from the lemma's own reading plus the
ending's, which is a table mined from the index and committed as knowledge.

The readings are provisional. They cost more than either dictionary's, so they speak only where
both are silent, and they never license a macron, because a derivation is an inference from a
paradigm rather than a statement about a vowel (ADR 0006).
"""

from __future__ import annotations

import bisect
import hashlib
import json
import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from autoscanner.corpus.lexicon import form_lengths
from autoscanner.quantity import Length, Lexicon, Reading

#: Version of the artefact layout, raised whenever the record shape changes.
SCHEMA_VERSION = 1

MORPHOLOGY_NAME = 'morphology.jsonl'
MANIFEST_NAME = 'manifest.json'

#: The shortest stem a derivation may use. A two-letter stem matches too much.
MIN_STEM = 3

#: How many times an ending must be attested before the table keeps it.
MIN_ATTESTATIONS = 20

#: The largest number of readings a key may receive.
MAX_DERIVATIONS = 8


@dataclass(frozen=True, slots=True)
class Ending:
    """One inflectional ending, with the lengths it carries."""

    text: str
    lengths: tuple[Length, ...]
    pos: frozenset[str]
    count: int
    source: str


@dataclass(frozen=True, slots=True)
class Endings:
    """The endings in force, longest first."""

    entries: tuple[Ending, ...]

    def matches(self, key: str) -> tuple[tuple[Ending, str], ...]:
        """Return every ending *key* ends with, and the stem it leaves.

        Args:
            key: A normalised key.

        Returns:
            One pair per ending, longest first; empty when no ending fits.
        """
        out: list[tuple[Ending, str]] = []
        for entry in self.entries:
            if key.endswith(entry.text) and len(key) > len(entry.text) + MIN_STEM - 1:
                out.append((entry, key[: -len(entry.text)]))
        return tuple(out)


def load_endings(path: Path) -> Endings:
    """Read the ending table.

    Args:
        path: The TOML file to read.

    Returns:
        The endings, longest first.

    Raises:
        ValueError: If an ending states no lengths or no evidence.
    """
    import tomllib

    data = tomllib.loads(path.read_text(encoding='utf-8'))
    out: list[Ending] = []
    for entry in data.get('ending', []):
        text = str(entry.get('text', ''))
        lengths = tuple(Length(str(value)) for value in entry.get('lengths', ()))
        if not text or not lengths or not entry.get('source'):
            raise ValueError(f'{path}: an ending needs text, lengths and a source')
        out.append(
            Ending(
                text=text,
                lengths=lengths,
                pos=frozenset(str(value) for value in entry.get('pos', ())),
                count=int(entry.get('count', 0)),
                source=str(entry['source']),
            )
        )
    return Endings(entries=tuple(sorted(out, key=lambda entry: (-len(entry.text), entry.text))))


def mine_endings(index: Path, path: Path, minimum: int = MIN_ATTESTATIONS) -> int:
    """Mine the ending table from the index and write it as knowledge.

    For every (form, lemma) pair the index holds, the stem is the longest common prefix and the
    ending is what the form has beyond it. An ending is kept when it is attested at least
    *minimum* times and every attestation agrees on its lengths; one whose attestations disagree
    is dropped rather than averaged, because a disagreement is evidence that it is not one thing.

    Args:
        index: The SQLite index built by the `wikt` tool.
        path: The TOML file to write.
        minimum: How many attestations an ending needs.

    Returns:
        How many endings were written.
    """
    patterns: dict[str, dict[tuple[str, ...], int]] = defaultdict(lambda: defaultdict(int))
    parts: dict[str, set[str]] = defaultdict(set)
    connection = sqlite3.connect(f'file:{index}?mode=ro', uri=True)
    try:
        for form, lemma, pos in connection.execute('SELECT form, lemma, pos FROM forms'):
            printed = str(form)
            target = str(lemma)
            cut = 0
            while cut < len(printed) and cut < len(target) and printed[cut] == target[cut]:
                cut += 1
            if cut < MIN_STEM or cut >= len(printed):
                continue
            ending = ''.join(char for char in printed[cut:].lower() if char.isalpha())
            if not ending or len(ending) > 6:
                continue
            vowels_before = len([char for char in printed[:cut].lower() if char in 'aeiouy'])
            lengths = form_lengths(printed)[vowels_before:]
            if not lengths:
                continue
            patterns[ending][lengths] += 1
            if pos:
                parts[ending].add(str(pos))
    finally:
        connection.close()
    kept: list[str] = []
    for ending, counts in sorted(patterns.items()):
        (lengths, hits), *rest = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
        if hits < minimum or rest:
            continue
        kept.append(
            '\n'.join(
                (
                    '[[ending]]',
                    f'text = "{ending}"',
                    'lengths = [' + ', '.join(f'"{value}"' for value in lengths) + ']',
                    'pos = [' + ', '.join(f'"{value}"' for value in sorted(parts[ending])) + ']',
                    f'count = {hits}',
                    'source = "mined from the Wiktionary index, '
                    f'{hits} attestations, 2026-12-01"',
                )
            )
        )
    header = (
        '# The endings a regular form may carry, mined from the Wiktionary index.\n'
        '#\n'
        '# Each entry is kept because twenty attestations agree on its lengths; an ending\n'
        '# whose attestations disagree is dropped rather than averaged. Regenerate with\n'
        '# corpus.morphology.mine_endings, which is what wrote this file on 2026-12-01.\n'
    )
    path.write_text(header + '\n' + '\n\n'.join(kept) + '\n', encoding='utf-8')
    return len(kept)


def _project(
    lengths: tuple[Length, ...], ending: Ending, stem_vowels: int
) -> tuple[Length, ...] | None:
    """Return the derived lengths, or None when the lemma does not cover the stem.

    Args:
        lengths: The lemma reading's lengths, one per vowel letter.
        ending: The ending the form carries.
        stem_vowels: How many vowels the stem has.

    Returns:
        The lengths of the whole form, or None when the reading is too short.
    """
    if len(lengths) < stem_vowels:
        return None
    return (*lengths[:stem_vowels], *ending.lengths)


def derive(
    key: str, lexicon: Lexicon, endings: Endings, lemmas: Sequence[str]
) -> tuple[Reading, ...]:
    """Return the provisional readings the morphology can derive for *key*.

    The lemma is the shortest indexed lemma that starts with the form's stem, and the lengths are
    the lemma's own for the stem followed by the ending's. Every lemma that fits is kept, because
    the meter chooses at M3 and one guessed lemma would hide the ambiguity.

    Args:
        key: The normalised key of a form the dictionaries leave silent.
        lexicon: The readings the lexicon holds, by key.
        endings: The endings in force.
        lemmas: Every lemma key the index holds, sorted.

    Returns:
        The derived readings, at most :data:`MAX_DERIVATIONS`, ordered by lemma.
    """
    out: list[Reading] = []
    for ending, stem in endings.matches(key):
        if len(stem) < MIN_STEM:
            continue
        vowels = len([char for char in stem if char in 'aeiouy'])
        start = bisect.bisect_left(lemmas, stem)
        stop = bisect.bisect_left(lemmas, stem + '\U0010ffff')
        for lemma in lemmas[start:stop]:
            for reading in lexicon.readings(lemma):
                if ending.pos and reading.pos and reading.pos not in ending.pos:
                    continue
                lengths = _project(reading.lengths, ending, vowels)
                if lengths is None:
                    continue
                out.append(
                    Reading(
                        lemma=reading.lemma,
                        pos=reading.pos,
                        tags=(),
                        lengths=lengths,
                        source='morphology',
                        evidence=(
                            f'{reading.lemma} + {ending.text} '
                            f'({ending.count} attestations)'
                        ),
                        provisional=True,
                    )
                )
            if len(out) >= MAX_DERIVATIONS:
                return tuple(out[:MAX_DERIVATIONS])
    return tuple(out)


@dataclass(frozen=True, slots=True)
class MorphologyManifest:
    """What was derived, from what, and how much of it."""

    source: Path
    source_sha256: str
    lexicon: Path
    endings: Path
    entries: int
    readings: int
    strata: Mapping[str, int]
    artefact_sha256: str
    artefact_bytes: int

    def as_dict(self) -> dict[str, Any]:
        """Return the manifest as a JSON-ready mapping.

        Returns:
            A mapping with the schema version, the inputs, the counts and the artefact digest.
        """
        return {
            'schema': SCHEMA_VERSION,
            'generator': 'autoscanner build-morphology',
            'source': {'path': str(self.source), 'sha256': self.source_sha256},
            'lexicon': str(self.lexicon),
            'endings': str(self.endings),
            'counts': {'keys': self.entries, 'readings': self.readings},
            'strata': dict(self.strata),
            'artefact': {
                'name': MORPHOLOGY_NAME,
                'sha256': self.artefact_sha256,
                'bytes': self.artefact_bytes,
            },
        }


def _sha256(path: Path) -> str:
    """Return the SHA-256 digest of a file.

    Args:
        path: The file to digest.

    Returns:
        The digest, in hexadecimal.
    """
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def build_morphology(
    index: Path,
    lexicon: Path,
    endings: Path,
    out: Path,
    vocabulary: Iterable[str] | None = None,
) -> MorphologyManifest:
    """Write derived readings for the forms the dictionaries leave silent.

    Args:
        index: The SQLite index built by the `wikt` tool.
        lexicon: The lexicon artefact whose readings the derivations project.
        endings: The ending table.
        out: The directory to write ``morphology.jsonl`` and ``manifest.json`` into.
        vocabulary: The keys to cover; when None, every key the index holds.

    Returns:
        The manifest of what was written.
    """
    out.mkdir(parents=True, exist_ok=True)
    destination = out / MORPHOLOGY_NAME
    readings_of = Lexicon.load(lexicon)
    table = load_endings(endings)
    strata: dict[str, int] = defaultdict(int)
    connection = sqlite3.connect(f'file:{index}?mode=ro', uri=True)
    try:
        lemmas = [str(row[0]) for row in connection.execute('SELECT DISTINCT key FROM lemmas')]
        lemmas.sort()
        keys = (
            sorted({str(key) for key in vocabulary})
            if vocabulary is not None
            else [str(row[0]) for row in connection.execute('SELECT DISTINCT key FROM forms')]
        )
    finally:
        connection.close()
    entries = readings = 0
    with destination.open('w', encoding='utf-8') as handle:
        for key in keys:
            if not key:
                continue
            if readings_of.readings(key):
                strata['already_known'] += 1
                continue
            derived = derive(key, readings_of, table, lemmas)
            if not derived:
                strata['no_derivation'] += 1
                continue
            entries += 1
            readings += len(derived)
            record: Mapping[str, Any] = {
                'key': key,
                'readings': [
                    {
                        'lemma': reading.lemma,
                        'pos': reading.pos,
                        'tags': list(reading.tags),
                        'lengths': [str(value) for value in reading.lengths],
                        'source': reading.source,
                        'evidence': reading.evidence,
                        'provisional': reading.provisional,
                    }
                    for reading in derived
                ],
            }
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + '\n')
    manifest = MorphologyManifest(
        source=index,
        source_sha256=_sha256(index),
        lexicon=lexicon,
        endings=endings,
        entries=entries,
        readings=readings,
        strata=dict(strata),
        artefact_sha256=_sha256(destination),
        artefact_bytes=destination.stat().st_size,
    )
    (out / MANIFEST_NAME).write_text(
        json.dumps(manifest.as_dict(), indent=2, sort_keys=True) + '\n', encoding='utf-8'
    )
    return manifest



