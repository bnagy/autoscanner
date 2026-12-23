"""Mine what the corpus says the role of an `i` or a `u` is, by where it stands.

The corpus spells a consonantal `i` or `u` as `j` or `v`, so the spelling states the role the
scanner has to recover once it folds the two letters together. This counts only the occurrences
where the division leaves the role open: a pair joined inside one heavy syllable, where the first
letter could be a consonant. A pair the division parts has a nucleus for its first letter, and a
joined pair in a light syllable cannot be a diphthong, so neither is evidence about the choice. The
counts are per letter and per position, at the head of a word and inside it.

It also counts the configuration the audit prices at a word boundary: a light syllable whose coda
holds one consonant, before a word the corpus prints with an opening `v` or `j`. The corpus makes
that syllable heavy almost every time, which is what the failed-lengthening charge rests on.

Run it from the repository root with the project interpreter:

    /Users/ben/venv/py314/bin/python spike/mine_roles.py
"""

from __future__ import annotations

import json
import unicodedata
from collections import Counter
from itertools import pairwise
from pathlib import Path

import mining

from autoscanner.text import VOWELS

#: The letters whose role the spelling states, keyed by the letter they fold to.
SPELLINGS: dict[str, str] = {'v': 'u', 'j': 'i', 'u': 'u', 'i': 'i'}


def spells(text: str) -> list[tuple[str, bool]]:
    """Return a word's letters, folded, and whether each was printed as a consonant.

    Args:
        text: The word as the corpus prints it.

    Returns:
        One entry per letter: the letter it folds to, and whether it was printed `v` or `j`.
    """
    out: list[tuple[str, bool]] = []
    for char in unicodedata.normalize('NFD', text.lower()):
        if unicodedata.combining(char) or not char.isalpha():
            continue
        out.append((SPELLINGS.get(char, char), char in 'vj'))
    return out


def coda(text: str) -> str:
    """Return the consonants that close a syllable, `h` excluded.

    Args:
        text: The syllable as the corpus prints it.

    Returns:
        Its trailing consonants, possibly empty.
    """
    spelt = mining.letters(text)
    tail = len(spelt)
    while tail and spelt[tail - 1] not in VOWELS and spelt[tail - 1] != 'h':
        tail -= 1
    return spelt[tail:]


def roles(artefact: Path) -> tuple[Counter, Counter]:
    """Count the role each `i` or `u` plays, by position, and the boundary configuration.

    Args:
        artefact: The directory holding ``gold.jsonl``.

    Returns:
        The role counts, keyed by letter, position and role, and the boundary counts, keyed by the
        syllable's weight where the configuration holds.
    """
    found: Counter[tuple[str, bool, bool]] = Counter()
    boundary: Counter[str] = Counter()
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            words = [word for segment in record['line']['segments'] for word in segment['words']]
            for word in words:
                sequence = spells(word['text'])
                parts = [mining.folded(str(syllable['text'])) for syllable in word['syllables']]
                if not parts or ''.join(parts) != ''.join(letter for letter, _ in sequence):
                    continue
                owner: list[int] = []
                for number, part in enumerate(parts):
                    owner.extend([number] * len(part))
                weights = [str(syllable['weight']) for syllable in word['syllables']]
                for index, (letter, consonant) in enumerate(sequence):
                    if letter not in 'iu' or index + 1 >= len(sequence):
                        continue
                    following, consonant_after = sequence[index + 1]
                    if following not in VOWELS or consonant_after:
                        continue
                    if letter == 'u' and index and sequence[index - 1][0] == 'q':
                        # The u of qu belongs to the q before it, so it is not a choice of roles.
                        continue
                    here, after = owner[index], owner[index + 1]
                    if here != after or weights[here] != 'long':
                        continue
                    if letter == 'u' and index and sequence[index - 1][0] == 'g':
                        # The u of gu is part of the onset whatever the spelling says.
                        consonant = True
                    found[(letter, index == 0, consonant)] += 1
            for left, right in pairwise(words):
                syllables = left['syllables']
                if not syllables or syllables[-1]['weight'] not in ('long', 'short'):
                    continue
                if len(coda(syllables[-1]['text'])) != 1:
                    continue
                head = spells(right['text'])
                if not head or not head[0][1] or head[0][0] not in 'iu':
                    continue
                boundary[str(syllables[-1]['weight'])] += 1
    return found, boundary


def write(found: Counter, boundary: Counter, out: Path) -> dict[str, object]:
    """Write the table and its manifest.

    Args:
        found: The role counts.
        boundary: The boundary counts.
        out: The directory to write to.

    Returns:
        The manifest, as written.
    """
    rows: list[dict[str, object]] = []
    for letter in ('i', 'u'):
        for initial in (True, False):
            rows.append(
                {
                    'kind': 'role',
                    'letter': letter,
                    'initial': initial,
                    'consonant': found[(letter, initial, True)],
                    'vowel': found[(letter, initial, False)],
                    'source': 'every corpus line, the spelling of each i and u',
                }
            )
    rows.append(
        {
            'kind': 'boundary',
            'letter': 'vj',
            'heavy': boundary['long'],
            'light': boundary['short'],
            'source': (
                'every corpus line, a light syllable closed by one consonant before a printed '
                'v or j'
            ),
        }
    )
    return mining.write(
        out,
        'roles.jsonl',
        rows,
        generator='spike/mine_roles.py',
        letters=len(rows) - 1,
        tokens=sum(found.values()) + sum(boundary.values()),
    )


def main(argv: list[str] | None = None) -> int:
    """Mine the table and print what it holds.

    Args:
        argv: The command line, or None to read ``sys.argv``.

    Returns:
        The process exit status.
    """
    parser = mining.base_parser(__doc__, out=Path('artefacts/roles-corpus'))
    args = parser.parse_args(argv)

    found, boundary = roles(args.artefact)
    manifest = write(found, boundary, args.out)
    for letter in ('i', 'u'):
        for initial in (True, False):
            consonant = found[(letter, initial, True)]
            vowel = found[(letter, initial, False)]
            print(f'{letter} initial={initial!s:<5} consonant={consonant} vowel={vowel}')
    print(f'boundary heavy={boundary["long"]} light={boundary["short"]}')
    print(f"artefact: {args.out} tokens={manifest['tokens']}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
