"""Count, for every vowel slot of every form, what the corpus says its length is.

A syllable's weight is its vowel's length, or position, or both, so only the occurrences where
position cannot be doing the work say anything about length: a syllable with no coda, followed by a
single consonant rather than a cluster, is heavy only if its vowel is long. `x` stands for `k` in
the coda and `s` in the onset of the next syllable, so a syllable before `x` is heavy by position
whatever its vowel: it is never clean. Medial `z` is pronounced double (Allen pp. 45-46), so a
syllable before a medial `z` is heavy by position too; a word-initial `z` is a single consonant and
does not exclude a word-final syllable. This miner keeps the clean occurrences, counts them per
form and per vowel slot of that form, and so records what a word's own quantity is without needing
to know which lemma any given token belongs to. A syllable with more than one written vowel letter
is left out, because its weight does not state either letter's length.

The table is evidence about the language, and it is read as a price: a reading that contradicts a
form's near-unanimous record pays, and one that agrees pays nothing.

Run it from the repository root with the project interpreter:

    /Users/ben/venv/py314/bin/python spike/mine_quantities.py
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

import mining

from autoscanner.text import VOWELS


def _vowel_places(letters: str) -> list[int]:
    """Return the vowel-letter positions in *letters*, excluding the `u` of `qu`."""
    return [
        index
        for index, char in enumerate(letters)
        if char in VOWELS and not (char == 'u' and index and letters[index - 1] == 'q')
    ]


def _vowel_positions(text: str) -> list[int]:
    """Return the printed vowel-letter positions in *text*, excluding the `u` of `qu`."""
    return _vowel_places(mining.letters(text))


def _folded_vowels(text: str) -> list[int]:
    """Return the vowel-slot positions in folded *text*, including printed `v` and `j` slots."""
    return _vowel_places(mining.folded(text))


def _slot_of(word: dict[str, object], index: int) -> int | None:
    """Return the vowel slot of one syllable, or None when its nucleus is not a single vowel.

    The slot counts every written vowel letter of the normalised form, including printed `v` and
    `j`, because a reading states one length for each of those slots. A diphthong or another
    multi-vowel nucleus has no single slot to price and returns None.

    Args:
        word: The gold word record.
        index: Which syllable of the word.

    Returns:
        The zero-based vowel-slot ordinal, or None when the syllable has zero or several vowels.
    """
    syllables = word['syllables']
    syllable = syllables[index]
    places = _vowel_positions(str(syllable['text']))
    if len(places) != 1:
        return None
    prior = sum(len(_folded_vowels(str(part['text']))) for part in syllables[:index])
    folded_places = _folded_vowels(str(syllable['text']))
    return prior + sum(position < places[0] for position in folded_places)



def _onset_count(text: str, *, word_initial: bool = False) -> int:
    """Return the consonants that begin a syllable.

    `x` stands for `k` in the coda of the syllable before and `s` in the onset of the next, and
    medial `z` is pronounced double (Allen pp. 45-46), so a syllable followed by either inside a
    word is heavy by position even where gold divides the letter into the next syllable. A
    word-initial `z` is a single consonant and does not exclude the syllable before it across the
    word break; the word break keeps the written onset count it had before.

    Args:
        text: The syllable as the corpus prints it.
        word_initial: Whether the syllable begins the next word rather than the same word.

    Returns:
        The number of consonants that open it, with `x` and medial `z` counting as two.
    """
    onset = mining.onset_of(mining.letters(text))
    if word_initial:
        return sum(1 for char in onset)
    return sum(2 if char in 'xz' else 1 for char in onset)


def mine(artefact: Path, exclude: tuple[str, str] | None) -> tuple[collections.Counter, int]:
    """Count each syllable's clean occurrences by weight.

    An occurrence is clean when the syllable has no coda and what follows it is a single consonant
    other than `x` or a medial `z`, or a vowel, so that its weight is its vowel's length rather
    than its position in the word.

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
                form = mining.folded(word['text'])
                if not form:
                    continue
                following = words[index + 1]['syllables'] if index + 1 < len(words) else []
                for ordinal, syllable in enumerate(word['syllables']):
                    weight = syllable['weight']
                    if weight not in ('long', 'short'):
                        continue
                    if mining.coda_count(syllable['text']):
                        continue
                    if ordinal + 1 < len(word['syllables']):
                        after = _onset_count(word['syllables'][ordinal + 1]['text'])
                    elif following:
                        after = _onset_count(following[0]['text'], word_initial=True)
                    else:
                        continue
                    if after > 1:
                        continue
                    slot = _slot_of(word, ordinal)
                    if slot is None:
                        continue
                    counts[(form, slot, weight)] += 1
                    tokens += 1
    return counts, tokens


def write(counts: collections.Counter, tokens: int, out: Path) -> dict[str, object]:
    """Write the table and its manifest.

    Args:
        counts: The counts per form, vowel-slot ordinal and weight.
        tokens: How many occurrences contributed.
        out: The directory to write to.

    Returns:
        The manifest, as written.
    """
    rows = []
    for form, ordinal in sorted({(form, ordinal) for form, ordinal, _weight in counts}):
        rows.append(
            {
                'form': form,
                'ordinal': ordinal,
                'light': counts[(form, ordinal, 'short')],
                'heavy': counts[(form, ordinal, 'long')],
                'source': (
                    'every corpus line, where the coda is empty and one consonant other than x or '
                    'a medial z follows'
                ),
            }
        )
    return mining.write(
        out,
        'quantities.jsonl',
        rows,
        schema=2,
        generator='spike/mine_quantities.py',
        slots=len(rows),
        tokens=tokens,
    )


def main(argv: list[str] | None = None) -> int:
    """Mine the table and write it.

    Args:
        argv: The command line, or None to read ``sys.argv``.

    Returns:
        The process exit status.
    """
    parser = mining.base_parser(__doc__, out=Path('artefacts/quantities-corpus'))
    parser.add_argument('--exclude-author', default=None)
    parser.add_argument('--exclude-work', default=None)
    args = parser.parse_args(argv)

    exclude = (
        (args.exclude_author, args.exclude_work)
        if args.exclude_author and args.exclude_work
        else None
    )
    counts, tokens = mine(args.artefact, exclude)
    manifest = write(counts, tokens, args.out)
    print(f'slots={manifest["slots"]} tokens={manifest["tokens"]}')
    print(f'artefact: {args.out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
