"""The evaluation contract, fixed before there is anything to measure.

The metric names and the oracle stages live here so that later work reports against a
stable vocabulary instead of inventing names as it goes. Nothing in this module scores
anything yet.
"""

from __future__ import annotations

import unicodedata
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from autoscanner.model import Line, LineFlag, Syllable, Weight
from autoscanner.orthography import OrthographyProfiles, normalise
from autoscanner.quantity import Length, Lexicon, Morphology, PositionRules, Reading, rank_of
from autoscanner.syllabify import SyllableRules, divisions, syllables
from autoscanner.text import VOWELS

#: Every evaluation run reports these, and only these, per split, per meter, per author.
#:
#: The first two measure different things and are never collapsed. ``line_strict`` is
#: agreement with the annotation, read as annotator agreement: the source is a human
#: scanning, and in comedy a human may be wrong. ``line_legal_declared_meter`` asks only
#: whether our scansion is legal for the meter the *source* gives the line. It must never be
#: computed against the meter we chose, since a scanner can satisfy any line by relabelling
#: it; ``meter_agreement`` is reported alongside so that relabelling is visible.
METRICS: tuple[str, ...] = (
    'line_strict',
    'line_legal_declared_meter',
    'meter_agreement',
    'syllable_count_accuracy',
    'weight_accuracy',
    'elision_precision',
    'elision_recall',
    'unscannable_rate',
    'cost_margin',
)

#: Oracle substitution stages, in the order they are applied to find the error budget.
ORACLE_STAGES: tuple[str, ...] = ('syllabification', 'quantity', 'elision')

#: Flags that take a line out of the headline sample: it cannot be scanned correctly by any
#: scanner, so scoring it would measure the annotation rather than the tool.
EXCLUDED_FLAGS: frozenset[LineFlag] = frozenset({LineFlag.INCERTUM, LineFlag.SOURCE_DEFECT})


def in_headline_sample(line: Line) -> bool:
    """Return whether a line counts towards the headline figures.

    A line is excluded when it carries a flag in :data:`EXCLUDED_FLAGS`, or when any
    syllable has no recorded weight, since the gold has declined to say what that syllable
    is and any scansion would be compared against an absent answer. Excluded lines are not
    discarded: they are reported as their own stratum beside every headline number.

    Args:
        line: The verse to test.

    Returns:
        True if the line belongs in the headline metric sample.
    """
    if any(flag in EXCLUDED_FLAGS for flag in line.flags):
        return False
    return all(
        syllable.weight is not Weight.UNKNOWN
        for word in line.words
        for syllable in word.syllables
    )


def in_legality_sample(line: Line, defined_meters: frozenset[str]) -> bool:
    """Return whether a line can be scored for legality under its declared meter.

    Legality needs a definition to test against, so a line whose declared meter has none
    cannot contribute to that figure. Such lines stay in the strict metric, which compares
    against the annotation and needs no definition, and their number is reported with every
    legality figure so that the two headlines are never compared as though they shared a
    denominator.

    Args:
        line: The verse to test.
        defined_meters: The meters the project has a definition for.

    Returns:
        True if the line belongs in the legality metric sample.
    """
    return in_headline_sample(line) and line.meter in defined_meters


@dataclass
class Report:
    """One evaluation run: metric values, and the error budget measured so far."""

    metrics: dict[str, float] = field(default_factory=dict)
    oracle: dict[str, dict[str, float]] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return the report as a JSON-ready mapping.

        Returns:
            A mapping with the metric values and the oracle stages measured so far.
        """
        return {'metrics': dict(self.metrics), 'oracle': dict(self.oracle)}


#: Substitutions the medieval transform applies, in order. Each one removes information a
#: text may no longer carry, which is why the result is a test input and never a reading of
#: the corpus: `ae` and `e` are not recoverable from `e`.
MEDIEVAL_STEPS: tuple[tuple[str, str], ...] = (
    ('qu', 'cu'),
    ('ae', 'e'),
    ('oe', 'e'),
    ('ti', 'ci'),
    ('v', 'u'),
    ('j', 'i'),
    ('h', ''),
)


def medievalise(text: str) -> str:
    """Rewrite a word the way a medieval scribe might have written it.

    The transform is deterministic and applied identically to a word and to its syllables,
    so that a scansion recorded against the classical spelling can be carried over to the
    rewritten text. It is a test input, not a reading: it exists so that coverage can be
    measured on text that does not distinguish what the corpus distinguishes.

    Args:
        text: A word or syllable as the corpus prints it.

    Returns:
        The same text in a medieval spelling.
    """
    out = text.lower()
    for source, target in MEDIEVAL_STEPS:
        out = out.replace(source, target)
    for letter in 'bcdfglmnprst':
        out = out.replace(letter + letter, letter)
    return out


@dataclass(frozen=True, slots=True)
class CoverageCounts:
    """How many words were measured, and how many of them the lattice accounted for.

    ``count_present`` and ``count_cheapest`` are kept apart for the reason given on
    :class:`CoverageReport`: the first is a property of the lattice, the second the count an
    analyser with no meter to guide it would report.
    """

    words: int = 0
    covered: int = 0
    count_present: int = 0
    count_cheapest: int = 0
    top1: int = 0

    @property
    def coverage(self) -> float:
        """Return the share of words whose gold division is among the candidates.

        Returns:
            The coverage, between 0 and 1.
        """
        return self.covered / self.words if self.words else 0.0

    @property
    def syllable_count_rate(self) -> float:
        """Return the share of words whose gold syllable count is among the candidates.

        This is a statement about the lattice, not about the analysis: whenever gold's
        division is present its count is present too, so the figure is bounded below by
        coverage and says almost nothing on its own. It is reported because the lattice has
        to contain the count before a decoder can choose it; what the decoder would choose
        is :attr:`syllable_count_top1_rate`.

        Returns:
            The share, between 0 and 1.
        """
        return self.count_present / self.words if self.words else 0.0

    @property
    def syllable_count_top1_rate(self) -> float:
        """Return the share of words whose cheapest candidate has the gold syllable count.

        This is the count the analyser would report with no meter to guide it, so it is the
        figure that predicts the decoder rather than the lattice. A word can have the gold
        count available and still not have it cheapest, which is what makes the two worth
        reporting separately.

        Returns:
            The share, between 0 and 1.
        """
        return self.count_cheapest / self.words if self.words else 0.0

    @property
    def top1_rate(self) -> float:
        """Return the share of words whose cheapest candidate is the gold division.

        Returns:
            The top-1 agreement, between 0 and 1.
        """
        return self.top1 / self.words if self.words else 0.0

    def as_dict(self) -> dict[str, Any]:
        """Return the counts as a JSON-ready mapping.

        Returns:
            A mapping with the counts and the four rates derived from them.
        """
        return {
            'words': self.words,
            'covered': self.covered,
            'count_present': self.count_present,
            'count_cheapest': self.count_cheapest,
            'top1': self.top1,
            'coverage': self.coverage,
            'syllable_count_rate': self.syllable_count_rate,
            'syllable_count_top1_rate': self.syllable_count_top1_rate,
            'top1_rate': self.top1_rate,
        }


@dataclass(frozen=True, slots=True)
class CoverageReport:
    """How much of the gold division the syllabifier's candidates account for.

    The counts are reported three times: over every measured word, over the Latin ones and over
    the Greek ones. Greek is a handful of words quoted inside Latin poems, and its divisions are
    partly morphological, so normalising it into the headline would hide a small real difference
    inside a very large number. A reader adds the two strata to recover the whole, and a test
    asserts that they do add up.

    ``bounded`` counts the words whose lattice was cut at the module's ``MAX_DIVISIONS``. They are
    measured like any other word, against the divisions that survived: if gold is not among them the
    word is a miss, because a scanner that offers only those 64 has failed on it.
    """

    counts: CoverageCounts
    latin: CoverageCounts
    greek: CoverageCounts
    bounded: int
    lattice_sizes: tuple[tuple[int, int], ...]
    skipped: tuple[tuple[str, int], ...]
    examples: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...]

    @property
    def words(self) -> int:
        """Return how many words were measured.

        Returns:
            The number of words in the denominator.
        """
        return self.counts.words

    @property
    def covered(self) -> int:
        """Return how many gold divisions were among the candidates.

        Returns:
            The number of covered words.
        """
        return self.counts.covered

    @property
    def count_present(self) -> int:
        """Return how many words had the gold syllable count available.

        Returns:
            The number of words whose lattice contains the gold count.
        """
        return self.counts.count_present

    @property
    def count_cheapest(self) -> int:
        """Return how many words had the gold syllable count cheapest.

        Returns:
            The number of words whose cheapest candidate has the gold count.
        """
        return self.counts.count_cheapest

    @property
    def top1(self) -> int:
        """Return how many words had the gold division cheapest.

        Returns:
            The number of words where the cheapest candidate is the gold division.
        """
        return self.counts.top1

    @property
    def coverage(self) -> float:
        """Return the share of words whose gold division is among the candidates.

        Returns:
            The coverage, between 0 and 1.
        """
        return self.counts.coverage

    @property
    def syllable_count_rate(self) -> float:
        """Return the share of words whose gold syllable count is among the candidates.

        Returns:
            The share, between 0 and 1.
        """
        return self.counts.syllable_count_rate

    @property
    def syllable_count_top1_rate(self) -> float:
        """Return the share of words whose cheapest candidate has the gold syllable count.

        Returns:
            The share, between 0 and 1.
        """
        return self.counts.syllable_count_top1_rate

    @property
    def top1_rate(self) -> float:
        """Return the share of words whose cheapest candidate is the gold division.

        Returns:
            The top-1 agreement, between 0 and 1.
        """
        return self.counts.top1_rate

    def as_dict(self) -> dict[str, Any]:
        """Return the report as a JSON-ready mapping.

        Returns:
            A mapping with the counts, the rates and the strata.
        """
        return {
            'words': self.words,
            'covered': self.covered,
            'count_present': self.count_present,
            'count_cheapest': self.count_cheapest,
            'top1': self.top1,
            'coverage': self.coverage,
            'syllable_count_rate': self.syllable_count_rate,
            'syllable_count_top1_rate': self.syllable_count_top1_rate,
            'top1_rate': self.top1_rate,
            'latin': self.latin.as_dict(),
            'greek': self.greek.as_dict(),
            'bounded': self.bounded,
            'lattice_sizes': dict(self.lattice_sizes),
            'skipped': dict(self.skipped),
        }

def measure_coverage(
    lines: Iterable[Line],
    profiles: OrthographyProfiles,
    rules: SyllableRules,
    medieval: bool = False,
    examples: int = 10,
) -> CoverageReport:
    """Measure how much of the gold division the candidate lattice accounts for.

    A word is covered when the division gold gives it appears among the candidates, compared
    on letters rather than offsets so that punctuation and the ``u``/``v`` distinction do not
    enter. The syllable count is counted separately, because a candidate that moves a
    boundary without changing the count still scans.

    Each word is read through the profile its script chooses, and the figures are tallied per
    script as well as overall, so that the Greek stratum is visible rather than averaged away.

    Words that cannot be divided at all are reported as their own strata rather than dropped: a
    word with no letters, one with no nucleus, and a word whose syllables do not spell it. A word
    whose lattice is cut at the bound is not one of them: it is measured against the divisions that
    survived the cut, and gold outside those is a miss.

    Args:
        lines: The verses to measure, already sampled by the caller.
        profiles: The orthographies to read the text in, one per script.
        rules: The syllable rules in force.
        medieval: Whether to rewrite the text into a medieval spelling first.
        examples: How many missed words to keep as illustrations.

    Returns:
        The report.
    """
    counts: Counter[str] = Counter()
    sizes: Counter[int] = Counter()
    misses: list[tuple[str, tuple[str, ...], tuple[str, ...]]] = []
    tallies = {'latin': Counter[str](), 'greek': Counter[str]()}
    bounded = 0
    for line in lines:
        if not in_headline_sample(line):
            counts['line_excluded'] += 1
            continue
        for word in line.words:
            surface = medievalise(word.text) if medieval else word.text
            parts = [medievalise(part.text) for part in word.syllables] if medieval else [
                part.text for part in word.syllables
            ]
            profile = profiles.for_text(surface)
            lattice = divisions(normalise(surface, profile), profile, rules)
            if not lattice.divisions:
                counts[lattice.notes[0]] += 1
                continue
            if lattice.notes:
                bounded += 1
            gold = tuple(normalise(part, profile).normalised for part in parts)
            if any(not part for part in gold):
                counts['empty_syllable'] += 1
                continue
            if ''.join(gold) != lattice.word.normalised:
                counts['rewrite_merges_boundary' if medieval else 'letters_differ'] += 1
                continue
            tally = tallies['greek' if profile is profiles.greek else 'latin']
            tally['words'] += 1
            sizes[len(lattice.divisions)] += 1
            candidates = [syllables(lattice.word, division) for division in lattice.divisions]
            if len(gold) in {len(candidate) for candidate in candidates}:
                tally['count_present'] += 1
            if len(candidates[0]) == len(gold):
                tally['count_cheapest'] += 1
            if gold in candidates:
                tally['covered'] += 1
            elif len(misses) < examples:
                misses.append((surface, gold, candidates[0]))
            if candidates[0] == gold:
                tally['top1'] += 1
    latin = _counts(tallies['latin'])
    greek = _counts(tallies['greek'])
    return CoverageReport(
        counts=_counts(tallies['latin'] + tallies['greek']),
        latin=latin,
        greek=greek,
        bounded=bounded,
        lattice_sizes=tuple(sorted(sizes.items())),
        skipped=tuple(sorted(counts.items())),
        examples=tuple(misses),
    )




#: Licence marks that change a syllable's weight, so its reading says nothing about the vowel.
LICENCES = frozenset(
    {'bb', 'diastole', 'systole', 'correption', 'synizesis', 'hiatus', 'semihiatus'}
)


@dataclass(frozen=True, slots=True)
class QuantityReport:
    """How much of the corpus's determinable vowel length the lexicon accounts for."""

    words: int
    types: int
    hit_words: int
    hit_types: int
    determinable: int
    correct: int
    wrong: int
    silent: int
    divided: int
    derived_correct: int = 0
    derived_wrong: int = 0
    derived_divided: int = 0

    @property
    def hit_rate(self) -> float:
        """Return the share of word tokens with a lexicon reading.

        Returns:
            The share, between 0 and 1.
        """
        return self.hit_words / self.words if self.words else 0.0

    @property
    def type_hit_rate(self) -> float:
        """Return the share of word types with a lexicon reading.

        Returns:
            The share, between 0 and 1.
        """
        return self.hit_types / self.types if self.types else 0.0

    @property
    def accuracy(self) -> float:
        """Return the share of determinable vowels the lexicon gets right.

        Returns:
            The accuracy over vowels the lexicon speaks for, between 0 and 1.
        """
        spoken = self.correct + self.wrong
        return self.correct / spoken if spoken else 0.0

    @property
    def ambiguity_rate(self) -> float:
        """Return the share of spoken vowels whose readings disagree.

        Returns:
            The share, between 0 and 1.
        """
        spoken = self.correct + self.wrong + self.divided
        return self.divided / spoken if spoken else 0.0

    @property
    def derived_accuracy(self) -> float:
        """Return the share of vowels the derived readings get right.

        Returns:
            The share, between 0 and 1; zero when nothing was derived.
        """
        spoken = self.derived_correct + self.derived_wrong + self.derived_divided
        return self.derived_correct / spoken if spoken else 0.0

    def as_dict(self) -> dict[str, Any]:
        """Return the report as a JSON-ready mapping.

        Returns:
            A mapping with the counts and the rates derived from them.
        """
        return {
            'words': self.words,
            'types': self.types,
            'hit_words': self.hit_words,
            'hit_types': self.hit_types,
            'hit_rate': self.hit_rate,
            'type_hit_rate': self.type_hit_rate,
            'determinable': self.determinable,
            'correct': self.correct,
            'wrong': self.wrong,
            'silent': self.silent,
            'divided': self.divided,
            'derived_correct': self.derived_correct,
            'derived_wrong': self.derived_wrong,
            'derived_divided': self.derived_divided,
            'accuracy': self.accuracy,
            'ambiguity_rate': self.ambiguity_rate,
            'derived_accuracy': self.derived_accuracy,
        }

def _counts(tally: Counter[str]) -> CoverageCounts:
    """Return a stratum's counters as a reportable value.

    Args:
        tally: The counters gathered for one script, or for both added together.

    Returns:
        The counts, with absent keys read as zero.
    """
    return CoverageCounts(
        words=tally['words'],
        covered=tally['covered'],
        count_present=tally['count_present'],
        count_cheapest=tally['count_cheapest'],
        top1=tally['top1'],
    )


def strip_macra(text: str) -> str:
    """Return *text* with its macra removed, for the ablation measurement.

    Args:
        text: A word as printed.

    Returns:
        The same text with long vowels written plain.
    """
    decomposed = unicodedata.normalize('NFD', text)
    return unicodedata.normalize('NFC', decomposed.replace('\u0304', ''))


def count_vowels(text: str) -> int:
    """Return how many vowel letters a word as printed has, excluding the `u` of `qu`.

    A reading's lengths are aligned to the spelling the artefact read, where a printed `v` or `j`
    is a consonant and occupies no vowel slot. Counting the normalised key instead adds a slot for
    every `v` and `j`, so a reading can never line up with the vowel count and every vowel of the
    word is scored silent: 8,530 of the 76,010 keys are words of that shape.

    Args:
        text: A word as printed.

    Returns:
        The number of vowels a reading must cover.
    """
    return len(_vowels_in(text))


def _onset_of(text: str) -> str:
    """Return the consonants that open *text*, stopping at its first vowel.

    Args:
        text: A syllable as printed.

    Returns:
        The consonants before the first vowel, normalised to lowercase.
    """
    onset = ''
    for char in strip_macra(text).lower():
        if char in VOWELS:
            break
        if char.isalpha():
            onset += char
    return onset
def _vowels_in(text: str) -> list[int]:
    """Return the positions of the vowel slots in a syllable, the `u` of `qu` excluded.

    A printed `v` or `j` occupies a slot, because a reading states one length per normalised
    vowel letter and the division decides which slots are nuclei.

    Args:
        text: A syllable as printed.

    Returns:
        The positions within the syllable's letters.
    """
    letters = [
        {'v': 'u', 'j': 'i'}.get(char, char)
        for char in strip_macra(text).lower()
        if char.isascii() and char.isalpha()
    ]
    places = []
    for place, char in enumerate(letters):
        if char not in VOWELS:
            continue
        if char == 'u' and place and letters[place - 1] == 'q':
            continue
        places.append(place)
    return places


def _reading_length(reading: Reading, vowels: int, place: int) -> Length:
    """Return the length a reading gives the *place*-th vowel of a word.

    Args:
        reading: The reading in question.
        vowels: How many vowel letters the word has.
        place: Which vowel is being asked about.

    Returns:
        The length, or unknown when the reading does not cover the vowel.
    """
    if len(reading.lengths) != vowels:
        return Length.UNKNOWN
    return reading.lengths[place]


def spoken_lengths(
    readings: tuple[Reading, ...], vowels: int, place: int
) -> set[Length]:
    """Return the lengths the best-ranked source states for one vowel.

    Silence is not evidence, so an unmarked vowel at a higher rank does not mask a marked one at a
    lower rank: the ranks are tried in order until one of them states a length. A rank whose own
    readings disagree yields both lengths, which is what makes a vowel divided.

    Args:
        readings: Every reading the lexicon holds for the word.
        vowels: How many vowel letters the word has.
        place: Which vowel is being asked about.

    Returns:
        The lengths stated at the best rank that states any, or an empty set when none does.
    """
    by_rank: dict[int, set[Length]] = {}
    for reading in readings:
        length = _reading_length(reading, vowels, place)
        by_rank.setdefault(rank_of(reading), set()).add(length)
    for rank in sorted(by_rank):
        stated = by_rank[rank] - {Length.UNKNOWN}
        if stated:
            return stated
    return set()


def measure_quantity(
    lines: Iterable[Line],
    profiles: OrthographyProfiles,
    lexicon: Lexicon,
    rules: PositionRules,
    ablate: bool = False,
    morphology: Morphology | None = None,
) -> QuantityReport:
    """Measure the lexicon against the lengths gold determines.

    A gold syllable is evidence about its vowel only where the meter could not have made it heavy:
    open, followed by at most one consonant, not at the end of a line, and carrying no licence mark
    (Allen p. 64). Over those vowels the report counts how often the lexicon speaks, whether it
    agrees with gold, and how often its own readings disagree with each other.

    Args:
        lines: The verses to measure, already sampled by the caller.
        profiles: The orthographies to read the text in, one per script.
        lexicon: The lexicon to test.
        rules: The position rules that decide openness.
        ablate: Whether to strip macra from the text before reading it.
        morphology: The derived readings to fall back on, when one is in use.

    Returns:
        The report.
    """
    words = types = hit_words = hit_types = 0
    determinable = correct = wrong = silent = divided = 0
    derived_correct = derived_wrong = derived_divided = 0
    seen: set[str] = set()
    for line in lines:
        if not in_headline_sample(line):
            continue
        prepared: list[tuple[str, tuple[Reading, ...], int]] = []
        for word in line.words:
            text = strip_macra(word.text) if ablate else word.text
            profile = profiles.for_text(text)
            key = normalise(text, profile).normalised
            readings = lexicon.readings(key)
            prepared.append((key, readings, count_vowels(text)))
            words += 1
            if key not in seen:
                seen.add(key)
                types += 1
                if readings:
                    hit_types += 1
            if readings:
                hit_words += 1
        flat: list[tuple[int, Syllable, str]] = [
            (word_index, syllable, syllable.text)
            for word_index, word in enumerate(line.words)
            for syllable in word.syllables
        ]
        for index, (word_index, syllable, text) in enumerate(flat):
            _, readings, vowel_total = prepared[word_index]
            places = _vowels_in(text)
            if not places:
                continue
            letters = [
                char for char in strip_macra(text).lower() if char.isascii() and char.isalpha()
            ]
            if letters[places[-1] + 1 :]:
                continue
            if len(places) >= 2 and places[-1] == places[-2] + 1:
                pair = ''.join(letters[places[-2] : places[-1] + 1])
                if profiles.for_text(text).join_cost(pair) == 0:
                    # An unambiguous diphthong is long by nature; an ambiguous pair is scored.
                    continue
            marks = set(syllable.raw_features.split()) | {
                feature.value for feature in syllable.features
            }
            if marks & LICENCES:
                continue
            if index == len(flat) - 1:
                continue
            if rules.closing(_onset_of(flat[index + 1][2])) >= 2:
                continue
            if syllable.weight is Weight.LONG:
                expected = Length.LONG
            elif syllable.weight is Weight.SHORT:
                expected = Length.SHORT
            else:
                continue
            before = sum(
                len(_vowels_in(prior[2]))
                for prior in flat[:index]
                if prior[0] == word_index
            )
            place = before + len(places) - 1
            determinable += 1
            spoken = spoken_lengths(readings, vowel_total, place)
            if not spoken and morphology is not None:
                spoken = spoken_lengths(morphology.readings(key), vowel_total, place)
                if spoken:
                    if len(spoken & {Length.LONG, Length.SHORT}) > 1:
                        derived_divided += 1
                    elif expected in spoken:
                        derived_correct += 1
                    else:
                        derived_wrong += 1
                    continue
            if not spoken:
                silent += 1
            elif len(spoken & {Length.LONG, Length.SHORT}) > 1:
                divided += 1
            elif expected in spoken:
                correct += 1
            else:
                wrong += 1
    return QuantityReport(
        words=words,
        types=types,
        hit_words=hit_words,
        hit_types=hit_types,
        determinable=determinable,
        correct=correct,
        wrong=wrong,
        silent=silent,
        divided=divided,
        derived_correct=derived_correct,
        derived_wrong=derived_wrong,
        derived_divided=derived_divided,
    )


#: What opens a line's disagreement with gold, in the order a reader should look for it. The order
#: is not arbitrary: an elision changes a word's syllable count, so it has to be named before the
#: count is, and a word's last weight is the one weight the line rather than the word decides.
DIVERGENCES: tuple[tuple[str, str], ...] = (
    ('unparsed', 'no parse, so no reading to blame'),
    ('elision', 'an elision on one side and not the other'),
    ('count', 'a syllable count'),
    ('weight', 'a weight inside the word'),
    ('final', 'a word-final weight, which the next word settles'),
)

#: The vowel pairs the language joins into one nucleus. A division that disagrees about one of
#: these is an error rather than a variant, because the merge is not optional: the `Eu` of
#: `Eurōque` is one syllable in Greek whatever a Latin ear might prefer.
DIPHTHONGS = frozenset({'ae', 'au', 'oe', 'eu', 'ei'})


def label_of(kind: str) -> str:
    """Return the wording a kind of divergence is reported with.

    Args:
        kind: One of the keys of :data:`DIVERGENCES`.

    Returns:
        The wording the report prints.
    """
    return dict(DIVERGENCES).get(kind, kind)


def _fold(text: str) -> str:
    """Return letters without macra, case or punctuation, which is how two spellings compare.

    `v` and `j` fold to `u` and `i`, because a record spells a consonantal `i` or `u` with them and
    a source may spell the same letter either way.

    Args:
        text: A syllable or word as a source spells it.

    Returns:
        Its letters in lower case.
    """
    decomposed = unicodedata.normalize('NFD', text)
    folded = ''.join(char for char in decomposed if not unicodedata.combining(char))
    return ''.join(char for char in folded.lower() if char.isalpha()).translate(
        str.maketrans('vj', 'ui')
    )


def elidable_end(word: object) -> bool:
    """Return whether a word's last syllable could be elided, which is how a missing elision looks.

    The record says what the scanner elided and never what the oracle elided, so an elision the
    oracle made and the scanner did not is invisible as an elision and visible only as a word the
    two sides count differently. A syllable that ends in a vowel or in `m` is one the oracle may
    have dropped, which is enough to name the class; whether it should have dropped it is the
    question the line is being read to answer.

    Args:
        word: One word of a line's record.

    Returns:
        True when the word's last syllable ends in a vowel or in `m`.
    """
    assert isinstance(word, dict)
    syllables = str(word['syllables']).split('|') if word['syllables'] else []
    if not syllables:
        return False
    letters = ''.join(char for char in syllables[-1].lower() if char.isalpha())
    return bool(letters) and (letters[-1] in VOWELS or letters[-1] == 'm')


def divergence(record: dict[str, object]) -> tuple[str, int | None]:
    """Return what opens a line's disagreement with gold, and the word it opens at.

    The first word whose marks differ is asked in turn whether an elision explains the difference,
    then whether the two sides count the word differently, then whether they disagree before its
    last syllable. A difference confined to that last syllable is left for the line to settle,
    because a word-final weight depends on the onset of the word after it.

    Args:
        record: One line's record from the scanner's JSONL.

    Returns:
        One of the keys of :data:`DIVERGENCES` with the index of the word the two sides first
        differ at, or ``settled`` and None when no word differs.
    """
    words = record['words']
    assert isinstance(words, list)
    gold = record.get('gold') or {}
    assert isinstance(gold, dict)
    theirs = gold.get('words') or []
    assert isinstance(theirs, list)
    if not words or len(theirs) != len(words):
        return 'unparsed', None
    extra = str(record.get('extra') or '')
    for index, (word, marks) in enumerate(zip(words, theirs, strict=True)):
        mine = str(word['weights'])
        if extra and index == len(words) - 1:
            # The syllable outside the template closes the line and takes the free anceps; a gold
            # line with the longer template carries it there, so it explains a count difference
            # rather than being one. The placeholder lets the count and the inner weights compare.
            mine += '?'
        if not mine:
            return 'unparsed', index
        if mine == str(marks):
            continue
        if word['elision'] is not None and len(mine) != len(marks):
            return 'elision', index
        if len(mine) == len(marks) + 1 and elidable_end(word):
            return 'elision', index
        if len(mine) != len(marks):
            return 'count', index
        if mine[:-1] != str(marks)[:-1]:
            return 'weight', index
        return 'final', index
    return 'settled', None


def pair_in_question(syllables: str, ours: int, theirs: int) -> tuple[str, str] | None:
    """Return the vowel pair a division difference turns on, and the letter after it.

    Args:
        syllables: Our division of the word, its syllables joined by ``|``.
        ours: How many syllables we made.
        theirs: How many the oracle made.

    Returns:
        The two letters whose division differs together with the letter that follows them, or None
        when the difference is not one syllable or does not fall on vowels.
    """
    if abs(ours - theirs) != 1:
        return None
    parts = [_fold(part) for part in syllables.split('|')]
    if not all(parts):
        return None
    letters = ''.join(parts)
    if ours > theirs:
        cut = 0
        for part in parts[:-1]:
            cut += len(part)
            pair = letters[cut - 1 : cut + 1]
            if len(pair) == 2 and all(char in VOWELS for char in pair):
                return pair, letters[cut + 1 : cut + 2]
        return None
    offset = 0
    for part in parts:
        if len(part) >= 2 and all(char in VOWELS for char in part):
            end = offset + len(part)
            return part, letters[end : end + 1]
        offset += len(part)
    return None


def fixed_diphthong(pair: str, following: str) -> bool:
    """Return whether a pair is a diphthong the language does not divide.

    `eu` and `ei` close with a letter that may instead be a consonant, and it is a consonant when
    a vowel follows it: the `Eu` of `Eurōque` is one syllable, but the `u` of `Euander` heads one,
    so a division that separates them there is a variant rather than an error.

    Args:
        pair: The two letters the division disagrees about.
        following: The letter after them, empty at the end of the word.

    Returns:
        True when the pair must stand as one nucleus.
    """
    if pair not in DIPHTHONGS:
        return False
    return not (pair[-1] in ('i', 'u') and following in VOWELS)


def forgiven(record: dict[str, object]) -> bool:
    """Return whether a line's only disagreement is a vowel pair the corpus divides either way.

    A word may carry a synizesis the oracle does not use, or lack one it does, and the ear does not
    hear the difference: `Trōia` with two syllables where gold has three, `cui` with two where gold
    has one. That is forgiven when it is the only disagreement in the line and the pair involved is
    not a diphthong the language insists on. The line's last position is anceps and is left out of
    the comparison, as it is everywhere else, so a line that differs only in a macron the oracle
    prints and we do not still counts as agreeing.

    Args:
        record: One line's record from the scanner's JSONL.

    Returns:
        True when every word agrees but one, and that one differs by a single syllable on a pair
        that may be divided either way.
    """
    gold = record.get('gold') or {}
    assert isinstance(gold, dict)
    theirs = gold.get('words') or []
    assert isinstance(theirs, list)
    words = record['words']
    assert isinstance(words, list)
    if not theirs or len(theirs) != len(words):
        return False
    ours_all = ''.join(str(word['weights']) for word in words)
    gold_all = ''.join(str(marks) for marks in theirs)
    if len(gold_all) == len(ours_all) + 1 and gold_all.startswith(ours_all):
        # A hypermetric line hands its last syllable to the next verse, so the oracle counts one
        # more than we do and every position we claim matches: this is a notation, not a scansion.
        return True
    variants = 0
    for index, (word, marks) in enumerate(zip(words, theirs, strict=False)):
        mine = str(word['weights'])
        last = index == len(words) - 1
        if last:
            mine, marks = mine[:-1], marks[:-1]
        if mine == marks:
            continue
        found = pair_in_question(str(word['syllables']), len(mine), len(marks))
        if found is None or fixed_diphthong(*found):
            return False
        variants += 1
    return variants == 1
