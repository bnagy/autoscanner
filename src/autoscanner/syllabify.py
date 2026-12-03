"""Candidate syllable divisions for a word, as a lattice.

A division says where one syllable ends and the next begins. Which consonants attach to
which side matters less than how many syllables there are: the metre counts syllables, and
only the last two or three codas bear on rhyme. The lattice therefore offers every division
the rules allow, ranked by cost, and lets the decoder choose.

The rules are Allen, Vox Latina, 2nd edn (2004), ch. 6, pp. 89-90: a single consonant between
vowels goes with the following syllable, of a group of consonants at least the first closes the
preceding syllable, and a plosive plus a liquid may go either way. Allen's own caveat, that these
rules fix quantity rather than the exact boundary, is why the boundary is ranked and not decided.

A digraph that stands for one consonant counts as one consonant for division: ``ph``, ``th`` and
``ch`` are the aspirated plosives of Greek, single sounds written with two letters (Allen, p. 40),
and Greek zeta is a double consonant written with one letter, which the ``double`` table handles.

Nothing here reads the character a letter was printed as. The input is a normalised word, which
has already normalised ``v`` to ``u``, ``j`` to ``i``, and Greek script to Latin letters, so a text
that does not distinguish a pair divides the same way as one that does.
"""

from __future__ import annotations

import json
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from itertools import pairwise, product
from pathlib import Path

from autoscanner.orthography import NormalisedWord, OrthographyProfile
from autoscanner.text import VOWELS, is_foreign_letter

#: The largest lattice any word may produce. No word in the corpus comes near it; it exists
#: so that a rule error cannot turn into an unbounded search downstream.
MAX_DIVISIONS = 64

#: Consonants that a liquid may follow into one onset, for the mute-cum-liquid licence.
STOPS = frozenset('bcdfgpt')
LIQUIDS = frozenset('lr')

#: What the decoder charges for closing a syllable with a run of consonants the corpus does not.
#:
#: The boundary rule prefers the corpus's own split of a run it knows and falls back to the longest
#: attested onset for one it does not, but nothing priced the fallback: `obruimur` read `obr|ui|mur`
#: closes the first syllable with `br`, a run the corpus puts in the onset 84% of the time, and the
#: fallback charged nothing because `bru` is not a run the corpus has. The table in
#: `artefacts/clusters-corpus` records every run at every cut, and a cut is charged in proportion to
#: the share of the run the corpus gives it: nothing for the cut the corpus uses, the whole of
#: `CLUSTER_MAX_COST` for one it never uses.
CLUSTER_MAX_COST = 20


class RulesError(Exception):
    """A rules file omits something the loader refuses to guess."""


@dataclass(frozen=True, slots=True)
class SyllableRules:
    """What the rules allow, and what the less usual reading costs."""

    name: str
    onsets: frozenset[str]
    indivisible: tuple[str, ...]
    doubles: frozenset[str]
    singles: frozenset[str]
    muta_cum_liquida: str
    consonantal_cost: int
    vocalic_cost: int
    clusters: Mapping[str, tuple[int, ...]]
    evidence: Mapping[str, str]

    def is_onset(self, cluster: str) -> bool:
        """Return whether *cluster* can begin a syllable.

        Args:
            cluster: A string of consonants, possibly empty.

        Returns:
            True if the cluster is attested, or is the empty onset.
        """
        return cluster == '' or cluster in self.onsets


@dataclass(frozen=True, slots=True)
class Division:
    """One legal division, with the role each letter was resolved to.

    ``cuts`` says where each syllable after the first starts, and ``roles`` says which letters
    were read as nuclei; a ``u`` or ``i`` before a vowel is one or the other, and the division
    records which reading it took.
    """

    cuts: tuple[int, ...]
    roles: tuple[str, ...]
    cost: int
    rules: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class WordLattice:
    """Every division of one word that the rules allow, cheapest first."""

    word: NormalisedWord
    divisions: tuple[Division, ...]
    notes: tuple[str, ...]


def _text(entry: Mapping[str, object], key: str, where: str) -> str:
    """Return *entry[key]* as text, or raise.

    Args:
        entry: One table from the rules file.
        key: The field that must be present.
        where: A description of the table, for the error message.

    Returns:
        The value of the field.

    Raises:
        RulesError: If the field is missing.
    """
    if key not in entry:
        raise RulesError(f'{where} has no {key!r}')
    return str(entry[key])


def _integer(entry: Mapping[str, object], key: str, where: str) -> int:
    """Return *entry[key]* as an integer, or raise.

    Args:
        entry: One table from the rules file.
        key: The field that must be present and integral.
        where: A description of the table, for the error message.

    Returns:
        The value of the field.

    Raises:
        RulesError: If the field is missing or is not an integer.
    """
    if key not in entry:
        raise RulesError(f'{where} has no {key!r}')
    value = entry[key]
    if not isinstance(value, int) or isinstance(value, bool):
        raise RulesError(f'{where} has a non-integer {key!r}: {value!r}')
    return value


def load_rules(path: Path) -> SyllableRules:
    """Read a rules file.

    The onset inventory, the indivisible clusters and the mute-cum-liquid policy are data,
    because each is a claim about a corpus rather than a law of Latin, and each carries the
    count that justifies it.

    Args:
        path: The TOML file to read.

    Returns:
        The rules it describes.

    Raises:
        RulesError: If a table is missing a required field.
    """
    data = tomllib.loads(path.read_text(encoding='utf-8'))
    if not data:
        raise RulesError(f'{path} is empty')
    boundary: Mapping[str, object] = data.get('boundary', {})
    ambiguous: Mapping[str, object] = data.get('ambiguous', {})
    onsets = frozenset(_text(entry, 'letters', 'an onset') for entry in data.get('onset', []))
    indivisible = tuple(
        _text(entry, 'letters', 'an indivisible cluster') for entry in data.get('indivisible', [])
    )
    doubles = frozenset(
        _text(entry, 'letters', 'a double consonant') for entry in data.get('double', [])
    )
    singles = frozenset(
        _text(entry, 'letters', 'a single sound') for entry in data.get('single', [])
    )
    clusters = {
        _text(entry, 'letters', 'a cluster'): (
            _integer(entry, 'coda', 'a cluster'),
            *([_integer(entry, 'also', 'a cluster')] if 'also' in entry else []),
        )
        for entry in data.get('cluster', [])
    }
    return SyllableRules(
        name=str(boundary.get('name', path.stem)),
        onsets=onsets | frozenset(indivisible),
        indivisible=indivisible,
        doubles=doubles,
        singles=singles,
        muta_cum_liquida=_text(boundary, 'muta_cum_liquida', 'the boundary table'),
        consonantal_cost=_integer(ambiguous, 'consonantal_cost', 'the ambiguity table'),
        vocalic_cost=_integer(ambiguous, 'vocalic_cost', 'the ambiguity table'),
        clusters=clusters,
        evidence={
            'muta_cum_liquida': _text(boundary, 'source', 'the boundary table'),
            'ambiguous': _text(ambiguous, 'source', 'the ambiguity table'),
        },
    )


def roles(word: NormalisedWord) -> tuple[str, ...]:
    """Classify each letter as a vowel, a consonant, or a letter whose role is open.

    ``u`` after ``q`` belongs to the ``qu`` before it, which no gold boundary ever divides.
    A ``u`` or ``i`` before a vowel — including the ``u`` of ``gu`` — may be a nucleus or a
    glide, and that is the one place where the syllable count is open.

    Args:
        word: The normalised word.

    Returns:
        One role per letter: ``vowel``, ``consonant`` or ``ambiguous``.
    """
    chars = word.normalised
    out: list[str] = []
    for index, char in enumerate(chars):
        following = chars[index + 1] if index + 1 < len(chars) else ''
        previous = chars[index - 1] if index else ''
        part_of_qu = char == 'u' and previous == 'q'
        if char not in VOWELS or part_of_qu:
            out.append('consonant')
        elif char in 'iu' and following in VOWELS:
            out.append('ambiguous')
        else:
            out.append('vowel')
    return tuple(out)



def _resolutions(
    sequence: tuple[str, ...], rules: SyllableRules
) -> list[tuple[tuple[str, ...], int, tuple[str, ...]]]:
    """Return every way of settling the letters whose role is open.

    Args:
        sequence: One role per letter, from :func:`roles`.
        rules: The rules in force, which price each reading.

    Returns:
        Each resolution with its cost and the rules it used.
    """
    open_positions = [index for index, role in enumerate(sequence) if role == 'ambiguous']
    out: list[tuple[tuple[str, ...], int, tuple[str, ...]]] = []
    for choices in product(('consonant', 'vowel'), repeat=len(open_positions)):
        resolved = list(sequence)
        cost = 0
        tags: list[str] = []
        for index, choice in zip(open_positions, choices, strict=True):
            resolved[index] = choice
            if choice == 'consonant':
                cost += rules.consonantal_cost
                tags.append('glide')
            else:
                cost += rules.vocalic_cost
        out.append((tuple(resolved), cost, tuple(tags)))
    return out


def _groupings(
    positions: tuple[int, ...],
    chars: str,
    long_flags: tuple[bool, ...],
    profile: OrthographyProfile,
) -> list[tuple[tuple[tuple[int, ...], ...], int, tuple[str, ...]]]:
    """Return every way of grouping the vowels of a word into nuclei.

    Adjacent vowels may join into one nucleus or stay apart, and the profile prices the
    choice; a macron on either element makes the joined reading dearer, because a long vowel
    does not begin a diphthong.

    Args:
        positions: The letter indices of the vowels, ascending.
        chars: The normalised letters.
        long_flags: Whether each letter was printed long.
        profile: The profile whose nucleus costs apply.

    Returns:
        Each grouping as nuclei, with its cost and the joins it used.
    """
    if not positions:
        return [((), 0, ())]
    head, rest = positions[0], positions[1:]
    out: list[tuple[tuple[tuple[int, ...], ...], int, tuple[str, ...]]] = []
    paired = bool(rest) and rest[0] == head + 1
    pair = chars[head] + chars[rest[0]] if paired else ''
    if paired:
        marked = long_flags[head] or long_flags[rest[0]]
        join_cost = profile.join_cost(pair) + (1 if marked else 0)
        split_cost = 1 if profile.join_cost(pair) == 0 else 0
    for nuclei, cost, tags in _groupings(rest, chars, long_flags, profile):
        out.append((((head,), *nuclei), cost + (split_cost if paired else 0), tags))
    if paired:
        for nuclei, cost, tags in _groupings(rest[1:], chars, long_flags, profile):
            out.append(
                (((head, rest[0]), *nuclei), cost + join_cost, (*tags, f'join:{pair}'))
            )
    return out


@dataclass(frozen=True, slots=True)
class ClusterCut:
    """One cut of a run of consonants, as the corpus divides it."""

    letters: str
    coda: int
    tokens: int
    uses: int
    source: str = ''

    @property
    def share(self) -> float:
        """Return the share of the run's tokens that put this many letters in the coda.

        Returns:
            The share, or nothing when the corpus has no tokens for the run.
        """
        return self.uses / self.tokens if self.tokens else 0.0


class ClustersError(Exception):
    """A clusters artefact omits something the loader refuses to guess."""


class Clusters:
    """What the corpus does with each run of consonants, and what a cut of it costs."""

    def __init__(self, entries: Mapping[tuple[str, int], ClusterCut]) -> None:
        """Store the table.

        Args:
            entries: One entry per run and cut.
        """
        self.entries = dict(entries)

    def of(self, letters: str, coda: int) -> ClusterCut | None:
        """Return the corpus's record of one cut.

        Args:
            letters: The run of consonants.
            coda: How many of its letters the coda takes.

        Returns:
            The entry, or None when the corpus has no tokens for the cut.
        """
        return self.entries.get((letters, coda))

    def cost(self, letters: str, coda: int) -> int:
        """Return what leaving *coda* consonants of *letters* in the coda costs.

        Args:
            letters: The run of consonants.
            coda: How many of its letters the coda takes.

        Returns:
            The price, in proportion to the share of the run the corpus gives that cut; the whole
            of `CLUSTER_MAX_COST` for a run or a cut the corpus never uses.
        """
        entry = self.of(letters, coda)
        if entry is None:
            return CLUSTER_MAX_COST
        return round(CLUSTER_MAX_COST * (1 - entry.share))

    @classmethod
    def load(cls, path: Path) -> Clusters:
        """Return the table an artefact directory holds.

        Args:
            path: The directory holding ``clusters.jsonl``.

        Returns:
            The table.

        Raises:
            ClustersError: If a record is malformed or a cut repeats.
        """
        entries: dict[tuple[str, int], ClusterCut] = {}
        source = path / 'clusters.jsonl'
        if not source.exists():
            return cls(entries={})
        with source.open(encoding='utf-8') as handle:
            for number, raw in enumerate(handle, start=1):
                record = json.loads(raw)
                try:
                    cut = ClusterCut(
                        letters=str(record['letters']),
                        coda=int(record['coda']),
                        tokens=int(record['tokens']),
                        uses=int(record['uses']),
                        source=str(record.get('source') or ''),
                    )
                except (KeyError, TypeError, ValueError) as error:
                    raise ClustersError(f'{source}:{number} is malformed: {raw!r}') from error
                key = (cut.letters, cut.coda)
                if key in entries:
                    raise ClustersError(f'{source}:{number} repeats {cut.letters!r}')
                entries[key] = cut
        return cls(entries=entries)


def _boundary_choices(span: str, rules: SyllableRules) -> list[tuple[int, int, str]]:
    """Return the ways of sharing a run of consonants between two syllables.

    Allen's first rule (*Vox Latina*, 2nd edn, 2004, p. 89) is that at least the first
    consonant of a group closes the preceding syllable; how many more is not fixed, so where
    the corpus has seen the cluster its own convention decides and costs 0, and the runner-up
    reading follows at cost 1. A cluster the corpus has never shown falls back to the longest
    attested onset. A plosive plus liquid is the case Allen treats as free either way (pp.
    89-90), which is why both readings are present and why the corpus's preference, 43,729 to
    1,520, ranks the whole group first.

    A digraph in the ``single`` table stands for one consonant and is divided as one: the whole
    digraph begins the next syllable or closes the previous one. The reading that splits it is
    kept at cost 1, because gold uses it where a compound divides there, as in ``post|hāc``.
    That table is consulted before the cluster table for the reason the ``double`` table is: a
    two-letter span is also a cluster span, and the narrower rule is the true one.

    Args:
        span: The consonants between two nuclei, possibly empty.
        rules: The rules in force.

    Returns:
        Each option as onset length, cost and a tag.
    """
    if len(span) == 1 and span in rules.doubles:
        # Two consonants written as one: the first closes the syllable, as if expanded.
        return [(0, 0, f'double:{span}'), (1, 1, f'onset:{span}')]
    if span in rules.singles:
        # Two letters written for one consonant: it heads the next syllable, or closes this one.
        # The reading that splits the digraph stays in the lattice, since gold uses it for a
        # compound whose grammar divides there.
        return [
            (len(span), 0, f'onset:{span}'),
            (len(span) - 1, 1, f'split:{span}'),
            (0, 1, f'coda:{span}'),
        ]
    if span and span in rules.clusters:
        return [
            (len(span) - coda, 0 if rank == 0 else 1, f'split:{span}={coda}')
            for rank, coda in enumerate(rules.clusters[span])
        ]
    best = 0
    for length in range(min(len(span), 3), 0, -1):
        if span[-length:] in rules.onsets:
            best = length
            break
    options = [(best, 0, f'onset:{span[len(span) - best :]}')]
    if len(span) == 1 and best == 1:
        options.append((0, 1, f'coda_first:{span}'))
    return options


def _boundary_options(
    span: str, rules: SyllableRules, clusters: Clusters | None = None
) -> list[tuple[int, int, str]]:
    """Return the ways of sharing a run of consonants, with what each cut costs the corpus.

    The choices themselves come from :func:`_boundary_choices`, which says where a consonant may
    stand. What *clusters* adds is the price of a coda the corpus does not close a syllable with: a
    run of two or more consonants left in the coda is charged in proportion to how rarely the corpus
    shares the run that way, and the reading that leaves the whole run in the onset is the one the
    corpus uses and is not charged. `obruimur` read `obr|ui|mur` leaves `br` in the coda, which the
    corpus does in sixteen tokens of a hundred, while the reading it prefers, `ob|ru|i|mur`, leaves
    one consonant in the coda and is not charged.

    Args:
        span: The consonants between two nuclei.
        rules: The rules in force.
        clusters: The corpus's record of each run's cuts, or None to price nothing.

    Returns:
        Each option as onset length, cost and a tag.
    """
    options = _boundary_choices(span, rules)
    if clusters is None or not span:
        return options
    out = []
    for onset, cost, tag in options:
        coda = len(span) - onset
        if coda >= 2:
            cost += clusters.cost(span, coda)
        out.append((onset, cost, tag))
    return out



def _keep(
    found: dict[tuple[int, ...], tuple[int, tuple[str, ...], tuple[str, ...]]],
    cuts: tuple[int, ...],
    cost: int,
    tags: tuple[str, ...],
    resolved: tuple[str, ...],
) -> None:
    """Record a division if it is new or cheaper than the one already known.

    Args:
        found: The divisions gathered so far, keyed by their cuts.
        cuts: The division to record.
        cost: What it costs.
        tags: The rules it used.
        resolved: The role each letter was resolved to.
    """
    known = found.get(cuts)
    if known is None or cost < known[0]:
        found[cuts] = (cost, tags, resolved)


def divisions(
    word: NormalisedWord,
    profile: OrthographyProfile,
    rules: SyllableRules,
    clusters: Clusters | None = None,
) -> WordLattice:
    """Return every division of *word* the rules allow, cheapest first.

    The enumeration is over the three things that are open: whether each ``u`` or ``i``
    before a vowel is a glide or a nucleus, how the vowels group into nuclei, and where each
    run of consonants is shared. Each choice has a cost, the costs add, and the result is the
    lattice the decoder will search.

    Args:
        word: The normalised word.
        profile: The profile whose nucleus costs apply.
        rules: The rules in force.
        clusters: The corpus's record of each run of consonants, which prices a coda.

    Returns:
        The lattice, with a note when it is empty or truncated.
    """
    chars = word.normalised
    if not chars:
        foreign = any(is_foreign_letter(char) for char, _ in word.dropped)
        note = 'non_latin_script' if foreign else 'no_letters'
        return WordLattice(word=word, divisions=(), notes=(note,))
    roles_of_letters = roles(word)
    if 'vowel' not in roles_of_letters and 'ambiguous' not in roles_of_letters:
        return WordLattice(word=word, divisions=(), notes=('no_nucleus',))
    long_flags = tuple(letter.long for letter in word.letters)
    found: dict[tuple[int, ...], tuple[int, tuple[str, ...], tuple[str, ...]]] = {}
    for resolved, role_cost, role_tags in _resolutions(roles_of_letters, rules):
        positions = tuple(index for index, role in enumerate(resolved) if role == 'vowel')
        if not positions:
            continue
        for nuclei, nucleus_cost, nucleus_tags in _groupings(
            positions, chars, long_flags, profile
        ):
            tags = (*role_tags, *nucleus_tags)
            base_cost = role_cost + nucleus_cost
            if len(nuclei) == 1:
                _keep(found, (), base_cost, tags, resolved)
                continue
            options = [
                _boundary_options(chars[left[-1] + 1 : right[0]], rules, clusters)
                for left, right in pairwise(nuclei)
            ]
            for combination in product(*options):
                cost = base_cost + sum(option[1] for option in combination)
                cuts = tuple(
                    right[0] - option[0]
                    for right, option in zip(nuclei[1:], combination, strict=True)
                )
                _keep(
                    found,
                    cuts,
                    cost,
                    (*tags, *(option[2] for option in combination)),
                    resolved,
                )
    if not found:
        return WordLattice(word=word, divisions=(), notes=('no_legal_division',))
    ordered = sorted(found.items(), key=lambda item: (item[1][0], item[0]))
    truncated = len(ordered) > MAX_DIVISIONS
    lattice = tuple(
        Division(cuts=cuts, roles=value[2], cost=value[0], rules=value[1])
        for cuts, value in ordered[:MAX_DIVISIONS]
    )
    notes = ('truncated',) if truncated else ()
    return WordLattice(word=word, divisions=lattice, notes=notes)


def syllables(word: NormalisedWord, division: Division) -> tuple[str, ...]:
    """Return the syllables of a division, as normalised letters.

    Args:
        word: The normalised word the division belongs to.
        division: One of the word's divisions.

    Returns:
        The syllables, in order, without macra and normalised.
    """
    cuts = (0, *division.cuts, len(word.letters))
    return tuple(
        ''.join(letter.char for letter in word.letters[start:end])
        for start, end in pairwise(cuts)
    )


def spans(word: NormalisedWord, division: Division) -> tuple[tuple[int, int], ...]:
    """Return each syllable's span in the printed word.

    Args:
        word: The normalised word the division belongs to.
        division: One of the word's divisions.

    Returns:
        One ``(start, end)`` pair per syllable, tiling the word.
    """
    cuts = (0, *division.cuts, len(word.letters))
    return tuple(
        (word.letters[start].start, word.letters[end - 1].end)
        for start, end in pairwise(cuts)
    )

