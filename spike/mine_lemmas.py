r"""Mine each form's lemma and part of speech from the cached LatinPipe parse.

The parse cache under `~/code/syntax-danger-paper/udpipe_cache` holds one CoNLL-U document per work
or book, with the lemma and universal part of speech on every token. This miner counts those per
folded form and writes one JSONL row per form:

    {"key": "collis", "lemmas": [["collis", "noun", 50]], "tokens": 50}

The split requests (`.quesplit` files) are skipped so a poem that was parsed both ways is counted
once. The table is a statement about the corpus rather than a held-out sample and is read by
`spike/lemma_shares.py`; the manifest records the model headers as provenance.

    /Users/ben/venv/py314/bin/python spike/mine_lemmas.py --out artefacts/lemmas-corpus
"""

from __future__ import annotations

import argparse
import pickle
from collections import Counter, defaultdict
from pathlib import Path

import hints
import mining
from lemma_shares import pos_of

#: Where the cached parses live.
DEFAULT_CACHE = hints.CACHE

#: Where the mined table goes.
DEFAULT_OUT = Path('artefacts/lemmas-corpus')

#: The file the miner writes inside the output directory.
NAME = 'lemmas.jsonl'


def mine(cache: Path) -> tuple[dict[str, Counter[tuple[str, str]]], int, tuple[str, ...]]:
    """Count the lemma and part of speech the parse cache gives each form.

    Args:
        cache: The directory of pickled CoNLL-U documents.

    Returns:
        One counter per folded form of its ``(lemma, pos)`` counts, the total token count, and the
        sorted model header lines the cache states.
    """
    counts: dict[str, Counter[tuple[str, str]]] = defaultdict(Counter)
    headers: set[str] = set()
    total = 0
    for path in sorted(cache.glob('*.pkl')):
        if '.quesplit' in path.name:
            continue
        with path.open('rb') as handle:
            text = str(pickle.load(handle))
        for raw in text.splitlines():
            if raw.startswith('#'):
                if 'latinpipe_model' in raw:
                    headers.add(raw)
                continue
            columns = raw.split('\t')
            if len(columns) < 6 or not columns[0].isdigit():
                continue
            form, lemma, pos = columns[1], columns[2], columns[3]
            if form == '<EOL>' or pos in hints.NOT_WORDS:
                continue
            key = mining.folded(form)
            folded_lemma = mining.folded(lemma)
            if not key or not folded_lemma:
                continue
            counts[key][(folded_lemma, pos_of(pos))] += 1
            total += 1
    return counts, total, tuple(sorted(headers))


def write(
    counts: dict[str, Counter[tuple[str, str]]],
    total: int,
    headers: tuple[str, ...],
    cache: Path,
    out: Path,
) -> dict[str, object]:
    """Write the table and its manifest, and return the manifest.

    Args:
        counts: The counts per folded form.
        total: How many tokens were counted.
        headers: The model header lines found in the cache.
        cache: The cache directory the counts came from.
        out: The directory to write to.

    Returns:
        The manifest, as written.
    """
    rows: list[dict[str, object]] = []
    for key in sorted(counts):
        found = counts[key]
        rows.append(
            {
                'key': key,
                'lemmas': [[lemma, pos, count] for (lemma, pos), count in found.most_common()],
                'tokens': sum(found.values()),
            }
        )
    return mining.write(
        out,
        NAME,
        rows,
        generator='spike/mine_lemmas.py',
        keys=len(rows),
        tokens=total,
        cache=str(cache),
        tagger=list(headers),
    )


def main(argv: list[str] | None = None) -> int:
    """Mine the lemma-share table and write it.

    Args:
        argv: The command line, or None to read ``sys.argv``.

    Returns:
        The process exit status.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, default=DEFAULT_CACHE)
    parser.add_argument('--out', type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    counts, total, headers = mine(args.cache)
    manifest = write(counts, total, headers, args.cache, args.out)
    print(f"tokens {total}  forms {manifest['keys']}")
    print(f'artefact: {args.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
