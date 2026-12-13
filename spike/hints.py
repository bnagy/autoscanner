r"""Read the cached UDPipe responses for a work, one line at a time.

The parse was run sentence by sentence and cached as CoNLL-U, and a sentence may hold several of the
corpus's lines: the service was told where they end and writes ``<EOL>`` where they do, so the file
holds both the words and the boundaries this scanner is scored on. Each token carries a lemma, a
universal part of speech and a feature bundle, which is what makes the parse worth reading: `Case`
and `InflClass` are what a dictionary cannot tell us about a word in front of us.

Nothing here decides anything. It reports what the tagger said, with the line it said it on.
"""

from __future__ import annotations

import pickle
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from autoscanner.model import Line

#: Where the cached responses live by default. One file per work or poem, named for it.
CACHE = Path('/Users/ben/code/syntax-danger-paper/udpipe_cache')

#: Tokens that are not words: the boundary marker the service was asked for, and punctuation.
NOT_WORDS = frozenset({'PUNCT', 'X', 'SYM'})


@dataclass(frozen=True, slots=True)
class Token:
    """One word of a parsed line, as the tagger read it."""

    form: str
    lemma: str
    pos: str
    feats: dict[str, str]

    @property
    def key(self) -> str:
        """Return the letters the lexicon keys readings by.

        Returns:
            The form's letters, lowercased and without macra or punctuation.
        """
        return letters(self.form)

    def feature(self, name: str) -> str:
        """Return one named feature, or an empty string where the tagger states none.

        Args:
            name: The feature, as CoNLL-U names it, such as ``Case``.

        Returns:
            Its value, or ''.
        """
        return self.feats.get(name, '')


def letters(text: str) -> str:
    """Return a word's letters, without case, macra or punctuation.

    Args:
        text: The word as printed.

    Returns:
        The letters the lexicon keys readings by.
    """
    flat = unicodedata.normalize('NFD', text.lower())
    return ''.join(char for char in flat if char.isalpha() and not unicodedata.combining(char))


def feats_of(field: str) -> dict[str, str]:
    """Return a CoNLL-U feature bundle as a mapping.

    Args:
        field: The bundle, as ``Case=Abl|Number=Sing``.

    Returns:
        The features, empty where the field states none.
    """
    if field in ('_', ''):
        return {}
    out = {}
    for part in field.split('|'):
        name, _, value = part.partition('=')
        if name and value:
            out[name] = value
    return out


def lines_of(text: str) -> Iterator[list[Token]]:
    """Return each line of a cached response as its words.

    Args:
        text: The CoNLL-U document.

    Yields:
        One list of tokens per line the service was told to mark.
    """
    current: list[Token] = []
    for raw in text.splitlines():
        if not raw or raw.startswith('#'):
            continue
        columns = raw.split('\t')
        if len(columns) < 6 or not columns[0].isdigit():
            continue
        form, lemma, pos = columns[1], columns[2], columns[3]
        if form == '<EOL>':
            if current:
                yield current
            current = []
            continue
        if pos in NOT_WORDS:
            continue
        current.append(Token(form=form, lemma=lemma, pos=pos, feats=feats_of(columns[5])))
    if current:
        yield current


def load(path: Path) -> str:
    """Return the CoNLL-U document a cache file holds.

    Args:
        path: The cache file.

    Returns:
        The document, as the service wrote it.
    """
    with path.open('rb') as handle:
        return str(pickle.load(handle))


def files_for(work: str, cache: Path = CACHE) -> list[Path]:
    """Return the cache files that hold one work, in poem order.

    The service caches under a slug of the work's name and hashes the request, so a poem has two
    files where it was run with the enclitic split and without. The unsplit one is taken, since the
    split one inserts token boundaries this reader would have to undo.

    Args:
        work: The work's slug, such as ``horace_epodes_1``.
        cache: The directory holding the cached responses.

    Returns:
        One file per poem, in the order the slump of digits in the name gives.
    """
    found: dict[str, Path] = {}
    for path in cache.glob(f'{work.split("_")[0]}_*.pkl'):
        name = path.name
        if '.quesplit' in name:
            continue
        stem = name.rsplit('_', 1)[0]
        found[stem] = path
    return [found[stem] for stem in sorted(found)]


def book_lines(cache: Path, author: str, work: str) -> dict[str, list[list[Token]]]:
    """Return each book's parsed lines, keyed by the number the corpus gives the book.

    Args:
        cache: The directory holding the cached responses.
        author: The author's slug in those names, such as ``horace``.
        work: The work's slug, such as ``epodes``.

    Returns:
        One entry per book the cache holds, each a list of the lines of tokens in it.
    """
    out: dict[str, list[list[Token]]] = {}
    for path in cache.glob(f'{author}_{work}_*_sentences_*.pkl'):
        stem = path.name.split('_sentences')[0]
        tail = stem.rsplit('_', 1)[-1]
        if tail.isdigit():
            out[tail] = list(lines_of(load(path)))
    return out


def key_of(token: Token) -> tuple[str, ...]:
    """Return the parts of a token's parse a length table is keyed by.

    Args:
        token: The token as the tagger read it.

    Returns:
        The part of speech, then the named features the table uses, in a fixed order.
    """
    class_ = token.feature('InflClass[nominal]') or token.feature('InflClass')
    return (
        token.pos,
        token.feature('Case'),
        token.feature('Number'),
        token.feature('Gender'),
        class_,
        token.feature('Degree'),
    )


def book_of(poem: dict[str, object]) -> str:
    """Return the number the parse files a line's book under.

    A work whose poems are its subworks carries the number there, as the Aeneid's twelve books do,
    and a work that is one poem carries it in the poem's own number, as the Epodes' seventeen do.
    The parse caches one file per book either way, named for that number.

    Args:
        poem: The record's ``poem`` field.

    Returns:
        The book's number, as a string.
    """
    label = str(poem.get('subwork') or poem.get('work') or '')
    words = label.split()
    tail = words[-1] if words else ''
    if tail == str(poem.get('work') or ''):
        return str(poem.get('number') or '1')
    return tail


def corpus_lines(artefact: Path, author: str, work: str) -> list[tuple[str, Line]]:
    """Return a work's lines with the book the parse files each under.

    Args:
        artefact: The directory holding ``gold.jsonl``.
        author: The author, as the corpus names them.
        work: The work, as the corpus names them.

    Returns:
        The book and the line, in the order the corpus holds them.
    """
    import json

    out: list[tuple[str, Line]] = []
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            poem = record['poem']
            if (poem.get('author'), poem.get('work')) != (author, work):
                continue
            out.append((book_of(poem), Line.from_dict(record['line'])))
    return out


def hints_by_line(
    cache: Path, artefact: Path, author: str, work: str
) -> list[dict[str, tuple[str, tuple[str, ...]]]]:
    """Return, for each corpus line, what the tagger said about each of its words.

    Args:
        cache: The directory holding the cached responses.
        artefact: The directory holding ``gold.jsonl``.
        author: The author, as the corpus names them.
        work: The work, as the corpus names them.

    Returns:
        One mapping per line of the work, in corpus order, from a word's letters to its lemma and
        the features a length table uses.
    """
    import difflib

    lines = corpus_lines(artefact, author, work)
    parsed = book_lines(cache, author.lower(), work.lower())
    seen: dict[str, int] = {}
    out: list[dict[str, tuple[str, tuple[str, ...]]]] = []
    for book, line in lines:
        index = seen.get(book, 0)
        seen[book] = index + 1
        book_lines_ = parsed.get(book) or []
        if index >= len(book_lines_):
            out.append({})
            continue
        tokens = book_lines_[index]
        mine = [letters(word.text) for word in line.words]
        matcher = difflib.SequenceMatcher(a=mine, b=[token.key for token in tokens], autojunk=False)
        found: dict[str, tuple[str, tuple[str, ...]]] = {}
        for block in matcher.get_matching_blocks():
            for offset in range(block.size):
                token = tokens[block.b + offset]
                found[mine[block.a + offset]] = (letters(token.lemma), key_of(token))
        out.append(found)
    return out
