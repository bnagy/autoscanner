"""Count, for every syllable of every form, what the corpus says its vowel's length is.

A syllable's weight is its vowel's length, or position, or both, so only the occurrences where
position cannot be doing the work say anything about length: a syllable with no coda, followed by a
single consonant rather than a cluster, is heavy only if its vowel is long. This miner keeps those
occurrences, counts them per form and per syllable of that form, and so records what a word's own
quantity is without needing to know which lemma any given token belongs to.

The table is evidence about the language, and it is read as a price: a reading that contradicts a
form's near-unanimous record pays, and one that agrees pays nothing.

Run it from the repository root with the project interpreter:

    /Users/ben/venv/py314/bin/python spike/mine_quantities.py
"""

from __future__ import annotations

import argparse
import collections
import datetime
import json
import sys
import unicodedata
from pathlib import Path

#: The vowel letters, without macra.
VOWELS = frozenset('aeiouy')


def letters(text: str) -> str:
    """Return the letters of a printed word or syllable.

    Args:
        text: The text as the corpus prints it.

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


def onset(text: str) -> int:
    """Return how many consonants begin a syllable.

    Args:
        text: The syllable as the corpus prints it.

    Returns:
        The length of the run of consonants that opens it.
    """
    count = 0
    for char in letters(text):
        if char in VOWELS:
            break
        count += 1
    return count



def mine(artefact: Path, exclude: tuple[str, str] | None) -> tuple[collections.Counter, int]:
    """Count each syllable's clean occurrences by weight.

    An occurrence is clean when the syllable has no coda and what follows it is a single consonant
    or a vowel, so that its weight is its vowel's length rather than its position in the word.

    Args:
        artefact: The directory holding ``gold.jsonl``.
        exclude: An author and work to leave out, or None.

    Returns:
        The counts, keyed by form, syllable ordinal and weight, and how many occurrences
        contributed.
    """
    counts: collections.Counter = collections.Counter()
    tokens = 0
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            poem = record['poem']
            if exclude is not None and (poem.get('author'), poem.get('work')) == exclude:
                continue
            words = [word for segment in record['line']['segments'] for word in segment['words']]
            for index, word in enumerate(words):
                form = letters(word['text'])
                if not form:
                    continue
                following = words[index + 1]['syllables'] if index + 1 < len(words) else []
                for ordinal, syllable in enumerate(word['syllables']):
                    weight = syllable['weight']
                    if weight not in ('long', 'short'):
                        continue
                    if coda(syllable['text']):
                        continue
                    if ordinal + 1 < len(word['syllables']):
                        after = onset(word['syllables'][ordinal + 1]['text'])
                    elif following:
                        after = onset(following[0]['text'])
                    else:
                        continue
                    if after > 1:
                        continue
                    counts[(form, ordinal, weight)] += 1
                    tokens += 1
    return counts, tokens


def write(counts: collections.Counter, tokens: int, out: Path) -> dict[str, object]:
    """Write the table and its manifest.

    Args:
        counts: The counts per form, syllable ordinal and weight.
        tokens: How many occurrences contributed.
        out: The directory to write to.

    Returns:
        The manifest, as written.
    """
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for form, ordinal in sorted({(form, ordinal) for form, ordinal, _weight in counts}):
        rows.append(
            {
                'form': form,
                'ordinal': ordinal,
                'light': counts[(form, ordinal, 'short')],
                'heavy': counts[(form, ordinal, 'long')],
                'source': 'every corpus line, where the coda is empty and one consonant follows',
            }
        )
    text = ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows)
    (out / 'quantities.jsonl').write_text(text, encoding='utf-8')
    manifest: dict[str, object] = {
        'generator': 'spike/mine_quantities.py',
        'schema': 1,
        'written': datetime.datetime.now(tz=datetime.UTC).isoformat(timespec='seconds'),
        'artefact': {'name': 'quantities.jsonl', 'bytes': len(text.encode('utf-8'))},
        'syllables': len(rows),
        'tokens': tokens,
    }
    (out / 'manifest.json').write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf-8'
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    """Mine the table and write it.

    Args:
        argv: The command line, or None to read ``sys.argv``.

    Returns:
        The process exit status.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artefact', type=Path, default=Path('artefacts/gold'))
    parser.add_argument('--exclude-author', default=None)
    parser.add_argument('--exclude-work', default=None)
    parser.add_argument('--out', type=Path, default=Path('artefacts/quantities-corpus'))
    args = parser.parse_args(argv)

    exclude = (
        (args.exclude_author, args.exclude_work)
        if args.exclude_author and args.exclude_work
        else None
    )
    counts, tokens = mine(args.artefact, exclude)
    manifest = write(counts, tokens, args.out)
    print(f'syllables={manifest["syllables"]} tokens={manifest["tokens"]}')
    print(f'artefact: {args.out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
