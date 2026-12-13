"""Mine how the corpus shares each run of consonants between two syllables.

Every run of consonants between two nuclei is either wholly in the onset of the second syllable, or
wholly in the coda of the first, or shared between them, and which of the three is a fact about the
language that can be counted. The table this writes records, for each run and for each cut, how many
tokens the corpus puts that many consonants in the coda.

The key is the run as it stands between the nuclei, so a consonantal `u` or `i` is one of its
letters: `obruimur` offered as `obr|ui|mur` has the run `bru` between the `o` and the `i`, and
the cut that closes `br` is what gold does not use, which the table says and the decoder can price.

    /Users/ben/venv/py314/bin/python spike/mine_clusters.py --artefact artefacts/gold \
        --out artefacts/clusters-corpus

The work is left out by name, so that the table is evidence about the corpus rather than a
restatement of the work being scanned.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from itertools import pairwise
from pathlib import Path

import mining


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
            if (poem['author'], poem['work']) in mining.EXCLUDED:
                continue
            for segment in record['line']['segments']:
                for word in segment['words']:
                    letters = mining.folded(word['text'])
                    parts = [
                        part
                        for part in (mining.folded(s['text']) for s in word['syllables'])
                        if part
                    ]
                    if not parts or ''.join(parts) != letters or len(parts) < 2:
                        continue
                    for left, right in pairwise(parts):
                        closed, opened = mining.coda_of(left), mining.onset_of(right)
                        run = closed + opened
                        if not run:
                            continue
                        totals[(run, len(closed))] += 1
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
    return mining.write(
        out,
        'clusters.jsonl',
        rows,
        generator='spike/mine_clusters.py',
        runs=len(runs),
        cuts=len(rows),
        tokens=sum(runs.values()),
    )


def main(argv: list[str] | None = None) -> int:
    """Mine the table and print what it holds.

    Args:
        argv: The arguments to parse, defaulting to the process arguments.

    Returns:
        The process exit status.
    """
    parser = mining.base_parser(
        description='Record how the corpus shares each run of consonants between two syllables.',
        out=Path('artefacts/clusters-corpus'),
    )
    args = parser.parse_args(argv)

    totals, runs = mine(args.artefact)
    manifest = write(totals, runs, args.out)
    print(f'runs={manifest["runs"]} cuts={manifest["cuts"]} tokens={manifest["tokens"]}')
    print(f'artefact: {args.out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
