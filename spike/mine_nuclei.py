"""Mine what the corpus does with each pair of adjacent vowel letters.

Every adjacent pair of vowel letters in a word is either divided by a syllable boundary or stands
inside one syllable, and which of the two is a fact about the language that can be counted. The
table this writes records, for each pair and for each of the two positions that matter, how many
tokens put the two letters inside one syllable against how many put a boundary between them.

Position matters because the pairs behave differently at the end of a word: `io` stands inside one
syllable in twelve tokens of a hundred anywhere in the word, and in two of a hundred at the end,
where it is confined to the `-ior` comparative. A table that ignored position would price `Ioniō`
and `subiciō` alike.

    /Users/ben/venv/py314/bin/python spike/mine_nuclei.py --artefact /tmp/autoscan-gold2 \
        --out artefacts/nuclei-corpus

The work is left out by name, so that the table is evidence about the corpus rather than a
restatement of the work being scanned.
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
import unicodedata
from collections import Counter
from pathlib import Path

from autoscanner.text import VOWELS

#: The works whose evidence is left out, so that the table can be measured against them.
EXCLUDED: frozenset[tuple[str, str]] = frozenset({('Vergil', 'Aeneid')})


def _fold(text: str) -> str:
    """Return a word's letters, normalised and without macra.

    Args:
        text: The word as printed.

    Returns:
        Its letters, with `v` folded to `u`, `j` to `i` and every mark dropped.
    """
    text = unicodedata.normalize('NFD', text.lower())
    text = ''.join(char for char in text if not unicodedata.combining(char))
    return ''.join({'v': 'u', 'j': 'i'}.get(char, char) for char in text if char.isalpha())


def mine(artefact: Path) -> tuple[Counter, Counter]:
    """Return the pairs the corpus joins and the pairs it divides.

    Args:
        artefact: The directory holding the gold artefact.

    Returns:
        Two counters keyed by the pair and whether it ends its word.
    """
    joined: Counter[tuple[str, bool]] = Counter()
    divided: Counter[tuple[str, bool]] = Counter()
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            poem = record['poem']
            if (poem['author'], poem['work']) in EXCLUDED:
                continue
            for segment in record['line']['segments']:
                for word in segment['words']:
                    letters = _fold(word['text'])
                    parts = [part for part in (_fold(s['text']) for s in word['syllables']) if part]
                    if not parts or ''.join(parts) != letters or len(parts) < 2:
                        continue
                    cuts = set()
                    offset = 0
                    for part in parts[:-1]:
                        offset += len(part)
                        cuts.add(offset)
                    for index in range(len(letters) - 1):
                        pair = letters[index : index + 2]
                        if pair[0] not in VOWELS or pair[1] not in VOWELS:
                            continue
                        final = index + 2 == len(letters)
                        if index + 1 in cuts:
                            divided[(pair, final)] += 1
                        else:
                            joined[(pair, final)] += 1
    return joined, divided


def write(joined: Counter, divided: Counter, out: Path) -> dict[str, object]:
    """Write the table and its manifest.

    Args:
        joined: The tokens that put the pair inside one syllable.
        divided: The tokens that put a boundary between the letters.
        out: The directory to write to.

    Returns:
        The manifest, as written.
    """
    out.mkdir(parents=True, exist_ok=True)
    path = out / 'nuclei.jsonl'
    rows = []
    for key in sorted(set(joined) | set(divided)):
        pair, final = key
        tokens = joined[key] + divided[key]
        rows.append(
            {
                'letters': pair,
                'final': final,
                'tokens': tokens,
                'joined': joined[key],
                'source': 'the corpus outside Vergil/Aeneid, every line',
            }
        )
    text = ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows)
    path.write_text(text, encoding='utf-8')
    manifest = {
        'generator': 'spike/mine_nuclei.py',
        'schema': 1,
        'written': datetime.datetime.now(tz=datetime.UTC).isoformat(timespec='seconds'),
        'artefact': {
            'name': 'nuclei.jsonl',
            'bytes': len(text.encode('utf-8')),
        },
        'pairs': len(rows),
        'tokens': sum(row['tokens'] for row in rows),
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
        description='Record what the corpus does with each pair of adjacent vowel letters.'
    )
    parser.add_argument('--artefact', type=Path, default=Path('/tmp/autoscan-gold2'))
    parser.add_argument('--out', type=Path, default=Path('artefacts/nuclei-corpus'))
    args = parser.parse_args(argv)

    joined, divided = mine(args.artefact)
    manifest = write(joined, divided, args.out)
    print(f'pairs={manifest["pairs"]} tokens={manifest["tokens"]}')
    print(f'artefact: {args.out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
