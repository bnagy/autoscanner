"""Spike: where does hexameter scanning lose its lines? (throwaway, plan §7 and §5).

Builds the weight sequence for each line of a fixed slice in three ways, each substituting one more
oracle than the last, and reports how many lines are legal for a hexameter under each:

1. ``gold``     — gold's own syllable boundaries, weights and elision marks;
2. ``division`` — gold's syllable boundaries, but the weights the quantity code derives;
3. ``lattice``  — the cheapest division and weighting the M1/M2 lattice offers.

The gap between one row and the next is where the error is bought. The slice is the hexameter
lines of Ovid's Metamorphoses and Vergil's Aeneid in the headline sample, in artefact order and
capped at ``LIMIT``, so the run is reproducible without a seed.

Run it from the repository root with the project interpreter:

    /Users/ben/venv/py314/bin/python spike/oracle_budget.py
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from autoscanner.evaluate import in_headline_sample
from autoscanner.model import Line, Weight
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile, normalise
from autoscanner.quantity import Lexicon, load_position_rules, weight_options, weightings
from autoscanner.syllabify import divisions, load_rules, syllables

ARTEFACT = Path('/tmp/autoscan-gold2')
LEXICON = Path('/tmp/autoscan-lexicon-full')
LIMIT = 2000
AUTHORS = {('Ovid', 'Metamorphoses'), ('Vergil', 'Aeneid')}

profiles = OrthographyProfiles(
    latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
    greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
)
rules = load_rules(KB_ROOT / 'syllabify' / 'latin.toml')
position = load_position_rules(KB_ROOT / 'quantity' / 'position.toml')
lexicon = Lexicon.load(LEXICON / 'lexicon.jsonl')


def feet(sequence: str, count: int, tail: int) -> bool:
    """Match *count* dactyl-or-spondee feet, then a tail whose first syllable is heavy.

    Args:
        sequence: The line's weights, as ``S`` and ``w``.
        count: How many dactyl-or-spondee feet to match.
        tail: How many syllables the last foot holds, whose first must be heavy.

    Returns:
        True if the whole sequence matches.
    """
    if count == 0:
        return len(sequence) == tail and (tail == 0 or sequence[0] == 'S')
    if not sequence or sequence[0] != 'S':
        return False
    rest = sequence[1:]
    if rest[:2] == 'ww' and feet(rest[2:], count - 1, tail):
        return True
    return rest[:1] == 'S' and feet(rest[1:], count - 1, tail)


def legal(sequence: str) -> bool:
    """Return whether a weight sequence is a hexameter.

    Args:
        sequence: The line's weights, as ``S`` and ``w``.

    Returns:
        True if the sequence is five feet then a heavy plus anceps.
    """
    return feet(sequence, 5, 2)


def gold_marks(line: Line) -> str:
    """Return the line's weights from gold, dropping the syllables gold elides.

    Args:
        line: The verse.

    Returns:
        The weight sequence as ``S`` and ``w``.
    """
    return ''.join(
        'S' if syllable.weight is Weight.LONG else 'w'
        for word in line.words
        for syllable in word.syllables
        if syllable.weight in (Weight.LONG, Weight.SHORT)
    )


def word_syllables(line: Line, use_gold_division: bool) -> tuple[list, bool]:
    """Return each word's cheapest syllables, and whether the divisions agreed with gold.

    M2 leaves a word's last syllable unweighted because its weight depends on the word that
    follows, so the line's sequence has to be stitched here: this is the boundary the decoder
    inherits, and the reason the spike exists.

    Args:
        line: The verse.
        use_gold_division: Whether to weight gold's own division rather than the cheapest one.

    Returns:
        One syllable sequence per word, and whether every word had a division matching gold.
    """
    out: list = []
    agreed = True
    for word in line.words:
        profile = profiles.for_text(word.text)
        normalised = normalise(word.text, profile)
        lattice = divisions(normalised, profile, rules)
        if not lattice.divisions:
            agreed = False
            out.append([])
            continue
        wanted = tuple(syllable.text for syllable in word.syllables)
        chosen = lattice.divisions[0]
        if use_gold_division:
            matching = [
                division
                for division in lattice.divisions
                if syllables(normalised, division) == wanted
            ]
            if not matching:
                agreed = False
            else:
                chosen = matching[0]
        ways = weightings(normalised, chosen, lexicon, position)
        if not ways:
            agreed = False
            out.append([])
            continue
        out.append(list(ways[0].syllables))
    return out, agreed


def derived_marks(line: Line, use_gold_division: bool) -> tuple[str, bool]:
    """Return the weight sequence the analysis derives for a line.

    The last syllable of each word but the line's own is weighted against the onset of the word that
    follows, which is the boundary M2 leaves open.

    Args:
        line: The verse.
        use_gold_division: Whether to weight gold's own division rather than the cheapest one.

    Returns:
        The weight sequence, and whether every word had a division that agreed with gold.
    """
    per_word, agreed = word_syllables(line, use_gold_division)
    marks: list[str] = []
    for index, syllables_of in enumerate(per_word):
        if not syllables_of:
            continue
        following = ''
        if index + 1 < len(per_word) and per_word[index + 1]:
            following = per_word[index + 1][0].onset
        for position_in_word, syllable in enumerate(syllables_of):
            last = position_in_word == len(syllables_of) - 1
            if not last:
                marks.append('S' if syllable.weight is Weight.LONG else 'w')
                continue
            options = weight_options(syllable.nucleus, syllable.coda, following, False, position)
            marks.append('S' if options[0][0] is Weight.LONG else 'w')
    return ''.join(marks), agreed

def main() -> None:
    """Run the three variants over the slice and print the counts."""
    rows: Counter[str] = Counter()
    lines = 0
    with_elision = 0
    for raw in ARTEFACT.joinpath('gold.jsonl').open(encoding='utf-8'):
        record = json.loads(raw)
        poem = record['poem']
        if (poem['author'], poem['work']) not in AUTHORS:
            continue
        line = Line.from_dict(record['line'])
        if (line.meter or '').lower() != 'hexameter' or not in_headline_sample(line):
            continue
        lines += 1
        if lines > LIMIT:
            lines -= 1
            break
        rows['gold'] += legal(gold_marks(line))
        elided = any(
            syllable.weight is Weight.ELIDED
            for word in line.words
            for syllable in word.syllables
        )
        if elided:
            with_elision += 1
            continue
        rows['compared'] += 1
        with_gold, agreed = derived_marks(line, use_gold_division=True)
        rows['agreed'] += agreed
        rows['division'] += legal(with_gold)
        cheapest, _ = derived_marks(line, use_gold_division=False)
        rows['lattice'] += legal(cheapest)
    print(f'lines {lines}; carrying an elision and excluded from rows 2-3: {with_elision}')
    print(f'  gold      {rows["gold"]:5d}  {rows["gold"] / lines:8.4%}  of all {lines}')
    for name in ('agreed', 'division', 'lattice'):
        share = rows[name] / rows['compared']
        print(f'  {name:<8s} {rows[name]:5d}  {share:8.4%}  of {rows["compared"]}')


if __name__ == '__main__':
    main()

