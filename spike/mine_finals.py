"""Mine what the corpus says about the quantity of each word's final syllable.

The corpus marks weight, and most final syllables stand where weight is decided by what follows: a
consonant-initial next word closes the syllable before it. This miner keeps only the occurrences
where position cannot be doing the work — the syllable's own coda is at most one consonant, and the
next word begins with a vowel or `h` — so the mark it reads is the vowel's own quantity rather than
the line's arrangement. It counts those occurrences per word form, and per ending for the words the
corpus rarely shows.

The table is evidence about the language, like `nuclei.jsonl` and `clusters.jsonl`, and it is not a
rule: a form with one observation says very little, which is what the counts are for.

Run it from the repository root with the project interpreter:

    /Users/ben/venv/py314/bin/python spike/mine_finals.py
"""

from __future__ import annotations

import argparse
import collections
import datetime
import itertools
import json
import sys
import unicodedata
from pathlib import Path

#: The vowel letters, without macra, which are stripped before a syllable is read.
VOWELS = frozenset('aeiouy')

#: A next word beginning with one of these supplies no consonant to the syllable before it.
OPENING = frozenset('aeiouyh')

#: Two letters of an ending, so that a form the corpus shows twice has something behind it.
ENDING = 2


def letters(text: str) -> str:
    """Return the letters of a printed word, lowercased and without macra.

    Args:
        text: The word or syllable as the corpus prints it.

    Returns:
        The plain letters, with punctuation, case and macra set aside.
    """
    flat = unicodedata.normalize('NFD', text.lower())
    return ''.join(char for char in flat if char.isalpha() and not unicodedata.combining(char))


def coda(text: str) -> int:
    """Return how many consonants end a syllable.

    Args:
        text: The syllable as the corpus prints it.

    Returns:
        The length of the run of consonants that closes it.
    """
    count = 0
    for char in reversed(letters(text)):
        if char in VOWELS:
            break
        count += 1
    return count


def vowels(text: str) -> int:
    """Return how many vowel letters a syllable's nucleus holds.

    Args:
        text: The syllable as the corpus prints it.

    Returns:
        The count, which is two or more for a diphthong or a pair read as one syllable.
    """
    return sum(1 for char in letters(text) if char in VOWELS)


def marked(text: str) -> bool:
    """Return whether a syllable carries a macron.

    Args:
        text: The syllable as the corpus prints it.

    Returns:
        True if any character is a vowel with a length mark composed into it.
    """
    return any(unicodedata.combining(char) for char in unicodedata.normalize('NFD', text))


def mine(artefact: Path) -> tuple[collections.Counter, collections.Counter, int]:
    """Count the final syllables the corpus marks where position cannot apply.

    Args:
        artefact: The directory holding ``gold.jsonl``.

    Returns:
        The counts per word form and per ending, and how many tokens contributed.
    """
    forms: collections.Counter = collections.Counter()
    endings: collections.Counter = collections.Counter()
    tokens = 0
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            words = [word for segment in record['line']['segments'] for word in segment['words']]
            for left, right in itertools.pairwise(words):
                if not left['syllables'] or not right['syllables']:
                    continue
                tail, head = left['syllables'][-1], right['syllables'][0]
                weight = tail['weight']
                if weight not in ('long', 'short'):
                    continue
                if marked(tail['text']) or coda(tail['text']) > 1 or vowels(tail['text']) > 1:
                    continue
                if letters(head['text'])[:1] not in OPENING:
                    continue
                form = letters(left['text'])
                if not form:
                    continue
                forms[(form, weight)] += 1
                endings[(form[-ENDING:], weight)] += 1
                tokens += 1
    return forms, endings, tokens


def write(
    forms: collections.Counter,
    endings: collections.Counter,
    tokens: int,
    out: Path,
) -> dict[str, object]:
    """Write the table and its manifest.

    Args:
        forms: The counts per word form and weight.
        endings: The counts per ending and weight.
        tokens: How many tokens the miner read.
        out: The directory to write to.

    Returns:
        The manifest, as written.
    """
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for kind, counts in (('form', forms), ('ending', endings)):
        for key in sorted({key for key, _weight in counts}):
            rows.append(
                {
                    'kind': kind,
                    'key': key,
                    'light': counts[(key, 'short')],
                    'heavy': counts[(key, 'long')],
                    'source': (
                        'every corpus line, where the next word opens and the coda is one at most'
                    ),
                }
            )
    text = ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows)
    (out / 'finals.jsonl').write_text(text, encoding='utf-8')
    manifest: dict[str, object] = {
        'generator': 'spike/mine_finals.py',
        'schema': 1,
        'written': datetime.datetime.now(tz=datetime.UTC).isoformat(timespec='seconds'),
        'artefact': {'name': 'finals.jsonl', 'bytes': len(text.encode('utf-8'))},
        'forms': len({key for key, _weight in forms}),
        'endings': len({key for key, _weight in endings}),
        'tokens': tokens,
    }
    (out / 'manifest.json').write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf-8'
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    """Mine the table and print what it holds.

    Args:
        argv: The arguments to parse, defaulting to the process arguments.

    Returns:
        The process exit status.
    """
    parser = argparse.ArgumentParser(
        description='Record the quantity of each final syllable where position cannot decide it.'
    )
    parser.add_argument('--artefact', type=Path, default=Path('artefacts/gold'))
    parser.add_argument('--out', type=Path, default=Path('artefacts/finals-corpus'))
    args = parser.parse_args(argv)

    forms, endings, tokens = mine(args.artefact)
    manifest = write(forms, endings, tokens, args.out)
    decided = 0
    for key in {key for key, _weight in forms}:
        total = forms[(key, 'short')] + forms[(key, 'long')]
        if total >= 5 and max(forms[(key, 'short')], forms[(key, 'long')]) / total >= 0.95:
            decided += 1
    print(
        f"tokens={manifest['tokens']} forms={manifest['forms']} endings={manifest['endings']} "
        f'decided={decided}'
    )
    print(f'artefact: {args.out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
