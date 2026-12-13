"""Mine what the corpus does with a letter that stands for two consonants.

Allen (*Vox Latina*, 2nd edn, 2004, p. 45) states that `x` and `z` each stand for two consonants,
`cs` and `dz`, and the syllable rules count them as two wherever they fall. That is a claim about
how many sounds the letters are, and it settles quantity in two places. Inside a word the letter
must close the syllable before it, `gaz|za`, so the vowel before it is heavy. At a word break a
word-final short vowel stands before a letter that opens the next word, `nemorōsa Zacynthos`, and
whether the corpus weighs that syllable heavy is a separate question: the letter counts once in the
onset after the syllable, so position does not apply and the vowel's length decides.

Both are measured here, because `z` is rare enough to have been settled neither way. Two shapes are
written. A record whose `where` is `inside` says, for one letter, how many tokens put it in the coda
of the syllable before it and how many put it at the head of the syllable after it. A record whose
`where` is `break` says, for one onset, how many tokens weigh the word-final syllable before it
heavy against how many leave it light; every onset is recorded, so that `z` and `x` can be read
against the single consonants the language does not count twice.

    /Users/ben/venv/py314/bin/python spike/mine_doubles.py --artefact artefacts/gold \
        --out artefacts/doubles-corpus

The work is left out by name, so that the table is evidence about the corpus rather than a
restatement of the work being scanned. Its own instances are printed beside the table, since the
line that prompted the question is one of them.
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
import unicodedata
from collections import Counter
from itertools import pairwise
from pathlib import Path
from typing import TextIO

from autoscanner.quantity import Lexicon
from autoscanner.text import VOWELS

#: The letters Allen says stand for two consonants each.
DOUBLES = frozenset('xz')

#: The works whose evidence is left out, so that the table can be measured against them.
EXCLUDED: frozenset[tuple[str, str]] = frozenset({('Vergil', 'Aeneid')})

#: The longest onset a Latin word begins with, which is the most of it a break has to record.
LONGEST_ONSET = 3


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


def _onset(letters: str) -> str:
    """Return the consonants that open a word.

    Args:
        letters: The word's normalised letters.

    Returns:
        Its leading consonants, which are the letters before its first vowel, at most the length of
        the longest Latin onset.
    """
    index = 0
    while index < len(letters) and letters[index] not in VOWELS:
        index += 1
    return letters[:LONGEST_ONSET] if index > LONGEST_ONSET else letters[:index]


def _cuts(word: dict[str, object]) -> tuple[str, set[int]]:
    """Return a gold word's letters and the offsets at which its syllables begin.

    Args:
        word: The word as the gold artefact records it.

    Returns:
        The word's letters and the cut offsets, or the letters and no cuts when the division does
        not describe them.
    """
    letters = _fold(str(word['text']))
    syllables = word['syllables']
    assert isinstance(syllables, list)
    parts = [part for part in (_fold(str(syllable['text'])) for syllable in syllables) if part]
    if not parts or ''.join(parts) != letters:
        return letters, set()
    cuts = set()
    offset = 0
    for part in parts[:-1]:
        offset += len(part)
        cuts.add(offset)
    return letters, cuts


def _slots(letters: str) -> int:
    """Return how many vowel slots a form has, the `u` of `qu` excluded.

    Args:
        letters: The word's normalised letters.

    Returns:
        The number of vowels the lexicon states a length for.
    """
    return sum(
        1
        for index, char in enumerate(letters)
        if char in VOWELS and not (char == 'u' and index and letters[index - 1] == 'q')
    )


def _final_length(lexicon: Lexicon, letters: str) -> str:
    """Return the length the lexicon gives a word's last vowel.

    The weight of a break's final syllable is only evidence about the consonant that follows when
    the vowel itself is short: a long vowel weighs the syllable heavy whatever stands next to it.

    Args:
        lexicon: The lexicon whose readings state the lengths.
        letters: The word's normalised letters.

    Returns:
        ``short``, ``long``, ``mixed`` when the readings disagree, or ``unknown`` when no reading
        states a length for the word.
    """
    slots = _slots(letters)
    lengths = {
        str(reading.lengths[-1])
        for reading in lexicon.readings(letters)
        if len(reading.lengths) == slots
    }
    if not lengths:
        return 'unknown'
    if len(lengths) > 1:
        return 'mixed'
    return 'unknown' if 'unk' in lengths else lengths.pop()


def mine(
    artefact: Path,
    lexicon: Lexicon,
    excluded: frozenset[tuple[str, str]] = EXCLUDED,
) -> tuple[Counter, Counter]:
    """Return what the corpus does with a doubled letter inside a word and at a break.

    Args:
        artefact: The directory holding the gold artefact.
        lexicon: The lexicon whose readings state the final vowel's length.
        excluded: The works whose evidence is left out.

    Returns:
        One counter keyed by the letter and whether it closes the syllable before it, and one keyed
        by the onset of the word after a break, the weight the break left the syllable before it and
        the length the lexicon gives that syllable's vowel.
    """
    inside: Counter[tuple[str, bool]] = Counter()
    breaks: Counter[tuple[str, str, str]] = Counter()
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            poem = record['poem']
            if (poem['author'], poem['work']) in excluded:
                continue
            for segment in record['line']['segments']:
                for word in segment['words']:
                    letters, cuts = _cuts(word)
                    for index, char in enumerate(letters):
                        if char not in DOUBLES or not index or not cuts:
                            continue
                        closes = index + 1 in cuts
                        if closes or index in cuts:
                            inside[(char, closes)] += 1
                for left, right in pairwise(segment['words']):
                    syllables = left['syllables']
                    assert isinstance(syllables, list)
                    if not syllables:
                        continue
                    weight = str(syllables[-1]['weight'])
                    if weight not in ('long', 'short'):
                        continue
                    letters = _fold(str(left['text']))
                    if not letters or letters[-1] not in VOWELS:
                        continue
                    onset = _onset(_fold(str(right['text'])))
                    if onset:
                        breaks[(onset, weight, _final_length(lexicon, letters))] += 1
    return inside, breaks


def write(inside: Counter, breaks: Counter, out: Path) -> dict[str, object]:
    """Write the table and its manifest.

    Args:
        inside: The counts of each doubled letter's place in the syllable.
        breaks: The counts of each onset's effect on the syllable before it.
        out: The directory to write to.

    Returns:
        The manifest, as written.
    """
    out.mkdir(parents=True, exist_ok=True)
    path = out / 'doubles.jsonl'
    rows = []
    for letter in sorted(DOUBLES):
        closes, heads = inside[(letter, True)], inside[(letter, False)]
        if not closes and not heads:
            continue
        rows.append(
            {
                'letters': letter,
                'where': 'inside',
                'tokens': closes + heads,
                'closes': closes,
                'heads': heads,
                'source': 'the corpus outside Vergil/Aeneid, every word it divides',
            }
        )
    heavy_of: Counter[tuple[str, str]] = Counter()
    light_of: Counter[tuple[str, str]] = Counter()
    for (onset, weight, length), count in breaks.items():
        (heavy_of if weight == 'long' else light_of)[(onset, length)] += count
    for onset, length in sorted(set(heavy_of) | set(light_of)):
        heavy, light = heavy_of[(onset, length)], light_of[(onset, length)]
        rows.append(
            {
                'letters': onset,
                'where': 'break',
                'tokens': heavy + light,
                'heavy': heavy,
                'light': light,
                'length': length,
                'source': 'the corpus outside Vergil/Aeneid, every word break it weights',
            }
        )
    text = ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows)
    path.write_text(text, encoding='utf-8')
    manifest = {
        'generator': 'spike/mine_doubles.py',
        'schema': 1,
        'written': datetime.datetime.now(tz=datetime.UTC).isoformat(timespec='seconds'),
        'artefact': {
            'name': 'doubles.jsonl',
            'bytes': len(text.encode('utf-8')),
        },
        'records': len(rows),
        'letters': sorted(DOUBLES),
        'tokens': sum(inside.values()) + sum(breaks.values()),
    }
    (out / 'manifest.json').write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf-8'
    )
    return manifest


def _report(inside: Counter, breaks: Counter, stream: TextIO) -> None:
    """Print what the table holds, doubled letters first and then every onset.

    Args:
        inside: The counts of each doubled letter's place in the syllable.
        breaks: The counts of each onset's effect on the syllable before it.
        stream: Where the report goes.
    """
    print('inside a word', file=stream)
    for letter in sorted(DOUBLES):
        closes, heads = inside[(letter, True)], inside[(letter, False)]
        tokens = closes + heads
        share = closes / tokens if tokens else 0.0
        print(
            f'  {letter}  closes {closes:5d}  heads {heads:5d}  of {tokens:5d}  {share:8.2%}',
            file=stream,
        )
    print('at a word break, by the onset that follows', file=stream)
    totals: dict[tuple[str, str], int] = {}
    for (onset, weight, _), count in breaks.items():
        totals[(onset, weight)] = totals.get((onset, weight), 0) + count
    for onset in sorted({onset for onset, _ in totals}):
        heavy, light = totals.get((onset, 'long'), 0), totals.get((onset, 'short'), 0)
        tokens = heavy + light
        share = heavy / tokens if tokens else 0.0
        print(
            f'  {onset:<4} heavy {heavy:5d}  light {light:5d}  of {tokens:5d}  {share:8.2%}',
            file=stream,
        )
    print('before a doubled letter, by the length the lexicon gives the final vowel', file=stream)
    for letter in sorted(DOUBLES):
        for length in sorted({length for onset, _, length in breaks if onset[:1] == letter}):
            heavy = breaks.get((letter, 'long', length), 0)
            light = breaks.get((letter, 'short', length), 0)
            tokens = heavy + light
            share = heavy / tokens if tokens else 0.0
            print(
                f'  {letter} {length:<8} heavy {heavy:5d}  light {light:5d}  of {tokens:5d}'
                f'  {share:8.2%}',
                file=stream,
            )


def main(argv: list[str] | None = None) -> int:
    """Mine the table and print what it holds.

    Args:
        argv: The arguments to parse, defaulting to the process arguments.

    Returns:
        The process exit status.
    """
    parser = argparse.ArgumentParser(
        description='Record what the corpus does with a letter that stands for two consonants.'
    )
    parser.add_argument('--artefact', type=Path, default=Path('artefacts/gold'))
    parser.add_argument(
        '--lexicon',
        type=Path,
        default=Path('/tmp/autoscan-lexicon-full'),
        help='the lexicon artefact, whose readings state the final vowel length',
    )
    parser.add_argument('--out', type=Path, default=Path('artefacts/doubles-corpus'))
    args = parser.parse_args(argv)

    lexicon = Lexicon.load(args.lexicon / 'lexicon.jsonl')

    inside, breaks = mine(args.artefact, lexicon)
    manifest = write(inside, breaks, args.out)
    _report(inside, breaks, sys.stdout)
    print(f'records={manifest["records"]} tokens={manifest["tokens"]}')
    print(f'artefact: {args.out}')

    every_inside, every_breaks = mine(args.artefact, lexicon, frozenset())
    print('the Aeneid itself, left out of the table and printed here')
    _report(every_inside - inside, every_breaks - breaks, sys.stdout)
    return 0


if __name__ == '__main__':
    sys.exit(main())
