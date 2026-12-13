"""Mine what the corpus does with each pair of adjacent vowel letters.

Every adjacent pair of vowel letters in a word is either divided by a syllable boundary or stands
inside one syllable, and which of the two is a fact about the language that can be counted. The
table this writes records, for each pair and for each of the two positions that matter, how many
tokens put the two letters inside one syllable against how many put a boundary between them.

Position matters because the pairs behave differently at the end of a word: `io` stands inside one
syllable in twelve tokens of a hundred anywhere in the word, and in two of a hundred at the end,
where it is confined to the `-ior` comparative. A table that ignored position would price `Ioniō`
and `subiciō` alike.

    /Users/ben/venv/py314/bin/python spike/mine_nuclei.py --artefact artefacts/gold \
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
    return _letters(text)[0]


def _letters(text: str) -> tuple[str, list[bool]]:
    """Return a word's letters and which of them were printed as consonants.

    The corpus writes `v` for the consonant and `u` for the vowel, and folding the two together
    loses that: `vita` reaches the pair table as `uita`, whose `u` is not a vowel at all. The
    second value marks the letters that stood for a consonant, so a pair count can leave them out.

    Args:
        text: The word as printed.

    Returns:
        Its letters, normalised and without macra, and one flag per letter, true where the letter
        was printed `v` or `j`.
    """
    letters: list[str] = []
    consonants: list[bool] = []
    for char in unicodedata.normalize('NFD', text.lower()):
        if unicodedata.combining(char) or not char.isalpha():
            continue
        letters.append({'v': 'u', 'j': 'i'}.get(char, char))
        consonants.append(char in 'vj')
    return ''.join(letters), consonants


def mine(artefact: Path) -> tuple[Counter, Counter, Counter, Counter]:
    """Return the pairs the corpus joins, the pairs it divides, and the weights it joins them with.

    A pair of vowel letters inside one syllable is either a diphthong or a vowel with a glide
    before it, and the syllable's weight says which: a diphthong is heavy and a glide leaves the
    vowel's own length. The weight is counted only for pairs whose first letter is a vowel, so the
    `u` of `qu` and `gu`, which is part of the onset, is left out of it.

    Args:
        artefact: The directory holding the gold artefact.

    Returns:
        Four counters keyed by the pair and its position: the tokens that join it, the tokens that
        divide it, the joined syllables the corpus weighs heavy, and those it weighs light.
    """
    joined: Counter[tuple[str, bool, bool, str]] = Counter()
    divided: Counter[tuple[str, bool, bool, str]] = Counter()
    heavy: Counter[tuple[str, bool, bool, str]] = Counter()
    light: Counter[tuple[str, bool, bool, str]] = Counter()
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            poem = record['poem']
            if (poem['author'], poem['work']) in EXCLUDED:
                continue
            for segment in record['line']['segments']:
                for word in segment['words']:
                    letters, consonants = _letters(word['text'])
                    parts = [part for part in (_fold(s['text']) for s in word['syllables']) if part]
                    if not parts or ''.join(parts) != letters:
                        continue
                    spans = []
                    offset = 0
                    for part in parts:
                        spans.append((offset, offset + len(part)))
                        offset += len(part)
                    cuts = {end for _, end in spans[:-1]}
                    for index in range(len(letters) - 1):
                        pair = letters[index : index + 2]
                        if pair[0] not in VOWELS or pair[1] not in VOWELS:
                            continue
                        final = index + 2 == len(letters)
                        initial = index == 0
                        after = letters[index + 2 : index + 3] if initial else ''
                        key = (pair, initial, final, after)
                        cut = index + 1 in cuts
                        if len(parts) >= 2:
                            # A word of one syllable offers no boundary to choose, so it is not
                            # evidence about dividing the pair and only its weight is counted.
                            if cut:
                                divided[key] += 1
                                continue
                            joined[key] += 1
                        elif cut:
                            continue
                        if consonants[index] or consonants[index + 1]:
                            # A letter printed `v` or `j` stands for a consonant, so the pair is
                            # not a vowel pair and its syllable's weight is evidence about a
                            # consonant rather than about a nucleus.
                            continue
                        if pair[0] == 'u' and index and letters[index - 1] in 'qg':
                            # The u of qu and gu is part of the onset, so the pair is not a
                            # vowel pair and its syllable's weight is evidence about a consonant.
                            continue
                        for number, (start, end) in enumerate(spans):
                            if start <= index and index + 1 < end:
                                weight = word['syllables'][number].get('weight', '')
                                if weight == 'long':
                                    heavy[key] += 1
                                elif weight == 'short':
                                    light[key] += 1
                                break
    return joined, divided, heavy, light


def write(
    joined: Counter, divided: Counter, heavy: Counter, light: Counter, out: Path
) -> dict[str, object]:
    """Write the table and its manifest.

    Args:
        joined: The tokens that put the pair inside one syllable.
        divided: The tokens that put a boundary between the letters.
        heavy: The joined syllables the corpus weighs heavy.
        light: The joined syllables the corpus weighs light.
        out: The directory to write to.

    Returns:
        The manifest, as written.
    """
    out.mkdir(parents=True, exist_ok=True)
    path = out / 'nuclei.jsonl'
    rows = []
    for key in sorted(set(joined) | set(divided)):
        pair, initial, final, after = key
        tokens = joined[key] + divided[key]
        rows.append(
            {
                'letters': pair,
                'initial': initial,
                'final': final,
                'after': after,
                'tokens': tokens,
                'joined': joined[key],
                'heavy': heavy[key],
                'light': light[key],
                'source': 'the corpus outside Vergil/Aeneid, every line',
            }
        )
    text = ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows)
    path.write_text(text, encoding='utf-8')
    manifest = {
        'generator': 'spike/mine_nuclei.py',
        'schema': 2,
        'written': datetime.datetime.now(tz=datetime.UTC).isoformat(timespec='seconds'),
        'artefact': {
            'name': 'nuclei.jsonl',
            'bytes': len(text.encode('utf-8')),
        },
        'pairs': len(rows),
        'tokens': sum(row['tokens'] for row in rows),
        'weighed': sum(row['heavy'] + row['light'] for row in rows),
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
    parser.add_argument('--artefact', type=Path, default=Path('artefacts/gold'))
    parser.add_argument('--out', type=Path, default=Path('artefacts/nuclei-corpus'))
    args = parser.parse_args(argv)

    joined, divided, heavy, light = mine(args.artefact)
    manifest = write(joined, divided, heavy, light, args.out)
    print(f'pairs={manifest["pairs"]} tokens={manifest["tokens"]} weighed={manifest["weighed"]}')
    print(f'artefact: {args.out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
