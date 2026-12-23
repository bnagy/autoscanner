r"""Mine the name scansions: the standard division and weights of every name form in gold.

The names artefact beside this one records a form's syllable count and its division. This record
goes one step further and states the weight of every syllable but the last, because the corpus
scans its names and the dictionaries often do not: `Nērēides` is four syllables everywhere and
`SSww` in the corpus, while the lexicon's readings give `wwSS` and the line then disagrees with its
oracle for no reason the letters can explain.

A name is a form the syntax cache tags PROPN, or whose lemma the cache capitalises: the corpus
prints a name-derived adjective such as `Androgeōnēae` with a capital too, and the tagger calls it
an adjective. A form of five syllables or more is mined whatever the cache says, because such words
are mostly Greek-name-derived adjectives and the long ones have few homographs to confuse them with.
The cache is the LatinPipe EvaLatin24 output kept by the syntax-danger-paper project; its CoNLL-U
text carries the tags, so a capitalised word that is also a common noun is not mistaken for a name
and a name the edition lowercases is not missed. A capitalised token is mined only when the form is
in the set, and a long one is mined whether it is capitalised or not; the reader applies a
capitalised form's scansion whenever the word meets it, and a long form's wherever it is long.

The last syllable is left out on purpose. Its weight is not a fact about the name: it depends on
the word that follows and on whether the line ends there, and the position rules and the anceps
already settle it. A form whose attested tokens disagree before the last syllable is dropped unless
the majority reaches ``--share``; the manifest counts what was dropped, so the artefact says how
much it is a simplification.

    /Users/ben/venv/py314/bin/python spike/mine_name_scans.py \
        --artefact artefacts/gold --out artefacts/names-aeneid
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pickle
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from autoscanner.counts import SCANSIONS_NAME

#: Where the gold artefact and the names artefact live by default.
DEFAULT_ARTEFACT = Path('artefacts/gold')
DEFAULT_OUT = Path('artefacts/names-aeneid')

#: Where the syntax project keeps its UDPipe cache, which is where the PROPN tags come from.
DEFAULT_CACHE = Path('/Users/ben/code/syntax-danger-paper/udpipe_cache')

#: How many of a form's tokens the chosen scansion must account for before it is recorded.
SHARE = 2 / 3

#: How many of a form's attested readings are kept, the commonest first.
VARIANTS = 4

#: What the manifest is stamped with, raised whenever the record shape changes.
SCHEMA = 1


def folded(text: str) -> str:
    """Return a form's letters, without macra, case, punctuation or the `u`/`j` spellings.

    Args:
        text: A form as printed or as the tagger spells it.

    Returns:
        Its normalised letters, the key both sources are joined on.
    """
    decomposed = unicodedata.normalize('NFD', text)
    flat = ''.join(char for char in decomposed if not unicodedata.combining(char)).lower()
    return ''.join({'v': 'u', 'j': 'i'}.get(char, char) for char in flat if char.isalpha())


def proper_forms(cache: Path) -> tuple[frozenset[str], tuple[str, ...]]:
    """Return the forms the cache tags PROPN, and the model lines its headers name.

    Args:
        cache: The directory of pickled CoNLL-U texts.

    Returns:
        The folded forms, and the header lines that name the tagger and its licence.
    """
    forms: set[str] = set()
    headers: set[str] = set()
    for path in sorted(cache.glob('*.pkl')):
        if '.quesplit' in path.name:
            continue
        with path.open('rb') as handle:
            text = str(pickle.load(handle))
        for line in text.splitlines():
            if line.startswith('#'):
                if 'latinpipe_model' in line or 'latinpipe_model_licence' in line:
                    headers.add(line)
                continue
            parts = line.split('\t')
            if len(parts) >= 4 and (parts[3] == 'PROPN' or parts[2][:1].isupper()):
                forms.add(folded(parts[1]))
    return frozenset(forms), tuple(sorted(headers))


def mine(artefact: Path, names: frozenset[str]) -> tuple[dict[str, Counter], Counter[str]]:
    """Return the scansions the corpus gives each name form.

    Args:
        artefact: The directory holding ``gold.jsonl``.
        names: The folded forms the tagger calls names.

    Returns:
        One counter per form of its ``(division, weights)`` readings, and the token total per form.
    """
    readings: dict[str, Counter[tuple[tuple[str, ...], str]]] = defaultdict(Counter)
    tokens: Counter[str] = Counter()
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            entry = json.loads(raw)
            for segment in entry['line']['segments']:
                for word in segment['words']:
                    text = str(word['text'])
                    key = folded(text)
                    syllables = word['syllables']
                    if any(syllable['weight'] not in ('long', 'short') for syllable in syllables):
                        continue
                    named = key in names and text[:1].isupper()
                    if not named and len(syllables) < 5:
                        continue
                    division = tuple(folded(str(syllable['text'])) for syllable in syllables)
                    if not all(division) or ''.join(division) != key:
                        continue
                    weights = ''.join(
                        'S' if syllable['weight'] == 'long' else 'w' for syllable in syllables
                    )
                    readings[key][(division, weights[:-1])] += 1
                    tokens[key] += 1
    return readings, tokens


def write(
    readings: dict[str, Counter[tuple[tuple[str, ...], str]]],
    tokens: Counter[str],
    out: Path,
    share: float,
    artefact: Path,
    headers: tuple[str, ...],
) -> dict[str, object]:
    """Write the scansions and their manifest, and return the manifest.

    Args:
        readings: The readings gathered per form.
        tokens: The token total per form.
        out: The directory to write into.
        share: The share the chosen reading must reach.
        artefact: The gold artefact the readings came from.
        headers: The tagger's header lines.

    Returns:
        The manifest, as it was written.
    """
    out.mkdir(parents=True, exist_ok=True)
    kept: list[dict[str, object]] = []
    dropped = 0
    for key in sorted(readings):
        total = tokens[key]
        top = readings[key].most_common(1)[0]
        (division, _weights), found = top
        if found / total < share:
            dropped += 1
            continue
        kept.append(
            {
                'key': key,
                'variants': [
                    [list(parts), marks, count]
                    for (parts, marks), count in readings[key].most_common(VARIANTS)
                ],
                'tokens': total,
                'share': round(found / total, 6),
                'source': (
                    f'gold scans {key} {"|".join(division)} in {found} of {total} tokens, '
                    f'{artefact}/gold.jsonl'
                ),
            }
        )
    name = out / SCANSIONS_NAME
    with name.open('w', encoding='utf-8') as handle:
        for entry in kept:
            handle.write(json.dumps(entry, ensure_ascii=False) + '\n')
    manifest: dict[str, object] = {
        'schema': SCHEMA,
        'generator': 'spike/mine_name_scans.py',
        'written': datetime.datetime.now(tz=datetime.UTC).isoformat(timespec='seconds'),
        'sources': {'gold': str(artefact), 'propers': list(headers)},
        'thresholds': {'share': share},
        'counts': {
            'forms': len(readings),
            'tokens': sum(tokens.values()),
            'kept_forms': len(kept),
            'kept_tokens': sum(int(entry['tokens']) for entry in kept),
            'dropped_forms': dropped,
        },
        'artefact': {
            'name': SCANSIONS_NAME,
            'bytes': name.stat().st_size,
            'sha256': hashlib.sha256(name.read_bytes()).hexdigest(),
        },
    }
    (out / 'scansions.manifest.json').write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8'
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    """Mine the scansions and write them beside the names artefact.

    Args:
        argv: The command line, or None to read ``sys.argv``.

    Returns:
        The process exit status.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artefact', type=Path, default=DEFAULT_ARTEFACT)
    parser.add_argument('--cache', type=Path, default=DEFAULT_CACHE)
    parser.add_argument('--out', type=Path, default=DEFAULT_OUT)
    parser.add_argument('--share', type=float, default=SHARE)
    args = parser.parse_args(argv)
    names, headers = proper_forms(args.cache)
    readings, tokens = mine(args.artefact, names)
    manifest = write(readings, tokens, args.out, args.share, args.artefact, headers)
    counts = manifest['counts']
    assert isinstance(counts, dict)
    print(
        f'{counts["kept_forms"]} forms from {counts["tokens"]} name tokens, '
        f'{counts["dropped_forms"]} dropped below the share'
    )
    print(f'scansions: {args.out / SCANSIONS_NAME}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
