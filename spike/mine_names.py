r"""Mine the names artefact: the Latin pass, the Greek pass, the merge, and the lemma list.

The artefact is one file of counts and one of lemmas. The counts are the union of the Latin pass,
which takes the forms a mid-line capital proposes, and the Greek pass, which takes the forms that
look borrowed, keeping the better-attested entry where the two overlap. The lemma file groups the
merged forms under the lemma the lexicon gives them, with the scansion the corpus uses, so that an
inflection the corpus never shows can still be reached through the name it belongs to.

    /Users/ben/venv/py314/bin/python spike/mine_names.py --artefact /tmp/autoscan-gold2 \\
        --lexicon /tmp/autoscan-lexicon-full --out artefacts/names-aeneid

Every claim the artefact makes names its source: the counts say how many tokens they rest on and
what share of them agree, and the manifest beside them says what corpus and thresholds produced
them, so that a figure taken from it can be checked rather than believed.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from autoscanner.counts import MinedCounts, capitalised_forms, mine_counts, write_counts
from autoscanner.model import Line
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile
from autoscanner.quantity import Lexicon

#: Where the gold artefact and the lexicon artefact live by default.
DEFAULT_ARTEFACT = Path('/tmp/autoscan-gold2')
DEFAULT_LEXICON = Path('/tmp/autoscan-lexicon-full')

#: How many of a form's tokens one count must account for before it is recorded.
SHARE = 0.9


def profiles_of() -> OrthographyProfiles:
    """Return the orthographies the corpus is read in.

    Returns:
        The classical and Greek profiles.
    """
    return OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )


def every_line(artefact: Path) -> list[Line]:
    """Return every line of the artefact.

    Args:
        artefact: The gold artefact directory.

    Returns:
        The lines, in the order the artefact holds them.
    """
    lines: list[Line] = []
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            lines.append(Line.from_dict(json.loads(raw)['line']))
    return lines


def merged_counts(latin: MinedCounts, greek: MinedCounts) -> MinedCounts:
    """Return the union of two passes, keeping the better-attested entry for a shared form.

    Args:
        latin: The pass over the forms a mid-line capital proposes.
        greek: The pass over the forms that look borrowed.

    Returns:
        The merged counts, ranked by key.
    """
    best: dict[str, object] = {}
    for mined in (latin, greek):
        for count in mined.counts:
            known = best.get(count.key)
            if known is None or count.tokens > known.tokens:
                best[count.key] = count
    return MinedCounts(
        counts=tuple(sorted(best.values(), key=lambda count: count.key)),
        forms=latin.forms,
        tokens=latin.tokens,
        minimum_tokens=1,
        share=SHARE,
        limit=0,
    )


def main() -> int:
    """Write the names artefact and its lemma list.

    Returns:
        The process exit status.
    """
    parser = argparse.ArgumentParser(description='Mine the names artefact.')
    parser.add_argument('--artefact', type=Path, default=DEFAULT_ARTEFACT)
    parser.add_argument('--lexicon', type=Path, default=DEFAULT_LEXICON)
    parser.add_argument('--out', type=Path, default=Path('artefacts/names-aeneid'))
    args = parser.parse_args()

    profiles = profiles_of()
    lines = every_line(args.artefact)
    lexicon = Lexicon.load(args.lexicon / 'lexicon.jsonl')
    latin = mine_counts(
        lines,
        profiles,
        minimum_tokens=2,
        share=SHARE,
        limit=20000,
        allowed=capitalised_forms(lines, profiles),
    )
    greek = mine_counts(
        lines, profiles, minimum_tokens=1, share=SHARE, limit=100000, greek_only=True
    )
    merged = merged_counts(latin, greek)
    args.out.mkdir(parents=True, exist_ok=True)
    manifest = write_counts(
        merged,
        args.out,
        f'every line of {args.artefact}: names by capital and by borrowed letters',
    )

    stems: dict[str, object] = {}
    tokens: Counter[str] = Counter()
    for count in merged.counts:
        readings = lexicon.readings(count.key)
        if not readings:
            continue
        lemma = readings[0].lemma
        if not lemma.isalpha():
            continue
        stems.setdefault(lemma, count)
        tokens[lemma] += count.tokens
    with (args.out / 'lemmas.jsonl').open('w', encoding='utf-8') as handle:
        for lemma, count in sorted(stems.items()):
            handle.write(
                json.dumps(
                    {
                        'lemma': lemma,
                        'syllables': count.syllables,
                        'tokens': tokens[lemma],
                        'division': count.division,
                    },
                    ensure_ascii=False,
                )
                + '\n'
            )

    print(
        f'latin_kept={len(latin.counts)} greek_kept={len(greek.counts)} '
        f'merged={len(merged.counts)} lemmas={len(stems)} tokens={sum(tokens.values())}'
    )
    print(f'artefact: {args.out} sha256={manifest["artefact"]["sha256"]}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
