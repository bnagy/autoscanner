"""Build the quantity lexicon from the Wiktionary index, as a local artefact.

The index in `~/code/wiktionary-latin` answers one question: given a form as printed, which lemmas
and grammatical readings could it belong to, and how is each spelled with quantity marks. This
module turns that into the artefact `quantity.Lexicon` reads: one record per canonical key, listing
the lengths each reading licenses for each of the word's vowels.

The artefact is generated, so it is never committed; its manifest is, and it records the digest of
both the source index and the file written. Lengths are read the way Latin dictionaries print them:
a macron marks a long vowel, its absence a short one, and a vowel carrying both marks is one
Wiktionary declines to decide. When the index has an attested active future participle in ``-urus``
without its regular declined rows, the builder fills only the missing keys from that participle.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import unicodedata
from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

#: Version of the artefact layout, raised whenever the record shape changes.
SCHEMA_VERSION = 1

LEXICON_NAME = 'lexicon.jsonl'
MANIFEST_NAME = 'manifest.json'

#: The combining marks that tell a long vowel from a doubtful one.
MACRON = '\u0304'
BREVE = '\u0306'

#: The Latin headwords of the Perseus Lewis & Short, marks and all.
ORTH = re.compile(r'<orth[^>]*lang="la"[^>]*>([^<]{1,60})</orth>')

#: Regular first/second-declension endings of an active future participle in -ūrus, with the
#: vowel lengths Wiktionary's `amātūrus` table states for them. The attested -us form is the
#: base and is never regenerated; only missing declined keys are filled from it.
_FUTURE_PARTICIPLE_ENDINGS: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...] = (
    (
        'a',
        ('short',),
        (
            'accusative+neuter+plural',
            'feminine+nominative+singular',
            'feminine+singular+vocative',
            'neuter+nominative+plural',
            'neuter+plural+vocative',
        ),
    ),
    ('a', ('long',), ('ablative+feminine+singular',)),
    (
        'ae',
        ('short', 'short'),
        (
            'dative+feminine+singular',
            'feminine+genitive+singular',
            'feminine+nominative+plural',
            'feminine+plural+vocative',
        ),
    ),
    ('am', ('short',), ('accusative+feminine+singular',)),
    ('arum', ('long', 'short'), ('feminine+genitive+plural',)),
    ('as', ('long',), ('accusative+feminine+plural',)),
    ('e', ('short',), ('masculine+singular+vocative',)),
    (
        'i',
        ('long',),
        (
            'genitive+masculine+singular',
            'genitive+neuter+singular',
            'masculine+nominative+plural',
            'masculine+plural+vocative',
        ),
    ),
    (
        'is',
        ('long',),
        (
            'ablative+feminine+masculine+neuter+plural',
            'dative+feminine+masculine+neuter+plural',
        ),
    ),
    (
        'o',
        ('long',),
        (
            'ablative+masculine+singular',
            'ablative+neuter+singular',
            'dative+masculine+singular',
            'dative+neuter+singular',
        ),
    ),
    ('orum', ('long', 'short'), ('genitive+masculine+plural', 'genitive+neuter+plural')),
    ('os', ('long',), ('accusative+masculine+plural',)),
    (
        'um',
        ('short',),
        (
            'accusative+masculine+singular',
            'accusative+neuter+singular',
            'neuter+nominative+singular',
            'neuter+singular+vocative',
        ),
    ),
)


def _deaccent(text: str) -> str:
    """Return *text* as lowercase letters without combining marks.

    Args:
        text: A word as printed.

    Returns:
        The word's letters, lowercased.
    """
    decomposed = unicodedata.normalize('NFD', text)
    return ''.join(char for char in decomposed if unicodedata.category(char) != 'Mn').lower()


def key_of(text: str) -> str:
    """Return the canonical key of a form, as the analyser computes it.

    Args:
        text: A word as printed.

    Returns:
        Its letters, normalised the way ``orthography.normalise`` does it.
    """
    plain = ''.join(char for char in _deaccent(text) if char.isalpha())
    return ''.join({'v': 'u', 'j': 'i'}.get(char, char) for char in plain)


def _marked_slots(text: str) -> Iterator[tuple[str, list[str]]]:
    """Yield each letter that occupies a vowel slot with its combining marks.

    The `u` of `qu` is not a vowel slot and is skipped, exactly as the analyser counts. A printed
    `v` or `j` is kept because it folds to a vowel letter whose slot carries no evidence of its own.

    Args:
        text: A form or headword as printed.

    Yields:
        One ``(letter, combining_marks)`` pair per vowel slot, in order.
    """
    decomposed = unicodedata.normalize('NFD', text.lower())
    previous = ''
    index = 0
    while index < len(decomposed):
        char = decomposed[index]
        index += 1
        marks: list[str] = []
        while index < len(decomposed) and unicodedata.combining(decomposed[index]):
            marks.append(decomposed[index])
            index += 1
        if not char.isalpha():
            continue
        if char in 'vj' or (
            char in 'aeiouy' and not (char == 'u' and previous == 'q')
        ):
            yield char, marks
        previous = char


def form_lengths(form: str) -> tuple[str, ...]:
    """Return one length per vowel letter of *form*, as its marks state it.

    The `u` of `qu` is not a vowel, so it is not counted, exactly as the analyser counts. A vowel
    carrying both a macron and a breve is one Wiktionary declines to decide, and is reported as
    unknown rather than as either length.

    Args:
        form: A form as the index spells it, with whatever marks it carries.

    Returns:
        ``long``, ``short`` or ``unk`` for each vowel letter, in order.
    """
    out: list[str] = []
    for char, marks in _marked_slots(form):
        if char in 'vj':
            # A printed consonant folds to a vowel letter, and the slot it leaves carries no
            # evidence of its own: the division decides whether it is a nucleus.
            out.append('unk')
        elif MACRON in marks and BREVE in marks:
            out.append('unk')
        elif BREVE in marks:
            out.append('short')
        else:
            out.append('long' if MACRON in marks else 'short')
    return tuple(out)


def lewis_short_lengths(headword: str) -> tuple[str, ...]:
    """Return one length per vowel letter of a Lewis & Short headword.

    L&S marks a long vowel with a macron and a short one with a breve, and leaves the rest
    unmarked. Silence there is not evidence of a short vowel, so an unmarked vowel is unknown.

    Args:
        headword: A headword as the dictionary prints it.

    Returns:
        ``long``, ``short`` or ``unk`` for each vowel letter, in order.
    """
    out: list[str] = []
    for char, marks in _marked_slots(headword):
        if char in 'vj':
            out.append('unk')
        elif MACRON in marks and BREVE not in marks:
            out.append('long')
        elif BREVE in marks and MACRON not in marks:
            out.append('short')
        else:
            out.append('unk')
    return tuple(out)


def _lewis_short_readings(path: Path) -> dict[str, list[dict[str, Any]]]:
    """Return the readings the Perseus Lewis & Short licenses, by key.

    Args:
        path: The TEI XML of the dictionary.

    Returns:
        One list of reading records per canonical key.
    """
    text = path.read_text(encoding='utf-8', errors='replace')
    found: dict[str, dict[tuple[str, ...], dict[str, Any]]] = defaultdict(dict)
    for entry in text.split('<entryFree')[1:]:
        match = ORTH.search(entry)
        if match is None:
            continue
        headword = match.group(1)
        if '-' in headword or '.' in headword:
            continue
        key = key_of(headword)
        if len(key) < 2:
            continue
        lengths = lewis_short_lengths(headword)
        if not key or not lengths:
            continue
        found[key].setdefault(
            lengths,
            {
                'lemma': headword.strip(),
                'pos': '',
                'tags': [],
                'lengths': list(lengths),
                'source': 'lewis-short',
                'evidence': f'Lewis & Short (Perseus), headword {headword.strip()}',
            },
        )
    return {key: list(entries.values()) for key, entries in found.items()}


@dataclass(frozen=True, slots=True)
class LexiconManifest:
    """What was built, from what, and how much of it."""

    source: Path
    source_sha256: str
    entries: int
    readings: int
    artefact_sha256: str
    artefact_bytes: int
    lexical: Path | None = None
    lexical_sha256: str = ''

    def as_dict(self) -> dict[str, Any]:
        """Return the manifest as a JSON-ready mapping.

        Returns:
            A mapping carrying the schema version, the source, the counts and the artefact digest.
        """
        return {
            'schema': SCHEMA_VERSION,
            'generator': 'autoscanner build-lexicon',
            'source': {'path': str(self.source), 'sha256': self.source_sha256},
            'counts': {'keys': self.entries, 'readings': self.readings},
            'lexical': (
                {'path': str(self.lexical), 'sha256': self.lexical_sha256}
                if self.lexical is not None
                else None
            ),
            'artefact': {
                'name': LEXICON_NAME,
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


def _readings_for(connection: sqlite3.Connection, key: str) -> list[dict[str, Any]]:
    """Return the readings the index licenses for *key*.

    Args:
        connection: The open index.
        key: The canonical key to look up.

    Returns:
        One record per lemma, part of speech and set of lengths, with the tags that reached it.
        Rows whose source is ``form-of`` are Wiktionary pages for inflected forms rather than
        the lemma's own inflection table, and are not counted as lexicon support.
    """
    grouped: dict[tuple[str, str, tuple[str, ...]], set[str]] = defaultdict(set)
    rows = connection.execute(
        "SELECT form, lemma, pos, tags FROM forms WHERE key = ? AND source != 'form-of'",
        (key,),
    ).fetchall()
    for form, lemma, pos, tags in rows:
        lengths = form_lengths(str(form))
        grouped[(str(lemma), str(pos or ''), lengths)].add(str(tags or ''))
    out: list[dict[str, Any]] = []
    for (lemma, pos, lengths), tags in sorted(grouped.items()):
        out.append(
            {
                'lemma': lemma,
                'pos': pos,
                'tags': sorted(tag for tag in tags if tag),
                'lengths': list(lengths),
                'source': 'wiktionary',
                'evidence': 'kaikki.org Latin extract of Wiktionary',
            }
        )
    return out


def _future_participle_readings(
    connection: sqlite3.Connection, existing: frozenset[str]
) -> dict[str, list[dict[str, Any]]]:
    """Return missing regular declensions of attested active future participles.

    An active future participle the index states as a conjugation form in ``-urus`` supplies
    the stem and its vowel lengths. Its regular first/second-declension forms are generated only
    when their key is absent from *existing*, so the index's own rows are never replaced and a
    word merely ending in ``-urus`` is not treated as a participle.

    Args:
        connection: The open Wiktionary index.
        existing: Every key the index already holds.

    Returns:
        Reading records for the missing keys, grouped by canonical key.
    """
    rows = connection.execute(
        "SELECT key, form, pos, tags FROM forms "
        "WHERE source = 'conjugation' AND key LIKE '%urus'"
    ).fetchall()
    grouped: dict[str, dict[tuple[str, str, tuple[str, ...]], set[str]]] = defaultdict(
        lambda: defaultdict(set)
    )
    base_forms: dict[str, str] = {}
    for raw_key, raw_form, raw_pos, raw_tags in rows:
        key = str(raw_key)
        form = str(raw_form)
        tags = set(str(raw_tags or '').split('+'))
        if not {'active', 'future', 'participle'} <= tags:
            continue
        if key_of(form) != key or not key.endswith('urus'):
            continue
        lengths = form_lengths(form)
        stem = key[:-2]
        if len(lengths) != len(form_lengths(stem)) + 1 or lengths[-1] != 'short':
            continue
        base_forms[key] = form
        stem_lengths = lengths[:-1]
        for ending, ending_lengths, ending_tags in _FUTURE_PARTICIPLE_ENDINGS:
            derived_key = stem + ending
            if derived_key in existing:
                continue
            derived_lengths = (*stem_lengths, *ending_lengths)
            if len(derived_lengths) != len(form_lengths(derived_key)):
                continue
            grouped[derived_key][(key, str(raw_pos or ''), derived_lengths)].update(
                ending_tags
            )
    out: dict[str, list[dict[str, Any]]] = {}
    for derived_key, groups in sorted(grouped.items()):
        records: list[dict[str, Any]] = []
        for (lemma, pos, lengths), tags in sorted(groups.items()):
            records.append(
                {
                    'lemma': lemma,
                    'pos': pos,
                    'tags': sorted(tags),
                    'lengths': list(lengths),
                    'source': 'wiktionary',
                    'evidence': (
                        f'derived from Wiktionary future participle {base_forms[lemma]}'
                    ),
                }
            )
        out[derived_key] = records
    return out


def build_lexicon(
    index: Path,
    out: Path,
    vocabulary: Iterable[str] | None = None,
    lewis_short: Path | None = None,
) -> LexiconManifest:
    """Write a quantity lexicon for a vocabulary, or for everything the index holds.

    Args:
        index: The SQLite index built by the `wikt` tool.
        out: The directory to write ``lexicon.jsonl`` and ``manifest.json`` into.
        vocabulary: The keys to cover; when None, every key the index holds.
        lewis_short: The Perseus Lewis & Short XML, whose readings rank above the index's.

    Returns:
        The manifest of what was written.
    """
    out.mkdir(parents=True, exist_ok=True)
    destination = out / LEXICON_NAME
    lexical = _lewis_short_readings(lewis_short) if lewis_short is not None else {}
    connection = sqlite3.connect(f'file:{index}?mode=ro', uri=True)
    try:
        all_keys = {
            str(row[0]) for row in connection.execute('SELECT DISTINCT key FROM forms')
        }
        derived = _future_participle_readings(connection, frozenset(all_keys))
        if vocabulary is not None:
            wanted = {str(key) for key in vocabulary}
            keys = sorted(wanted)
            derived = {key: readings for key, readings in derived.items() if key in wanted}
        else:
            # Every key either source knows: the index's forms and the dictionary's headwords.
            keys = sorted(all_keys | set(lexical) | set(derived))
        entries = 0
        readings = 0
        with destination.open('w', encoding='utf-8') as handle:
            for key in keys:
                if not key:
                    continue
                found = (
                    lexical.get(key, [])
                    + _readings_for(connection, key)
                    + derived.get(key, [])
                )
                if not found:
                    continue
                entries += 1
                readings += len(found)
                record: Mapping[str, Any] = {'key': key, 'readings': found}
                handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + '\n')
    finally:
        connection.close()
    manifest = LexiconManifest(
        source=index,
        source_sha256=_sha256(index),
        entries=entries,
        readings=readings,
        artefact_sha256=_sha256(destination),
        artefact_bytes=destination.stat().st_size,
        lexical=lewis_short,
        lexical_sha256=_sha256(lewis_short) if lewis_short is not None else '',
    )
    (out / MANIFEST_NAME).write_text(
        json.dumps(manifest.as_dict(), indent=2, sort_keys=True) + '\n', encoding='utf-8'
    )
    return manifest

