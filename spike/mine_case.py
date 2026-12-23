r"""Mine what the parse says about the length of a word's last syllable.

The question is the one a dictionary cannot answer: a form's last vowel is long or short
according to its inflection, and `-a` is long in the ablative singular, short in the nominative
and short again in the neuter plural. The letters say nothing and the syntax says everything. A
tagger reads the syntax and states the case, number and gender, and those with the word's final
letter are what the corpus's own macra then settle.

So the key is what a tagger can state before the scansion is known -- part of speech, case,
number, gender, inflection class and the final letter -- and the value is what the corpus shows
for that key where position cannot be the reason a syllable is heavy. The table is mined from the
corpus, and a run names the works whose parses its cache holds; every work of the corpus belongs in
the table, because the statement is about the language and not about a held-out work.

    /Users/ben/venv/py314/bin/python spike/mine_case.py --out artefacts/case-aeneid
"""

from __future__ import annotations

import collections
import difflib
import json
from pathlib import Path

import hints
import mining
import scan_common as sa

from autoscanner.model import Line, Weight
from autoscanner.text import VOWELS

#: The features a key is made of, in the order they are joined.
KEYED: tuple[str, ...] = ('pos', 'Case', 'Number', 'Gender', 'InflClass', 'Degree')


def keys(features: dict[str, str]) -> tuple[str, ...]:
    """Return the parts of a token's parse that a key is made of.

    Args:
        features: The features one token carries.

    Returns:
        The named features' values, with the inflection class of the nominal system preferred, since
        that is the one a final vowel's length follows.
    """
    out = []
    for name in KEYED:
        value = features.get(name, '')
        if name == 'InflClass':
            value = features.get('InflClass[nominal]', value)
        out.append(value)
    return tuple(out)


def books(cache: Path, author: str, work: str) -> dict[str, list[list[hints.Token]]]:
    """Return each book's parsed lines, keyed by the number the corpus gives the book.

    Args:
        cache: The directory of cached responses.
        author: The author's slug in those names, such as ``horace``.
        work: The work's slug, such as ``epodes``.

    Returns:
        One entry per book the cache holds, each a list of lines of tokens.
    """
    out: dict[str, list[list[hints.Token]]] = {}
    for path in cache.glob(f'{author}_{work}_*_sentences_*.pkl'):
        stem = path.name.split('_sentences')[0]
        tail = stem.rsplit('_', 1)[-1]
        if not tail.isdigit():
            continue
        out[tail] = list(hints.lines_of(hints.load(path)))
    return out


def gold_lines(artefact: Path, author: str, work: str) -> list[tuple[str, int, Line]]:
    """Return a work's lines in corpus order, each with its book and its place in that book.

    A line's own ``index`` counts within its poem, which for the Aeneid means all twelve books
    together, so the place within the book is counted here as the lines go by.

    Args:
        artefact: The directory holding ``gold.jsonl``.
        author: The author, as the corpus names them.
        work: The work, as the corpus names them.

    Returns:
        The book, the line's ordinal within it, and the line, in the order the corpus holds them.
    """
    out: list[tuple[str, int, Line]] = []
    seen: collections.Counter[str] = collections.Counter()
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            poem = record['poem']
            if (poem.get('author'), poem.get('work')) != (author, work):
                continue
            book = sa.book_of(poem)
            out.append((book, seen[book], Line.from_dict(record['line'])))
            seen[book] += 1
    return out


def token_of(line: Line, tokens: list[hints.Token]) -> dict[int, hints.Token]:
    """Return the parse token each of a line's words corresponds to.

    Args:
        line: The corpus line.
        tokens: The parse's tokens for the same line.

    Returns:
        One token per word index, for the words the alignment reached.
    """
    mine = [hints.letters(word.text) for word in line.words]
    theirs = [token.key for token in tokens]
    matcher = difflib.SequenceMatcher(a=mine, b=theirs, autojunk=False)
    out: dict[int, hints.Token] = {}
    for block in matcher.get_matching_blocks():
        for offset in range(block.size):
            out[block.a + offset] = tokens[block.b + offset]
    return out


def clean_one(syllables: list[str], ordinal: int, following: str) -> bool:
    """Return whether one syllable's weight is its vowel's length rather than its position.

    A syllable is clean when it has no coda and a single consonant follows it, which is the filter
    the quantity record uses, applied here to every syllable of the word and not only the last.

    Args:
        syllables: The word's syllables as gold divides it.
        ordinal: Which syllable of it.
        following: The text of the syllable after the word, or ''.

    Returns:
        True when nothing can have closed the syllable.
    """
    text = hints.letters(syllables[ordinal])
    if not text or text[-1] not in VOWELS:
        return False
    after = syllables[ordinal + 1] if ordinal + 1 < len(syllables) else following
    if not after:
        return False
    return mining.onset_count(after) <= 1


def mine(
    artefact: Path, cache: Path, author: str, work: str
) -> tuple[collections.Counter, int, int]:
    """Count what the corpus shows for each key.

    Args:
        artefact: The directory holding ``gold.jsonl``.
        cache: The directory of cached parses.
        author: The author, as the corpus names them.
        work: The work, as the corpus names them.

    Returns:
        The counts per key and weight, how many occurrences contributed, and how many words the
        alignment reached.
    """
    counts: collections.Counter = collections.Counter()
    kept = 0
    reached = 0
    parsed = books(cache, author.lower().replace(' ', ''), work.lower().replace(' ', ''))
    for book, ordinal, line in gold_lines(artefact, author, work):
        lines = parsed.get(book)
        if not lines or ordinal >= len(lines):
            continue
        found = token_of(line, lines[ordinal])
        reached += len(found)
        for index, word in enumerate(line.words):
            token = found.get(index)
            if token is None or not word.syllables:
                continue
            texts = [syllable.text for syllable in word.syllables]
            following = (
                line.words[index + 1].syllables[0].text if index + 1 < len(line.words) else ''
            )
            features = {'pos': token.pos, **token.feats}
            last = len(word.syllables) - 1
            syllable = word.syllables[last]
            if syllable.weight not in (Weight.LONG, Weight.SHORT):
                continue
            if not clean_one(texts, last, following):
                continue
            vowel = next((char for char in hints.letters(texts[last]) if char in VOWELS), '')
            if not vowel:
                continue
            key = (*keys(features), vowel)
            counts[(*key, str(syllable.weight))] += 1
            kept += 1
    return counts, kept, reached


def write(counts: collections.Counter, kept: int, reached: int, out: Path) -> dict[str, object]:
    """Write the table and its manifest.

    Args:
        counts: The counts per key and weight.
        kept: How many occurrences contributed.
        reached: How many words the alignment reached.
        out: The directory to write to.

    Returns:
        The manifest, as written.
    """
    grouped: dict[tuple[str, ...], collections.Counter] = {}
    for key, value in counts.items():
        grouped.setdefault(key[:-1], collections.Counter())[key[-1]] = value
    rows = []
    for key in sorted(grouped):
        found = grouped[key]
        total = sum(found.values())
        best = 'long' if found['long'] >= found['short'] else 'short'
        rows.append(
            {
                'key': list(key),
                'length': best,
                'tokens': total,
                'share': round(found[best] / total, 6),
                'source': 'every work of the corpus, last syllables with no coda',
            }
        )
    return mining.write(
        out,
        'case.jsonl',
        rows,
        generator='spike/mine_case.py',
        keys=len(rows),
        occurrences=kept,
        words_aligned=reached,
    )


def main(argv: list[str] | None = None) -> int:
    """Mine the table and write it.

    Args:
        argv: The command line, or None to read ``sys.argv``.

    Returns:
        The process exit status.
    """
    parser = mining.base_parser(__doc__, out=Path('artefacts/case-aeneid'))
    parser.add_argument('--cache', type=Path, default=hints.CACHE)
    parser.add_argument('--author', default='Vergil')
    parser.add_argument('--work', default='Aeneid')
    args = parser.parse_args(argv)

    counts, kept, reached = mine(args.artefact, args.cache, args.author, args.work)
    manifest = write(counts, kept, reached, args.out)
    print(
        f'words aligned {reached}  clean final syllables {kept}  keys {manifest["keys"]}'
    )
    print(f'artefact: {args.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
