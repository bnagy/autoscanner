"""What the miners share: a word's letters, its coda and onset, and the table writer.

Each miner reads the gold artefact and writes one table with a manifest beside it, and several of
them ask the same question of a syllable: which letters are its nucleus, how many consonants close
it and how many open it. Those questions are answered once here, so that two tables cannot disagree
about the same syllable, and the manifest is written once, so that every table states the same
things about its provenance.

The letters come in two spellings. `letters` keeps the corpus's `v` and `j` as they stand, because a
miner counting vowel letters must not turn a consonant into a vowel; `folded` maps them to `u` and
`i`, which is the lexicon's key, and `letters_and_consonants` does the same while remembering which
letters were printed as consonants.
"""

from __future__ import annotations

import argparse
import datetime
import json
import unicodedata
from collections.abc import Iterable, Mapping
from pathlib import Path

from autoscanner.text import VOWELS

#: The works whose evidence is left out of a corpus table, so that it can be measured against them.
EXCLUDED: frozenset[tuple[str, str]] = frozenset({('Vergil', 'Aeneid')})


def letters(text: str) -> str:
    """Return the letters of a printed word or syllable, lowercased and without macra.

    Args:
        text: The word or syllable as the corpus prints it.

    Returns:
        The plain letters, with punctuation, case and macra set aside.
    """
    flat = unicodedata.normalize('NFD', text.lower())
    return ''.join(char for char in flat if char.isalpha() and not unicodedata.combining(char))


def folded(text: str) -> str:
    """Return a word's letters with `v` folded to `u` and `j` to `i`.

    Args:
        text: The word as printed.

    Returns:
        Its letters, normalised, without macra, and in the spelling the lexicon keys by.
    """
    return ''.join({'v': 'u', 'j': 'i'}.get(char, char) for char in letters(text))


def letters_and_consonants(text: str) -> tuple[str, list[bool]]:
    """Return a word's folded letters and which of them were printed as consonants.

    The corpus writes `v` for the consonant and `u` for the vowel, and folding the two together
    loses that: `vita` reaches a pair table as `uita`, whose `u` is not a vowel at all. The flags
    say which letters stood for a consonant, so a pair count can leave them out.

    Args:
        text: The word as printed.

    Returns:
        Its folded letters and one flag per letter, true where it was printed `v` or `j`.
    """
    out: list[str] = []
    consonants: list[bool] = []
    for char in unicodedata.normalize('NFD', text.lower()):
        if unicodedata.combining(char) or not char.isalpha():
            continue
        out.append({'v': 'u', 'j': 'i'}.get(char, char))
        consonants.append(char in 'vj')
    return ''.join(out), consonants


def coda_of(letters: str) -> str:
    """Return the consonants that close a syllable.

    Args:
        letters: One syllable, as normalised letters.

    Returns:
        Its trailing consonants, which are the letters after its last vowel.
    """
    index = len(letters)
    while index and letters[index - 1] not in VOWELS:
        index -= 1
    return letters[index:]


def onset_of(letters: str) -> str:
    """Return the consonants that open a syllable.

    Args:
        letters: One syllable, as normalised letters.

    Returns:
        Its leading consonants, which are the letters before its first vowel.
    """
    index = 0
    while index < len(letters) and letters[index] not in VOWELS:
        index += 1
    return letters[:index]


def coda_count(text: str) -> int:
    """Return how many consonants end a syllable.

    Args:
        text: The syllable as the corpus prints it.

    Returns:
        The length of the run of consonants that closes it.
    """
    return len(coda_of(letters(text)))


def onset_count(text: str) -> int:
    """Return how many consonants begin a syllable.

    Args:
        text: The syllable as the corpus prints it.

    Returns:
        The length of the run of consonants that opens it.
    """
    return len(onset_of(letters(text)))


def base_parser(description: str, out: Path) -> argparse.ArgumentParser:
    """Return the command line every table builder shares.

    Args:
        description: What the miner measures, printed in ``--help``.
        out: Where the table goes unless the caller names another directory.

    Returns:
        A parser with ``--artefact`` and ``--out`` already set, ready for the miner's own options.
    """
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument('--artefact', type=Path, default=Path('artefacts/gold'))
    parser.add_argument('--out', type=Path, default=out)
    return parser


def write(
    out: Path,
    name: str,
    rows: Iterable[Mapping[str, object]],
    *,
    generator: str,
    schema: int = 1,
    **counts: object,
) -> dict[str, object]:
    """Write one table in JSONL and its manifest, and return the manifest.

    Args:
        out: The directory to write to.
        name: The table's file name.
        rows: The records, in the order they are to be written.
        generator: The script that produced the table, named in the manifest.
        schema: The table's schema version.
        counts: What the table holds, recorded beside it.

    Returns:
        The manifest, as written.
    """
    out.mkdir(parents=True, exist_ok=True)
    text = ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows)
    (out / name).write_text(text, encoding='utf-8')
    manifest: dict[str, object] = {
        'generator': generator,
        'schema': schema,
        'written': datetime.datetime.now(tz=datetime.UTC).isoformat(timespec='seconds'),
        'artefact': {'name': name, 'bytes': len(text.encode('utf-8'))},
        **counts,
    }
    (out / 'manifest.json').write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf-8'
    )
    return manifest
