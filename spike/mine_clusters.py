"""Mine how the corpus shares each run of consonants between two syllables.

Every run of consonants between two nuclei is either wholly in the onset of the second syllable, or
wholly in the coda of the first, or shared between them, and which of the three is a fact about the
language that can be counted. The table this writes records, for each run and for each cut, how many
tokens the corpus puts that many consonants in the coda.

The key is the run as it stands between the nuclei, so a consonantal `u` or `i` is one of its
letters: `obruimur` offered as `obr|ui|mur` has the run `bru` between the `o` and the `i`, and
the cut that closes `br` is what gold does not use, which the table says and the decoder can price.

    /Users/ben/venv/py314/bin/python spike/mine_clusters.py --artefact /tmp/autoscan-gold2 \
        --out artefacts/clusters-corpus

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
from itertools import pairwise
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


def _coda(part: str) -> str:
    """Return the consonants that close a syllable.

    Args:
        part: One syllable, as normalised letters.

    Returns:
        Its trailing consonants, which are the letters after its last vowel.
    """
    index = len(part)
    while index and part[index - 1] not in VOWELS:
        index -= 1
    return part[index:]


def _onset(part: str) -> str:
    """Return the consonants that open a syllable.

    Args:
        part: One syllable, as normalised letters.

    Returns:
        Its leading consonants, which are the letters before its first vowel.
    """
    index = 0
    while index < len(part) and part[index] not in VOWELS:
        index += 1
    return part[:index]


def mine(artefact: Path) -> tuple[Counter, Counter]:
    """Return the runs the corpus shares, and how many consonants it puts in each coda.

    Args:
        artefact: The directory holding the gold artefact.

    Returns:
        One counter for each run's cuts and one for the tokens each run appears in, both keyed by
        the run and, for the first, by how many of its letters the coda takes.
    """
    totals: Counter[tuple[str, int]] = Counter()
    runs: Counter[str] = Counter()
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
                    for left, right in pairwise(parts):
                        coda, onset = _coda(left), _onset(right)
                        run = coda + onset
                        if not run:
                            continue
                        totals[(run, len(coda))] += 1
                        runs[run] += 1
    return totals, runs


def write(totals: Counter, runs: Counter, out: Path) -> dict[str, object]:
    """Write the table and its manifest.

    Args:
        totals: The counts of each run's cuts.
        runs: How many tokens each run appears in.
        out: The directory to write to.

    Returns:
        The manifest, as written.
    """
    out.mkdir(parents=True, exist_ok=True)
    path = out / 'clusters.jsonl'
    rows = []
    for key in sorted(totals):
        run, coda = key
        rows.append(
            {
                'letters': run,
                'coda': coda,
                'tokens': runs[run],
                'uses': totals[key],
                'source': 'the corpus outside Vergil/Aeneid, every line',
            }
        )
    text = ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows)
    path.write_text(text, encoding='utf-8')
    manifest = {
        'generator': 'spike/mine_clusters.py',
        'schema': 1,
        'written': datetime.datetime.now(tz=datetime.UTC).isoformat(timespec='seconds'),
        'artefact': {
            'name': 'clusters.jsonl',
            'bytes': len(text.encode('utf-8')),
        },
        'runs': len(runs),
        'cuts': len(rows),
        'tokens': sum(runs.values()),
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
        description='Record how the corpus shares each run of consonants between two syllables.'
    )
    parser.add_argument('--artefact', type=Path, default=Path('/tmp/autoscan-gold2'))
    parser.add_argument('--out', type=Path, default=Path('artefacts/clusters-corpus'))
    args = parser.parse_args(argv)

    totals, runs = mine(args.artefact)
    manifest = write(totals, runs, args.out)
    print(f'runs={manifest["runs"]} cuts={manifest["cuts"]} tokens={manifest["tokens"]}')
    print(f'artefact: {args.out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
