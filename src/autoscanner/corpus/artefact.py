"""Build the derived gold artefact: one JSONL record per verse, plus a manifest.

The artefact is deterministic: the same source bytes produce the same artefact bytes, so
a rebuild can be compared against the previous one and the manifest can record the
artefact's own digest.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import autoscanner
from autoscanner.corpus.hypotactic import Document, read_document
from autoscanner.corpus.labels import LabelInventory
from autoscanner.model import Line, LineFlag, Poem, Weight

#: Version of the artefact layout, raised whenever the record shape changes.
SCHEMA_VERSION = 1

ARTEFACT_NAME = 'gold.jsonl'
MANIFEST_NAME = 'manifest.json'


@dataclass
class Counts:
    """Counts gathered while building, so that the source can be reconciled."""

    poems: int = 0
    lines: int = 0
    segments: int = 0
    words: int = 0
    syllables: int = 0
    empty_segments: int = 0
    unknown_weights: int = 0
    word_text_mismatch: int = 0
    hypermetric_lines: int = 0
    incertum_lines: int = 0
    source_defect_lines: int = 0
    by_author: dict[str, dict[str, int]] = field(default_factory=lambda: defaultdict(dict))

    def as_dict(self) -> dict[str, Any]:
        """Return the counts as a JSON-ready mapping.

        Returns:
            A mapping of counter names to values, with per-author counts nested.
        """
        data: dict[str, Any] = {
            name: getattr(self, name)
            for name in (
                'poems', 'lines', 'segments', 'words', 'syllables', 'empty_segments',
                'unknown_weights', 'word_text_mismatch', 'hypermetric_lines',
                'incertum_lines', 'source_defect_lines',
            )
        }
        data['by_author'] = {author: dict(values) for author, values in self.by_author.items()}
        return data


@dataclass(frozen=True, slots=True)
class Manifest:
    """What was built, from what, and with which counts."""

    sources: tuple[dict[str, Any], ...]
    counts: dict[str, Any]
    labels: dict[str, int]
    artefact: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        """Return the manifest as a JSON-ready mapping.

        Returns:
            A mapping carrying the schema version, generator, sources and counts.
        """
        return {
            'schema': SCHEMA_VERSION,
            'generator': f'autoscanner {autoscanner.__version__}',
            'sources': list(self.sources),
            'counts': self.counts,
            'labels': self.labels,
            'artefact': self.artefact,
        }


def record_for(poem: Poem, document: Document) -> list[dict[str, Any]]:
    """Return the artefact records for one poem, one per verse.

    Args:
        poem: The poem to serialise.
        document: The document it came from, for provenance.

    Returns:
        One record per verse, each carrying poem identity, line and provenance.
    """
    identity = {
        'author': poem.author,
        'work': poem.work,
        'subwork': poem.subwork,
        'number': poem.number,
        'title': poem.title,
        'meter': poem.meter,
    }
    return [
        {
            'schema': SCHEMA_VERSION,
            'poem': identity,
            'line': line.as_dict(),
            'provenance': document.provenance.as_dict(),
        }
        for line in poem.lines
    ]


def build_artefact(source: Path, out: Path, limit: int | None = None) -> Manifest:
    """Build the artefact and manifest from a directory of author files.

    Args:
        source: Directory holding the author JSON files.
        out: Directory to write ``gold.jsonl`` and ``manifest.json`` into.
        limit: Read at most this many author files, for quick runs.

    Returns:
        The manifest describing what was read and written.
    """
    out.mkdir(parents=True, exist_ok=True)
    counts = Counts()
    labels = LabelInventory()
    sources: list[dict[str, Any]] = []
    artefact_path = out / ARTEFACT_NAME
    digest = hashlib.sha256()

    with artefact_path.open('w', encoding='utf-8') as handle:
        for index, path in enumerate(sorted(source.glob('*.json'))):
            if limit is not None and index >= limit:
                break
            document = read_document(path)
            sources.append(
                {'file': path.name, 'sha256': document.provenance.source_sha256,
                 'bytes': path.stat().st_size}
            )
            author_counts: Counter[str] = Counter()
            for poem in document.poems:
                labels.add(poem.meter)
                counts.poems += 1
                author_counts['poems'] += 1
                for line in poem.lines:
                    labels.add(line.meter)
                    counts.lines += 1
                    author_counts['lines'] += 1
                    _count_line(line, counts)
                for record in record_for(poem, document):
                    text = json.dumps(record, ensure_ascii=False, sort_keys=True) + '\n'
                    handle.write(text)
                    digest.update(text.encode('utf-8'))
            counts.by_author[document.author] = dict(author_counts)

    manifest = Manifest(
        sources=tuple(sources),
        counts=counts.as_dict(),
        labels=dict(labels.raw),
        artefact={
            'file': ARTEFACT_NAME,
            'sha256': digest.hexdigest(),
            'bytes': artefact_path.stat().st_size,
        },
    )
    (out / MANIFEST_NAME).write_text(
        json.dumps(manifest.as_dict(), ensure_ascii=False, indent=2, sort_keys=True) + '\n',
        encoding='utf-8',
    )
    return manifest


def _count_line(line: Line, counts: Counts) -> None:
    """Add one line's contribution to the counts."""
    if LineFlag.HYPERMETRIC in line.flags:
        counts.hypermetric_lines += 1
    if LineFlag.INCERTUM in line.flags:
        counts.incertum_lines += 1
    if LineFlag.SOURCE_DEFECT in line.flags:
        counts.source_defect_lines += 1
    for segment in line.segments:
        counts.segments += 1
        if not segment.words:
            counts.empty_segments += 1
        for word in segment.words:
            counts.words += 1
            counts.syllables += len(word.syllables)
            if ''.join(syllable.text for syllable in word.syllables) != word.text:
                counts.word_text_mismatch += 1
            counts.unknown_weights += sum(
                1 for syllable in word.syllables if syllable.weight is Weight.UNKNOWN
            )
