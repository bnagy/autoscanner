"""Mining the syllable rules from part of the corpus, so that they can be held out.

The rules in ``knowledge/syllabify/`` are counts, and counts taken over the whole corpus
cannot measure generalisation: a cluster table that has seen the test works will divide
them. This module takes a set of lines and writes the same rules file from them, so that a
held-out measurement can use rules that never saw the held-out works.

Nothing here decides anything. It counts what gold does and writes the counts, and the
loader and the syllabifier consume the result as they consume the committed file.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

from autoscanner.model import Line
from autoscanner.orthography import NormalisedWord, OrthographyProfiles, normalise
from autoscanner.text import VOWELS

#: A cluster must occur this often in the mining half to become a rule. Below it the count is
#: noise, and the longest attested onset is a better answer than one observation.
MIN_OCCURRENCES = 20

#: The longest run of consonants the table records.
MAX_SPAN = 4

#: Consonants that a liquid may follow into one onset.
STOPS = frozenset('bcdfgpt')

#: Consonants a liquid may be preceded by, in a plosive plus liquid group.
LIQUIDS = frozenset('lr')


@dataclass(frozen=True, slots=True)
class MinedRules:
    """What the mining half does with clusters, onsets and the two open letters."""

    clusters: Mapping[str, Counter[int]]
    onsets: Mapping[str, int]
    sounds: int
    consonantal: int
    vocalic: int
    inside_indivisible: int


def _onset(syllable: str) -> str:
    """Return the consonants, including any glide, that begin a syllable.

    A ``u`` or ``i`` before another vowel is a glide rather than a nucleus, which is why
    ``ua`` has the onset ``u``; the search stops at the first letter that can only be a
    vowel.

    Args:
        syllable: One syllable, normalised.

    Returns:
        The onset of the syllable, possibly empty.
    """
    out: list[str] = []
    for index, char in enumerate(syllable):
        if char in VOWELS:
            later_vowel = any(other in VOWELS for other in syllable[index + 1 :])
            if char in 'iu' and later_vowel:
                out.append(char)
                continue
            break
        out.append(char)
    return ''.join(out)


def _boundaries(word: NormalisedWord, parts: tuple[str, ...]) -> list[int]:
    """Return the letter index at which each syllable after the first starts.

    Args:
        word: The normalised word.
        parts: The syllables gold gives it, already normalised.

    Returns:
        The cut positions, ascending.
    """
    cuts = []
    position = 0
    for part in parts[:-1]:
        position += len(part)
        cuts.append(position)
    return cuts


def mine_syllable_rules(
    lines: Iterable[Line], profiles: OrthographyProfiles
) -> MinedRules:
    """Count what gold does with clusters, onsets and the letters that may be either.

    Each word is read through the profile its script chooses, so Greek rounds are counted with
    the Latin ones and reach the same rules file. Greek material is scarce, so most of what it
    contributes falls below the threshold and never becomes a rule; what it has in common with
    Latin does.

    Args:
        lines: The verses to mine.
        profiles: The orthographies to read them in, one per script.

    Returns:
        The counts, ready to be rendered as a rules file.
    """
    clusters: dict[str, Counter[int]] = defaultdict(Counter)
    onsets: Counter[str] = Counter()
    inside = 0
    consonantal = vocalic = sounds = 0
    for line in lines:
        for word in line.words:
            profile = profiles.for_text(word.text)
            normalised_word = normalise(word.text, profile)
            parts = tuple(normalise(part.text, profile).normalised for part in word.syllables)
            if not parts or not all(parts) or ''.join(parts) != normalised_word.normalised:
                continue
            chars = normalised_word.normalised
            sounds += 1
            cuts = tuple(_boundaries(normalised_word, parts))
            first_vowel = next((index for index, char in enumerate(chars) if char in VOWELS), None)
            if first_vowel:
                onsets[chars[:first_vowel]] += 1
            for left, right in pairwise(parts):
                left_vowels = [index for index, char in enumerate(left) if char in VOWELS]
                right_vowels = [index for index, char in enumerate(right) if char in VOWELS]
                if not left_vowels or not right_vowels:
                    continue
                left_vowel = max(left_vowels)
                right_vowel = min(right_vowels)
                span = left[left_vowel + 1 :] + right[:right_vowel]
                if 1 <= len(span) <= MAX_SPAN:
                    clusters[span][len(left) - left_vowel - 1] += 1
            for cut in cuts:
                if chars[cut - 1 : cut + 1] in ('qu', 'gu'):
                    inside += 1
            start = 0
            for cut in (*cuts, len(chars)):
                syllable = chars[start:cut]
                onset_length = len(_onset(syllable))
                for offset, char in enumerate(syllable):
                    index = start + offset
                    following = chars[index + 1] if index + 1 < len(chars) else ''
                    previous = chars[index - 1] if index else ''
                    if char in 'iu' and following in VOWELS and previous != 'q':
                        if offset < onset_length:
                            consonantal += 1
                        else:
                            vocalic += 1
                start = cut
    return MinedRules(
        clusters=dict(clusters),
        onsets=dict(onsets),
        sounds=sounds,
        consonantal=consonantal,
        vocalic=vocalic,
        inside_indivisible=inside,
    )


def render_rules(mined: MinedRules, origin: str, minimum: int = MIN_OCCURRENCES) -> str:
    """Render mined counts as the rules file the syllabifier reads.

    Args:
        mined: The counts.
        origin: What the rules were mined from, recorded in the header and in each entry.
        minimum: How often an entry must occur to become a rule.

    Returns:
        The TOML text.
    """
    lines = [
        '# The syllable rules for Latin, mined from part of the corpus and held out from the rest.',
        '#',
        '# Every figure here was counted over the mining half only, so that a measurement on the',
        '# other half says something about generalisation rather than about memorisation.',
        '#',
        '# The rules themselves are Allen, Vox Latina, 2nd edn (2004), ch. 6, pp. 89-90: a single',
        '# consonant between vowels goes with the following syllable, of a group of consonants at',
        '# least the first closes the preceding syllable, and a plosive plus a liquid may go',
        '# either way. gn and mn are one onset, because g before n is the velar nasal [ŋn]',
        '# (Allen pp. 23ff.).',
        '#',
        '# Greek is transliterated before it is divided, so a Greek word is counted here as its',
        '# Latin letters. The aspirated digraphs ph, th and ch are single consonants (Allen p. 40)',
        '# and are recorded as such, not counted as clusters.',
        f'# Source: {origin}',
        '',
        '[boundary]',
        'muta_cum_liquida = "single_onset_first"',
        f'source = "counted over {mined.sounds} words, {origin}"',
        '',
        '[ambiguous]',
        'letters = "iu"',
        f'consonantal_cost = {0 if mined.consonantal >= mined.vocalic else 1}',
        f'vocalic_cost = {1 if mined.consonantal >= mined.vocalic else 0}',
        (
            f'source = "consonantal {mined.consonantal} to vocalic {mined.vocalic} '
            f'between vowels, {origin}"'
        ),
        '',
        '[[double]]',
        'letters = "x"',
        'source = "x stands for cs (Allen p. 45), so it closes the syllable before it"',
        '',
        '[[double]]',
        'letters = "z"',
        'source = "z stands for a double consonant, dz (Allen p. 45)"',
    ]
    for digraph in ('ph', 'th', 'ch'):
        lines.extend(
            [
                '',
                '[[single]]',
                f'letters = "{digraph}"',
                (
                    f'source = "the Greek aspirated plosive {digraph} is one consonant, '
                    'written with two letters (Allen p. 40), so it is never split"'
                ),
            ]
        )
    for cluster in ('qu', 'gu'):
        lines.extend(
            [
                '',
                '[[indivisible]]',
                f'letters = "{cluster}"',
                (
                    f'source = "no boundary falls inside qu or gu: '
                    f'{mined.inside_indivisible} in {mined.sounds} words, {origin}"'
                ),
            ]
        )
    lines.extend(
        [
            '',
            '[[onset]]',
            'letters = "u"',
            'source = "the glide reading of u heads a syllable; it never begins a word here"',
            '',
            '[[onset]]',
            'letters = "i"',
            'source = "the glide reading of i heads a syllable; it never begins a word here"',
        ]
    )
    for onset, count in sorted(mined.onsets.items()):
        if count < minimum:
            continue
        lines.extend(
            [
                '',
                '[[onset]]',
                f'letters = "{onset}"',
                f'source = "heads {count} syllables, {origin}"',
            ]
        )
    for span, counts in sorted(mined.clusters.items()):
        total = sum(counts.values())
        if total < minimum:
            continue
        (coda, hits), *rest = counts.most_common()
        lines.extend(['', '[[cluster]]', f'letters = "{span}"', f'coda = {coda}'])
        if rest:
            lines.append(f'also = {rest[0][0]}')
        lines.append(
            f'source = "shares {span} as {coda}+{len(span) - coda} in {hits} of {total}, {origin}"'
        )
    return '\n'.join(lines) + '\n'


def write_rules(mined: MinedRules, out: Path, origin: str) -> Path:
    """Write mined counts to a file the syllabifier can load.

    Args:
        mined: The counts.
        out: Where to write the rules.
        origin: What the rules were mined from.

    Returns:
        The path written.
    """
    out.write_text(render_rules(mined, origin), encoding='utf-8')
    return out

