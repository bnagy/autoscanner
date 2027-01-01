"""The language reader: the divisions, weights and options a word offers, for every meter.

The language layer is the same wherever a line is scanned: the lattice's divisions, the lengths the
lexicon and the corrections state, the position rules and the phonotactics that settle a coda are
read here. The meter layer is separate: `meter.py` states the template and `scanner.py` composes
these options against it. Nothing here knows a meter, and nothing here reads a line.

Three phenomena take a syllable out of the sequence. All three are inferred from the text rather
than read from gold, because gold's marks are one opinion and this project may disagree.

``standard``
    a word-final vowel, or a vowel and ``m``, is lost before a word beginning with a vowel or
    ``h``, and the consonants that stood before it close the preceding syllable.
``prodelision``
    the initial vowel of ``est`` or ``es`` is lost after an elidable word, so the host keeps its
    own vowel and the letters of ``st`` close it.
``enclitic``
    the same loss in a word ending in ``-que``, kept apart because the word break it stands at
    is claimed not to disappear with it.

All 5,405 elisions gold records in the Aeneid are the word's last syllable, whose nucleus is one
of ``a``, ``e``, ``i``, ``o`` and ``u`` optionally followed by ``m``, before a word beginning with
a vowel (5,028) or ``h`` (377); measured 2026-12-01 from the artefact. That is the rule
implemented here, so the three types differ in what they say about the word break rather than in
what they take out of the line.

The one part of the context a word cannot see for itself is the weight of its last syllable, which
depends on the consonants that follow it. A reading therefore leaves the last weight open, and the
search carries whether the word after a word is expected to leave no syllable behind: a word that
elides still hands the preceding syllable its own consonants, and a word fully elided hands on the
consonants that remain.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import audit
from accusative_is import AccusativeIsLexicon
from collatinus_source import CollatinusLexicon, default_lookup
from corrections import CorrectedLexicon, Corrections
from divisions import Divisions, StatedDivisions
from finals import Finals, FinalsLexicon
from grammar import Cases, Informed
from lattice import (
    CONSONANT,
    VOWEL,
    Elided,
    Elision,
    Licence,
    Option,
    Reading,
    Split,
    Token,
    _elidable,
    _following,
    _kind,
    _OneWord,
    _runs,
    _silence,
    _silence_owed,
    _text,
    _texts,
    _vowel_slots,
    _weights,
    load_compressions,
    load_licences,
    opens_consonantally,
)
from lemma_final import LemmaFinalLexicon, LemmaSupportLexicon
from lemma_shares import LemmaShares
from lexicon_rules import LexiconRules
from positions import Positions
from prefixes import PrefixedLexicon, Prefixes
from quantities import CENTRE, CHARGE, GATE, STEEPNESS, Curve, Quantities, Shape, StatedLexicon

from autoscanner import clitics as enclitics
from autoscanner import prices
from autoscanner.clitics import load_clitics
from autoscanner.counts import (
    COUNTS_NAME,
    SCANSIONS_NAME,
    Count,
    Counts,
    Scansions,
    cuts_of,
)
from autoscanner.model import Weight
from autoscanner.nuclei import Nuclei, NucleusChoice
from autoscanner.orthography import (
    KB_ROOT,
    NormalisedWord,
    OrthographyProfile,
    OrthographyProfiles,
    load_profile,
    normalise,
)
from autoscanner.quantity import (
    Length,
    Lexicon,
    NucleusKind,
    PositionRules,
    Weighting,
    WeightReading,
    load_position_rules,
    rank_of,
    weight_options,
    weightings,
)
from autoscanner.quantity import (
    Reading as Evidence,
)
from autoscanner.roles import Roles
from autoscanner.syllabify import (
    Clusters,
    Division,
    SyllableRules,
    divisions,
    load_rules,
    roles,
)
from autoscanner.text import VOWELS


def slug(work: str) -> str:
    """Return a work's name as a file name that reads plainly.

    Args:
        work: The work, as the gold corpus names it.

    Returns:
        The name in lower case, its words joined by one hyphen each.
    """
    return '-'.join(work.lower().split())


@dataclass(frozen=True)
class ReaderSettings:
    """What a run reads, and which priced tables the reader carries.

    Every field names either an artefact to read or a price some wrapper charges. A driver sets
    the ones its measurement uses and leaves the rest, so the chain is assembled once here and
    a run that turns a table on or off says so in its settings rather than in its own copy of the
    code. The standard chain carries the rules and corrections layers; a run that ablates one sets
    it False. `counts` and `names` are merged in that order, because a form's count is taken from
    the work's own table where one exists and from the corpus table otherwise.
    """

    lexicon: Path
    counts: Path | None = None
    names: Path | None = None
    clusters: Path | None = None
    nuclei: Path | None = None
    roles: Path | None = None
    finals: Path | None = None
    quantities: Path | None = None
    charge: float = CHARGE
    gate: float = GATE
    final: bool = True
    shape: Shape = Shape.RAMP
    centre: float = CENTRE
    steepness: float = STEEPNESS
    shifted: bool = False
    rules: bool = True
    corrections: bool = True
    cases: Cases | None = None
    case_charge: int = 0
    lemma_charge: int = 0
    lemma_final_charge: float = prices.LEMMA_FINAL_COST
    lemmas: Path | None = None
    entails: bool = True
    strict_onsets: bool = False
    soft_position: int = 0
    #: Whether a final long syllable may be shortened before a following vowel (stichic hexameter).
    correption: bool = False
    #: What a noun `-is` genitive pays to be read as an archaic `-īs` accusative plural.
    accusative_is_charge: float = prices.ACCUSATIVE_IS_COST
    #: The external `collatinus-lookup` executable, when the run carries Collatinus.
    collatinus_lookup: Path | None = None


#: The corpus table an artefact name falls back to when the work has no table of its own.
CORPUS_TABLES: dict[str, str] = {
    'counts': 'counts-aeneid',
    'names': 'names-aeneid',
    'clusters': 'clusters-corpus',
    'nuclei': 'nuclei-corpus',
    'quantities': 'quantities-corpus',
    'lemmas': 'lemmas-corpus',
}


def _table(name: str, work: str | None, chosen: Path | None, skipped: set[str]) -> Path | None:
    """Return the table a run reads, or None when it is skipped or absent.

    Args:
        name: The artefact name, as ``CORPUS_TABLES`` keys it.
        work: The work being scanned, or None for a run over many works.
        chosen: The table the run named, which stands in for the default when it is not None.
        skipped: The artefact names the run was told to ignore.

    Returns:
        The work's own table when it exists, the corpus table otherwise, or None.
    """
    if name in skipped:
        return None
    if chosen is not None:
        return chosen
    if work is not None:
        own = Path('artefacts') / f'{name}-{slug(work)}'
        if own.exists():
            return own
    corpus = Path('artefacts') / CORPUS_TABLES[name]
    return corpus if corpus.exists() else None


def settings_for(
    *,
    lexicon: Path,
    work: str | None,
    skipped: set[str],
    counts: Path | None = None,
    names: Path | None = None,
    clusters: Path | None = None,
    nuclei: Path | None = None,
    roles: Path | None = None,
    finals: Path | None = None,
    quantities: Path | None = None,
    charge: float = CHARGE,
    gate: float = GATE,
    final: bool = True,
    shape: Shape = Shape.RAMP,
    centre: float = CENTRE,
    steepness: float = STEEPNESS,
    shifted: bool = False,
    cases: Cases | None = None,
    case_charge: int = 0,
    lemma_charge: int = 0,
    lemma_final_charge: float = prices.LEMMA_FINAL_COST,
    lemmas: Path | None = None,
    entails: bool = True,
    strict_onsets: bool = False,
    soft_position: int = 0,
    correption: bool = False,
    accusative_is_charge: float | None = None,
    collatinus_lookup: Path | None = None,
) -> ReaderSettings:
    """Return the settings every driver hands the shared reader.

    The chain is the same for every meter: the rules and corrections layers are on, the work's own
    counts and names are read where they exist, and the corpus tables stand in where they do not.
    The live Collatinus source is included when a lookup executable can be found, unless
    ``collatinus`` is in *skipped*.

    Args:
        lexicon: The lexicon artefact.
        work: The work being scanned, or None for a run over many works.
        skipped: The artefact names the run was told to ignore.
        counts: The counts table the run named, or None to resolve the default.
        names: The names table the run named, or None to resolve the default.
        clusters: The clusters table the run named, or None to resolve the default.
        nuclei: The nuclei table the run named, or None to resolve the default.
        roles: The roles table the run named, or None to leave the role price flat.
        finals: The finals table the run named, or None to leave the final position unpriced.
        quantities: The quantity table the run named, or None to resolve the default.
        charge: What a reading pays for contradicting the quantity record.
        gate: The minority share above which the quantity ramp prices nothing.
        final: Whether the quantity table prices a word's last syllable.
        shape: The curve the quantity price uses.
        centre: Where the sigmoid's inflection sits.
        steepness: How sharply the sigmoid turns.
        shifted: Whether the sigmoid reads the excess over even.
        cases: The case table the syntax wrapper reads, or None for no wrapper.
        case_charge: What a reading pays for contradicting the case table.
        lemma_charge: What a reading pays for stating a lemma the parse contradicts.
        lemma_final_charge: What a lone lemma's final vowel costs when made long.
        lemmas: The lemma-share table the final-vowel view reads, or None to resolve the default.
        entails: Whether each reading pays what its structures entail.
        strict_onsets: Whether a Latin word may begin only with an onset the inventory lists.
        soft_position: What a run pays to read through a position one of whose consonants is a
            continuant, or 0 to forbid the reading; a driver that offers it per shape sets the
            reader's amount itself.
        correption: Whether a final long syllable may be shortened before a following vowel; the
            stichic hexameter driver enables it and the others leave it off.
        accusative_is_charge: What a noun `-is` genitive pays to be read as an archaic `-īs`
            accusative plural, or None to use the price table's current amount.
        collatinus_lookup: The external `collatinus-lookup` executable, or None to discover the
            local lookup unless ``collatinus`` is in *skipped*.

    Returns:
        The settings the shared reader is built from.
    """
    if collatinus_lookup is None and 'collatinus' not in skipped:
        collatinus_lookup = default_lookup()
    return ReaderSettings(
        accusative_is_charge=(
            prices.ACCUSATIVE_IS_COST
            if accusative_is_charge is None
            else accusative_is_charge
        ),
        lexicon=lexicon,
        collatinus_lookup=collatinus_lookup,
        counts=_table('counts', work, counts, skipped),
        names=_table('names', work, names, skipped),
        clusters=_table('clusters', work, clusters, skipped),
        nuclei=_table('nuclei', work, nuclei, skipped),
        roles=None if 'roles' in skipped else roles,
        finals=None if 'finals' in skipped else finals,
        quantities=_table('quantities', work, quantities, skipped),
        charge=charge,
        gate=gate,
        final=final,
        shape=shape,
        centre=centre,
        steepness=steepness,
        shifted=shifted,
        rules=True,
        corrections=True,
        cases=cases,
        case_charge=case_charge,
        lemma_charge=lemma_charge,
        lemma_final_charge=lemma_final_charge,
        lemmas=_table('lemmas', work, lemmas, skipped),
        entails=entails,
        strict_onsets=strict_onsets,
        soft_position=soft_position,
        correption=correption,
    )


def _stems_of(lexicon: Lexicon) -> dict[str, str]:
    """Return the stem prefix of each Wiktionary lemma and part of speech.

    The stem is the longest common prefix of the forms the Wiktionary inflection table holds for
    that lemma and part of speech, after alternative-only spellings are left out. Entries with
    fewer than two forms, no shared prefix, or fewer than two stem vowels contribute no stem;
    the vowel floor excludes degenerate prefixes such as `rus -> ru` and `unguo -> un`.

    Args:
        lexicon: The lexicon artefact whose forms are read.

    Returns:
        Stem prefixes keyed by lowercased lemma and part of speech, joined with ``|``.
    """
    groups: dict[str, set[str]] = {}
    for key, readings in lexicon.entries.items():
        for reading in readings:
            if reading.source != 'wiktionary':
                continue
            tags = reading.tags
            if tags == ('alternative',):
                continue
            if 'alternative' in tags and key != reading.lemma.lower():
                continue
            name = f'{reading.lemma.lower()}|{reading.pos.lower()}'
            groups.setdefault(name, set()).add(key)
    out: dict[str, str] = {}
    for name, forms in groups.items():
        if len(forms) < 2:
            continue
        ordered = sorted(forms)
        first, last = ordered[0], ordered[-1]
        end = 0
        while end < len(first) and end < len(last) and first[end] == last[end]:
            end += 1
        stem = first[:end]
        if sum(1 for char in stem if char in 'aeiouy') >= 2:
            out[name] = stem
    return out


def reader(settings: ReaderSettings) -> tuple[Reader, Informed | None]:
    """Return the reader a run scans with, and the wrapper that reads the syntax, if any.

    Args:
        settings: The artefacts to read and the tables and prices to carry.

    Returns:
        The reader, with the corpus's clusters and nuclei where the run names them, and the
        wrapper that prices a reading against the syntax when one was asked for.
    """
    profiles = OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )
    entries: dict[str, Count] = {}
    if settings.names is not None:
        entries.update(Counts.load(settings.names / COUNTS_NAME).entries)
    if settings.counts is not None:
        entries.update(Counts.load(settings.counts / COUNTS_NAME).entries)
    base_lexicon = Lexicon.load(settings.lexicon / 'lexicon.jsonl')
    stems = _stems_of(base_lexicon)
    settled: object = base_lexicon
    weight_source = (
        CollatinusLexicon(settings.collatinus_lookup)
        if settings.collatinus_lookup is not None
        else None
    )
    if settings.rules:
        settled = LexiconRules(settled)
    prefix_path = KB_ROOT / 'quantity' / 'prefixes.toml'
    if prefix_path.exists():
        settled = PrefixedLexicon(settled, Prefixes.load(prefix_path))
    shares = LemmaShares.load(settings.lemmas) if settings.lemmas is not None else None
    if settings.lemma_final_charge:
        settled = LemmaFinalLexicon(settled, settings.lemma_final_charge, shares)
    if shares is not None:
        settled = LemmaSupportLexicon(settled, shares, prices.LEMMA_SHARE_COST)
    if settings.quantities is not None:
        curve = Curve(
            shape=settings.shape,
            scale=settings.charge,
            gate=settings.gate,
            centre=settings.centre,
            steepness=settings.steepness,
            shifted=settings.shifted,
        )
        settled = StatedLexicon(
            settled, Quantities.load(settings.quantities), curve, settings.final
        )
    known: object = settled
    if settings.corrections:
        known = CorrectedLexicon(
            settled,
            Corrections.load(KB_ROOT / 'exceptions.toml'),
        )
    known = AccusativeIsLexicon(known, settings.accusative_is_charge)
    if settings.finals is not None:
        known = FinalsLexicon(known, Finals.load(settings.finals))
    informed = None
    if settings.cases is not None:
        informed = Informed(
            inner=known, cases=settings.cases, charge=settings.case_charge,
            lemma_charge=settings.lemma_charge,
        )
        known = informed
    scan_reader = Reader(
        profiles,
        load_rules(KB_ROOT / 'syllabify' / 'latin.toml'),
        load_position_rules(KB_ROOT / 'quantity' / 'position.toml'),
        known,
        StatedDivisions(
            Counts(entries=entries),
            Divisions.load(KB_ROOT / 'exceptions.toml'),
        ),
        load_clitics(KB_ROOT / 'clitics' / 'latin.toml'),
        load_compressions(KB_ROOT / 'exceptions.toml'),
        Positions.load(KB_ROOT / 'exceptions.toml'),
        nuclei=Nuclei.load(settings.nuclei) if settings.nuclei is not None else None,
        clusters=(
            Clusters.load(settings.clusters) if settings.clusters is not None else None
        ),
        roles=Roles.load(settings.roles) if settings.roles is not None else None,
        entails=settings.entails,
        strict_onsets=settings.strict_onsets,
        soft_position=settings.soft_position,
        correption=settings.correption,
        scansions=(
            Scansions.load(settings.names / SCANSIONS_NAME) if settings.names is not None else None
        ),
        licences=load_licences(KB_ROOT / 'exceptions.toml'),
        weight_source=weight_source,
        stems=stems,
    )
    return scan_reader, informed


def starts_of(token: Token, reading: Reading) -> str | None:
    """Return what a reading makes of a word-initial `i` or `u`, when the word has one.

    Args:
        token: The word the reading belongs to.
        reading: The reading whose first syllable is asked about.

    Returns:
        ``vowel`` when the letter is the first syllable's nucleus, ``consonant`` when it heads

        that syllable, and None when the word does not begin with such a letter.
    """
    if not reading.syllables or token.letters[:1] not in ('i', 'u'):
        return None
    return VOWEL if reading.syllables[0].nucleus.places[:1] == (0,) else CONSONANT


def _stated_long(letters: str, evidence: Sequence[Evidence]) -> frozenset[int]:
    """Return the vowel letters some reading of a word states are long.

    A text scanned in earnest carries no macra, so the only macron a run can know is the one its
    dictionary spells. One source stating a vowel long is enough: a mark is evidence of length, and
    a source that prints nothing has said nothing, so its silence does not weigh against it. A pair
    of adjacent vowels with a long letter in it is therefore not one nucleus, since a diphthong's
    letters are not separately long -- and two longs in one pair settle it twice over.

    Ablated 2026-12-13: without the inference the Aeneid agrees on six fewer lines and Seneca's
    `ia6g` on two, and the Epodes do not move; with the join surcharge off as well the Aeneid is no
    worse, so the two are one rule's evidence and its price.

    Args:
        letters: The word's normalised letters.
        evidence: The lexicon's readings for it.

    Returns:
        The letter indices some reading states are long.
    """
    if not evidence:
        return frozenset()
    slots: list[int] = []
    for index, char in enumerate(letters):
        if char in VOWELS and not (char == 'u' and index and letters[index - 1] == 'q'):
            slots.append(index)
    out = []
    for ordinal, position in enumerate(slots):
        stated = [
            reading.lengths[ordinal] for reading in evidence if ordinal < len(reading.lengths)
        ]
        if Length.LONG in stated:
            out.append(position)
    return frozenset(out)




def _reading_slots(word: NormalisedWord, consonants: frozenset[int] = frozenset()) -> list[int]:
    """Return the letter indices that correspond to a reading's vowel slots.

    Args:
        word: The normalised word.
        consonants: Positions known to be consonants whatever the spelling.

    Returns:
        The vowel-letter indices, excluding the `u` of `qu` and explicit consonants.
    """
    letters = word.normalised
    return [
        index
        for index, char in enumerate(letters)
        if char in VOWELS
        and not (char == 'u' and index and letters[index - 1] == 'q')
        and index not in consonants
    ]


def _consonantal_slots(word: NormalisedWord, division: Division) -> frozenset[int]:
    """Return the reading-slot positions a division makes consonantal.

    This is used when a lexicon reading has already omitted consonantal slots: its lengths line
    up with the nuclei the division states. A reading that states one length per vowel letter is
    aligned directly so that a stated length on a consonant role still rejects the division.

    Args:
        word: The normalised word.
        division: The division whose roles are being read.

    Returns:
        The positions in the reading's length tuple that the division makes consonantal; empty when
        the division agrees with the written vowels.
    """
    return frozenset(
        position
        for position, index in enumerate(_reading_slots(word))
        if division.roles[index] in ('consonant', 'single')
    )


def _scansion_cuts(
    syllables: tuple[str, ...],
    word: NormalisedWord,
    available: Sequence[Division],
) -> tuple[int, ...] | None:
    """Return the lattice boundaries that realize a mined name scansion.

    A mined scansion records the corpus's normalized syllable text. A syllable beginning with `i`
    followed by a vowel can therefore be gold's `jus` or `ius`; the phonotactic lattice decides
    which, and the consonant reading of an intervocalic `i` closes the previous syllable, so its
    boundary falls after the `i` rather than before it. A single-letter `i` syllable or a stated
    vocalic exception keeps the mined boundary.

    Args:
        syllables: The variant's normalized syllables.
        word: The normalised name form.
        available: The divisions the lattice offers for the word.

    Returns:
        The boundaries of the lattice division for the variant, or None when the syllables do not
        describe the word.
    """
    raw = cuts_of('|'.join(syllables), word.normalised)
    if raw is None:
        return None
    letters = word.normalised
    pattern = roles(word)
    shifted = list(raw)
    shifted_positions: list[int] = []
    for position, cut in enumerate(raw):
        if cut <= 0 or cut >= len(letters):
            continue
        if letters[cut] != 'i' or pattern[cut] != 'ambiguous':
            continue
        if letters[cut - 1] not in VOWELS or cut + 1 >= len(letters):
            continue
        if letters[cut + 1] not in VOWELS:
            continue
        following = raw[position + 1] if position + 1 < len(raw) else len(letters)
        if following == cut + 1:
            continue
        shifted[position] = cut + 1
        shifted_positions.append(cut)
    canonical = tuple(shifted)
    if canonical != raw and shifted_positions:
        matches = [division for division in available if division.cuts == canonical]
        if matches and all(
            matches[0].roles[index] in ('consonant', 'single') for index in shifted_positions
        ):
            return canonical
    return raw


def _aligned_reading(
    reading: Evidence, word: NormalisedWord, division: Division
) -> tuple[tuple[int, Length], ...] | None:
    """Return a reading's lengths aligned with the word's vowel letters.

    A reading that states one length per vowel letter keeps all its slots, so a stated length on
    a vowel that the division makes consonantal still rejects that division. The exception is a
    word-initial `i` or `u` before a vowel, which is phonotactically a glide: the source's slot
    for it cannot be evidence of a vowel. A reading that already omits consonantal slots is
    aligned to the division's consonants.

    Args:
        reading: One lexicon reading of the form.
        word: The normalised word.
        division: The division whose roles select the alignment.

    Returns:
        One ``(letter_index, length)`` pair per non-initial-glide vowel letter, or None when the
        reading's slot count fits neither convention.
    """
    slots = _reading_slots(word)
    letters = word.normalised
    initial_glide = frozenset(
        position
        for position, index in enumerate(slots)
        if index == 0
        and len(letters) > 1
        and letters[0] in ('i', 'u')
        and letters[1] in VOWELS
        and division.roles[index] in ('consonant', 'single')
    )
    lengths = reading.lengths
    if len(lengths) == len(slots):
        return tuple(
            (index, length)
            for position, (index, length) in enumerate(zip(slots, lengths, strict=True))
            if position not in initial_glide
        )
    skipped = _consonantal_slots(word, division) | initial_glide
    kept_slots = [index for position, index in enumerate(slots) if position not in skipped]
    if len(lengths) != len(kept_slots):
        return None
    return tuple(zip(kept_slots, lengths, strict=True))


def _role_waiver(
    word: NormalisedWord,
    division: Division,
    hits: Sequence[Evidence],
    rules: SyllableRules,
) -> int:
    """Return the ambiguous-role charge waived by a lexicon reading that settles the vowel.

    Args:
        word: The normalised word.
        division: The division whose role charges are being read.
        hits: The lexicon readings compatible with the division.
        rules: The syllable rules carrying the ambiguity charges.

    Returns:
        The portion of the division's role charge that a stated vowel length settles.
    """
    if not hits:
        return 0
    ambiguous = {
        index for index, role in enumerate(roles(word)) if role == 'ambiguous'
    }
    if not ambiguous:
        return 0
    known: set[int] = set()
    for reading in hits:
        aligned = _aligned_reading(reading, word, division)
        if aligned is None:
            continue
        for index, length in aligned:
            if index in ambiguous and length is not Length.UNKNOWN:
                known.add(index)
    total = 0
    for index in known:
        if division.roles[index] in ('vowel', 'vocalic'):
            total += rules.vocalic_cost
        elif division.roles[index] in ('consonant', 'single'):
            total += rules.consonantal_cost
    return total


def _reading_fits(
    reading: Evidence, word: NormalisedWord, division: Division
) -> bool:
    """Return whether a reading's stated lengths contradict the division's roles.

    A consonant role cannot carry a stated vowel length. An unknown vowel length is compatible
    with either reading: it states no contradiction, only that the source is silent.

    Args:
        reading: One lexicon reading of the form.
        word: The normalised word.
        division: One of the word's divisions.

    Returns:
        True when no stated length falls on a consonant role.
    """
    aligned = _aligned_reading(reading, word, division)
    if aligned is None:
        return False
    ambiguous = {
        index for index, role in enumerate(roles(word)) if role == 'ambiguous'
    }
    return not any(
        index in ambiguous
        and division.roles[index] in ('consonant', 'single')
        and length is not Length.UNKNOWN
        for index, length in aligned
    )


def _reading_matches(
    reading: Evidence, word: NormalisedWord, division: Division
) -> bool:
    """Return whether a division's syllable roles are the ones a lexicon reading states.

    A reading's lengths line up with the word's vowel letters in order. A letter the division
    makes a consonant must carry no stated length, and a letter it makes a vowel must carry one,
    so a length the dictionary leaves unknown keeps the division a guess.

    Args:
        reading: One lexicon reading of the form.
        word: The normalised word.
        division: One of the word's divisions.

    Returns:
        True when every vowel and consonant of the division agrees with the reading's slots.
    """
    aligned = _aligned_reading(reading, word, division)
    if aligned is None:
        return False
    for index, length in aligned:
        if division.roles[index] in ('consonant', 'single'):
            if length is not Length.UNKNOWN:
                return False
        elif length is Length.UNKNOWN:
            return False
    return True


class _LexiconIndex:
    """A clitic vocabulary that also knows the prefix-derived lexicon readings."""

    def __init__(self, inner: object, lexicon: object) -> None:
        self._inner = inner
        self._lexicon = lexicon

    def is_form(self, key: str) -> bool:
        """Return whether *key* is a form the splitter may use as a host.

        Args:
            key: A normalised key.

        Returns:
            True when the mined vocabulary knows the key or the lexicon derives a reading for it.
        """
        return bool(self._inner.is_form(key)) or bool(self._lexicon.readings(key))  # type: ignore[attr-defined]

    def is_lemma(self, key: str) -> bool:
        """Return whether the mined vocabulary knows *key* as a lemma.

        Args:
            key: A normalised key.

        Returns:
            True when the mined vocabulary knows the key as a lemma.
        """
        return bool(self._inner.is_lemma(key))  # type: ignore[attr-defined]


def _is_final_variant(nom: Reading, other: Reading) -> bool:
    """Return whether *nom* and *other* differ only in the final syllable's measure."""
    if (
        'form:nominative-singular' not in nom.rules
        or 'form:nominative-singular' in other.rules
        or other.cost != nom.cost
        or not nom.rules
        or not other.rules
        or not nom.syllables
        or nom.rules[0] != other.rules[0]
        or len(nom.syllables) != len(other.syllables)
    ):
        return False
    return all(
        left.nucleus.length is right.nucleus.length
        and left.weight is right.weight
        for left, right in zip(nom.syllables[:-1], other.syllables[:-1], strict=True)
    )


def _prefer_nominatives(out: list[Reading]) -> None:
    """Move each nominative singular before its equal-cost final-only counterpart."""
    for index, reading in enumerate(out):
        if 'form:nominative-singular' in reading.rules:
            continue
        for later in range(index + 1, len(out)):
            if _is_final_variant(out[later], reading):
                out[index], out[later] = out[later], out[index]
                break


class Reader:
    """Reads words into the options the line allows, caching the part that needs no context."""

    def __init__(
        self,
        profiles: OrthographyProfiles,
        rules: SyllableRules,
        position: PositionRules,
        lexicon: Lexicon,
        counts: Counts | None = None,
        clitics: tuple[enclitics.Clitic, ...] = (),
        compressions: Mapping[str, tuple[tuple[str, ...], tuple[Weight, ...]]] | None = None,
        positions: Positions | None = None,
        nuclei: Nuclei | None = None,
        clusters: Clusters | None = None,
        entails: bool = False,
        roles: Roles | None = None,
        scansions: Scansions | None = None,
        strict_onsets: bool = False,
        soft_position: int = 0,
        correption: bool = False,
        licences: Mapping[str, tuple[Licence, ...]] | None = None,
        weight_source: object | None = None,
        stems: Mapping[str, str] | None = None,
    ) -> None:
        """Store the knowledge a reading is built from.

        Args:
            profiles: The orthographies words are read in.
            rules: The syllable rules that produce the divisions.
            position: The rules that make a syllable heavy.
            lexicon: The lexicon whose readings weight a vowel.
            counts: The syllable counts the corpus uses forms with, where it says so plainly.
            clitics: The enclitics a token may be split into, which is how a compound the
                dictionaries miss reaches the form its host owns.
            compressions: The readings kept in the knowledge base for lines nothing else will scan.
            positions: The stated position exceptions, or None for the general rule alone.
            nuclei: The corpus's record of each pair of adjacent vowels, which prices a join.
            clusters: The corpus's record of each run of consonants, which prices a coda.
            entails: Whether each reading pays what its vowel pairs entail as it is built, so that
                the search optimises the charge rather than a re-rank adding it afterwards.
            roles: The corpus's record of what an `i` or `u` is at each position, which prices the
                choice between the two roles, or None to price it with the flat amounts.
            scansions: The standard division and weights the corpus gives each name form, or None
                to read names like any other word.
            strict_onsets: Whether a Latin word may begin only with an onset the inventory lists.
            soft_position: What a strict shape pays to read through a position one of whose
                consonants is a continuant, or 0 to forbid the reading.
            correption: Whether a final long syllable may be shortened before a following vowel.
            licences: The licensed alternative scansions read from the exceptions file.
            weight_source: A live source of syllable-weight readings, or None when none is used.
            stems: Stem prefixes by lemma and part of speech for fallback readings, or None.
        """
        self.profiles = profiles
        self.rules = rules
        self.position = position
        self.lexicon = lexicon
        self.counts = counts if counts is not None else Counts.empty()
        self.clitics = clitics
        self.compressions = dict(compressions or {})
        self.licences = dict(licences or {})
        self.positions = positions if positions is not None else Positions(entries={})
        self.nuclei = nuclei
        self.clusters = clusters
        self.entails = entails
        self.roles = roles
        self.scansions = scansions
        self.strict_onsets = strict_onsets
        self.soft_position = soft_position
        self.correption = correption
        self.weight_source = weight_source
        self.stems = dict(stems or {})
        self._index = _LexiconIndex(enclitics.SetIndex(lexicon.entries), lexicon)
        self._cache: dict[str, tuple[Reading, ...]] = {}

    def readings(self, text: str) -> tuple[Reading, ...]:
        """Return every division and weighting of a word, cheapest first.

        The last syllable of every reading keeps an open weight, because it is the line that
        decides it; what is settled here is the division, the vowels' lengths and every other
        syllable's weight.

        Args:
            text: The word as printed.

        Returns:
            The readings, or nothing when the word has no division at all.
        """
        known = self._cache.get(text)
        if known is not None:
            return known
        profile = self.profiles.for_text(text)
        word: NormalisedWord = normalise(text, profile)
        scansion = None
        if self.scansions is not None:
            entry = self.scansions.of(word.normalised)
            # The miner records actual name forms; a long lowercase form is an ordinary word,
            # not a name whose scansion should be applied to it.
            if entry is not None and text[:1].isupper():
                scansion = entry
        word_evidence = self.lexicon.readings(word.normalised)
        weight_evidence_list: list[WeightReading] = []
        if self.weight_source is not None:
            weight_evidence_list.extend(
                self.weight_source.readings(word.normalised)  # type: ignore[attr-defined]
            )
        evidence = word_evidence
        out: list[Reading] = []
        lattice = divisions(
            word,
            profile,
            self.rules,
            clusters=self.clusters,
            known_long=_stated_long(word.normalised, evidence),
            licensed=self._licensed(word.normalised),
            strict_onsets=self.strict_onsets,
        )
        matched: list[Division] = []
        hits_by_id: dict[int, list[Evidence]] = {}
        fits_by_id: dict[int, list[Evidence]] = {}
        lemmas_by_count: dict[int, set[str]] = {}
        available = [
            division
            for division in lattice.divisions
            if scansion is not None
            or not any(
                word.normalised[index : index + 2] in profile.diphthongs
                and index + 2 == len(word.normalised)
                and index + 1 in division.cuts
                for index in range(len(word.normalised) - 1)
            )
        ]
        scansion_divisions: set[int] = set()
        scansion_cuts: tuple[tuple[int, ...] | None, ...] = ()
        if scansion is not None:
            scansion_cuts = tuple(
                _scansion_cuts(tuple(syllables), word, available)
                for syllables, _, _ in scansion.variants
            )
            attested = {cut for cut in scansion_cuts if cut is not None}
            # The scansion states the division as well as the weights, and `_scansion_cuts` maps
            # its normalized syllables to the lattice reading of an intervocalic i.
            scansion_divisions = {
                id(division) for division in available if division.cuts in attested
            }
            weight_evidence_list.extend(scansion.weight_readings(word.normalised, scansion_cuts))
        for division in available:
            hits = [
                reading for reading in evidence if _reading_matches(reading, word, division)
            ]
            fits_by_id[id(division)] = [
                reading for reading in evidence if _reading_fits(reading, word, division)
            ]
            hits_by_id[id(division)] = hits
            if hits:
                matched.append(division)
                lemmas_by_count.setdefault(len(division.cuts) + 1, set()).update(
                    reading.lemma for reading in hits
                )
        # The exemption is for a genuine cross-lemma homograph, so the counts must be supported
        # by different sets of lemmas. Where the same lemmas admit both groupings, the corpus
        # count is evidence rather than a lemma difference: `talia` is `ta|lia` or `ta|li|a`
        # under talis, talio and talia alike, so the two-syllable division pays the count.
        same_lemmas = len({frozenset(lemmas) for lemmas in lemmas_by_count.values()}) <= 1
        stated_divisions = (
            {id(division) for division in matched}
            if len(lemmas_by_count) > 1 and not same_lemmas
            else set()
        )
        stated_divisions |= scansion_divisions
        split = None if evidence else self._split(word)
        if split is not None:
            evidence = split.evidence
            weight_evidence_list.extend(split.weight_readings)
        weight_evidence = tuple(weight_evidence_list)
        hard: frozenset[int] = frozenset() if split is None else split.consonants
        view = _OneWord(evidence) if evidence else self.lexicon
        counted = self.counts.of(word.normalised)
        hosted = None if split is None else self.counts.of(split.host)
        recorded = None
        if scansion is not None:
            # The corpus's scansion states the division, so its boundaries are the ones the
            # corpus uses; a division that moves one pays what a division that moves a
            # lexicon's boundaries pays.
            recorded = scansion_cuts[0] if scansion_cuts else None
        elif counted is not None and counted.share >= 0.9:
            # Every division a name entry holds is one the corpus uses, so none of them is a
            # deviation to be charged: the entry's own readings carry the evidence.
            recorded = cuts_of(counted.division, word.normalised)
        owed = _silence_owed(word, lattice, view, self.position, stems=self.stems)
        opens = opens_consonantally(word.normalised)
        variants: list[frozenset[int]] = [hard]
        if opens:
            # The letter may be the consonant it usually is, and then it heads the first
            # syllable rather than filling a slot of its own. Both readings are offered;
            # the line decides which, and the decision binds what the next word does.
            variants.append(hard | {0})
        for hard in variants:
            for division in available:
                if any(division.roles[index] != 'consonant' for index in hard):
                    # The enclitic is a known string, so a division that makes a vowel of one of its
                    # consonants is not a reading of this token, however cheap it would be.
                    continue
                extra = self._licence(word, division, profile, id(division) in stated_divisions)
                fits = fits_by_id.get(id(division), [])
                division_view = view
                if word_evidence:
                    division_view = _OneWord(tuple(fits))
                division_cost = 0 if id(division) in scansion_divisions else max(
                    division.cost - _role_waiver(word, division, fits, self.rules), 0
                )
                native_weightings = list(
                    weightings(
                        word,
                        division,
                        division_view,
                        self.position,
                        consonants=hard,
                        soft_position=self.soft_position,
                        stems=self.stems,
                    )
                )
                entries: list[tuple[Weighting, bool]] = [
                    (weighting, False) for weighting in native_weightings
                ]
                if weight_evidence and native_weightings:
                    template = native_weightings[0]
                    for reading in weight_evidence:
                        if len(reading.weights) != len(template.syllables):
                            continue
                        if reading.cuts is not None and reading.cuts != division.cuts:
                            continue
                        weighted_syllables = tuple(
                            (
                                syllable
                                if stated is Weight.UNKNOWN
                                else replace(
                                    syllable,
                                    nucleus=replace(
                                        syllable.nucleus,
                                        length=(
                                            Length.UNKNOWN
                                            if syllable.nucleus.kind is NucleusKind.VOWEL
                                            else syllable.nucleus.length
                                        ),
                                        evidence=reading.evidence or 'weight-reading',
                                    ),
                                    weight=stated,
                                    cost=0,
                                    rules=('weight-reading',),
                                )
                            )
                            for syllable, stated in zip(
                                template.syllables, reading.weights, strict=True
                            )
                        )
                        form_tags = tuple(
                            'form:nominative-singular'
                            for tag in reading.tags
                            if 'nominative' in tag.split('+')
                            and 'singular' in tag.split('+')
                        )
                        entries.append(
                            (
                                Weighting(
                                    syllables=weighted_syllables,
                                    cost=rank_of(reading) + reading.cost,
                                    rules=(
                                        f'{reading.lemma}:{reading.pos}',
                                        *reading.tags,
                                        *form_tags,
                                        'weight-reading',
                                    ),
                                ),
                                True,
                            )
                        )
                for weighting, weighted_reading in entries:
                    weighting = self.positions.override(word.normalised, weighting)
                    penalty = 0
                    charged: tuple[str, ...] = ()
                    if counted is not None and id(division) not in stated_divisions:
                        penalty = prices.COUNT_PENALTY * abs(
                            len(weighting.syllables) - counted.syllables
                        )
                        if penalty:
                            # The count the corpus uses the form with is named wherever it
                            # was spent, so that a line which contradicts one says so in its
                            # record.
                            charged = (f'count:{counted.syllables}',)
                    elif hosted is not None and split is not None:
                        # The host is a word in its own right, so the count the corpus uses
                        # it with is evidence about the host and not about the token the
                        # enclitic made.
                        host_syllables = len(weighting.syllables) - split.syllables
                        penalty = prices.COUNT_PENALTY * abs(host_syllables - hosted.syllables)
                        if penalty:
                            charged = (f'count:{hosted.syllables}',)
                    if recorded is not None and id(division) not in stated_divisions:
                        # The division the corpus uses the form with is evidence about the
                        # boundaries, and a boundary one side draws and the other does not is
                        # what it costs. A stated division is the lexicon's, not a guess.
                        penalty += prices.DIVISION_PENALTY * len(set(division.cuts) ^ set(recorded))
                    silence = 0 if weighted_reading else _silence(weighting.syllables)
                    # Every weighting of a word whose evidence is silent owes the flat charge,
                    # and has its own per-syllable charges taken back, so that silence is paid
                    # once for the word and cannot decide how long it is. A weighting that fell
                    # back to silence of its own owes the same, since there the per-syllable
                    # charge is all there is.
                    charge = (
                        0
                        if weighted_reading
                        else prices.SILENT_WORD_COST if silence or owed else 0
                    )
                    rules = (
                        (*weighting.rules, *charged, f'clitic:{split.tag}')
                        if split
                        else (*weighting.rules, *charged)
                    )
                    licence = 0 if (0 in hard or not opens) else prices.VOWEL_ONSET_COST
                    out.append(
                        Reading(
                            syllables=weighting.syllables,
                            cost=weighting.cost
                            + licence
                            + division_cost
                            + extra
                            + penalty
                            - silence
                            + charge,
                            cuts=division.cuts,
                            rules=rules,
                            elidable=_elidable(weighting.syllables[-1], profile.diphthongs),
                        )
                    )
        out.sort(key=lambda reading: reading.cost)
        _prefer_nominatives(out)
        self._cache[text] = tuple(out)
        return self._cache[text]

    def _split(self, word: NormalisedWord) -> Split | None:
        """Return the readings a token's host licenses, with its enclitic's lengths appended.

        Latin writes an enclitic into the word before it, so `studiisque` is one token that no
        dictionary holds while `studiis` is one that every dictionary holds. The splitter in
        `clitics` says where the enclitic begins and what evidence supports the reading; this turns
        the best-supported split into readings of the whole token, so that the evidence reaches the
        reader instead of the token being analysed as a word nobody has ever seen.

        The enclitic is a known string, so its own spelling settles which of its letters is a
        consonant. `-ve` prints a `v` that normalisation folds to a vowel letter, and a slot counted
        for it would ask every reading of the token for a length that does not exist, which is why
        that slot is reported back rather than left to the vowel count.

        Args:
            word: The token's normalised letters.

        Returns:
            The split, with the readings of the token, the letters the enclitic makes consonantal
            and how many syllables it takes; `None` when no split is licensed.
        """
        if not self.clitics:
            return None
        slots = _vowel_slots(word.normalised)
        # The splitter works on letters, and a token arrives with whatever punctuation its line
        # carries: `tabulaeque,` is split by it at `tabulaeq` + `ue,` unless the comma goes first.
        for analysis in enclitics.split(word.normalised, self._index, self.clitics):
            if analysis.clitic is None or len(analysis.words) != 2:
                continue
            host, clitic = analysis.words
            lexicon_readings = self.lexicon.readings(host)
            # A name's mined scansion is looked up on the host as well as on a whole token:
            # `Trojanoque` is the host `Trojano`, which the scansion states, plus an enclitic
            # the lattice cannot make the name evidence reach. Its weights cover the host and
            # leave the clitic's syllables open for the line, as a weight reading does.
            scansion = self.scansions.of(host) if self.scansions is not None else None
            host_weights = (
                scansion.weight_readings(host)
                if scansion is not None and word.surface[:1].isupper()
                else ()
            )
            found = lexicon_readings
            if not found and not host_weights:
                continue
            tail = tuple(Length(value) for value in analysis.clitic.lengths)
            hard = frozenset(
                analysis.host_end + offset
                for offset, (normal, printed) in enumerate(
                    zip(clitic, analysis.clitic.written, strict=False)
                )
                if normal in VOWELS and printed not in VOWELS
            )
            out = []
            for reading in found:
                lengths = (*reading.lengths, *tail)
                if len(lengths) != slots - len(hard):
                    continue
                out.append(
                    Evidence(
                        lemma=reading.lemma,
                        pos=reading.pos,
                        tags=(*reading.tags, 'enclitic'),
                        lengths=lengths,
                        source=reading.source,
                        evidence=f'split:{clitic}',
                        provisional=reading.provisional,
                        # Only the mined name reading carries a rank. The host lexicon's amount
                        # was never part of the split's price, and charging it moves ordinary
                        # enclitics such as `centenaque` and `opacaque`.
                        cost=reading.cost if reading.source == 'names' else 0,
                    )
                )
            weight_readings = []
            for reading in host_weights:
                cuts = None
                if reading.cuts is not None and len(tail) == 1:
                    cuts = (*reading.cuts, len(host))
                weight_readings.append(
                    replace(
                        reading,
                        weights=(*reading.weights, *(Weight.UNKNOWN for _ in tail)),
                        cuts=cuts,
                    )
                )
            if out or weight_readings:
                return Split(
                    evidence=tuple(out),
                    consonants=hard,
                    host=host,
                    clitic=clitic,
                    syllables=len(tail),
                    weight_readings=tuple(weight_readings),
                )
        return None

    def _licensed(self, letters: str) -> dict[str, int]:
        """Return the nuclei this word may coalesce, one per licensed preverb.

        A preverb named in the rules may run its final vowel into the vowel that begins the stem,
        so that the two make one heavy syllable: `praeoptarit` heads with `praeop`. The licence is
        anchored to the head of the word, so no other run of three or more vowels can join, and a
        poetry that does not take the licence is never offered the reading.

        Args:
            letters: The word's normalised letters.

        Returns:
            The nucleus and its price for each licence the word's opening satisfies.
        """
        out: dict[str, int] = {}
        for prefix in self.rules.synizesis:
            if not letters.startswith(prefix):
                continue
            following = letters[len(prefix) : len(prefix) + 1]
            if following not in VOWELS:
                continue
            start = len(prefix)
            while start and letters[start - 1] in VOWELS:
                start -= 1
            run = letters[start : len(prefix) + 1]
            if len(run) > 2:
                out[run] = prices.SYNIZESIS_COST
        return out

    def _licence(
        self,
        word: NormalisedWord,
        division: Division,
        profile: OrthographyProfile,
        stated: bool = False,
    ) -> int:
        """Return what the decoder charges for the readings a division takes.

        A vowel pair the profile calls a diphthong is not charged: the lattice already says the two
        letters stand as one nucleus, and the meter has nothing to add. A pair it does not is a
        synizesis, and that is the decoder's to price. A division a lexicon reading states pays no
        role or nucleus charge, because those price a guess and this division is not one; the
        consonantal onset amount and the doubled and split letters are orthographic and remain.

        Args:
            word: The normalised word the division belongs to.
            division: One of the word's divisions, with the rules that produced it.
            profile: The orthography the word is read in.
            stated: Whether a lexicon reading states this division's roles.

        Returns:
            The cost of the consonantal readings it chose and the vowels it joined.
        """
        open_roles = roles(word)
        letters = word.normalised
        consonants = 0
        if not stated:
            for index, (before, after) in enumerate(zip(open_roles, division.roles, strict=True)):
                if before != 'ambiguous' or index + 1 in division.cuts:
                    # A pair the division parts has a nucleus for its first letter, so the role is
                    # not a choice there; only a joined pair asks how the merged nucleus is weighed.
                    continue
                letter = letters[index]
                if self.roles is not None:
                    price = self.roles.charge(letter, index == 0, after == 'consonant')
                    if price is not None:
                        consonants += price
                        continue
                if after != 'consonant':
                    continue
                following = letters[index + 1 : index + 2]
                price = None
                if self.nuclei is not None and following in VOWELS:
                    pair = letters[index : index + 2]
                    price = self.nuclei.charge(
                        pair, letters.endswith(pair), NucleusChoice.JOINED
                    )
                if price is not None:
                    # A consonantal i or u before a vowel is the same merge a join prices, read
                    # with the consonant in the onset, so the corpus's share for the pair is the
                    # price of the merge whichever of the two readings takes it.
                    consonants += price
                elif index == 0:
                    consonants += prices.CONSONANTAL_ONSET_COST
                else:
                    consonants += (
                        prices.CONSONANTAL_I_COST if letter == 'i' else prices.CONSONANTAL_U_COST
                    )
        joins = 0
        if not stated:
            for rule in division.rules:
                if not rule.startswith('join:'):
                    continue
                pair = rule[5:]
                if profile.join_cost(pair) == 0:
                    # The profile already reads this pair as one nucleus, which is its preferred
                    # analysis rather than evidence, so the corpus's share has nothing to add.
                    # Charging it anyway costs the Aeneid two lines in a two-thousand-line sample,
                    # measured 2026-12-11, because `oe` at 89% joined is charged two.
                    continue
                price = (
                    self.nuclei.charge(
                        pair, word.normalised.endswith(pair), NucleusChoice.JOINED
                    )
                    if self.nuclei
                    else None
                )
                joins += prices.JOIN_COST if price is None else price
        letters = word.normalised
        opening = 0
        if not stated and self.nuclei is not None and len(letters) > 1 and 1 in division.cuts:
            pair = letters[:2]
            if pair[0] in VOWELS and pair[1] in VOWELS:
                # A pair the corpus keeps whole wherever it opens a word is one a division
                # should not part: `Eur-` is a diphthong and `e-um` is not.
                price = self.nuclei.charge(
                    pair,
                    letters.endswith(pair),
                    NucleusChoice.SPLIT,
                    initial=True,
                    after=letters[2:3],
                )
                if price is not None:
                    opening = price
        return consonants + joins + opening


    def options(
        self,
        token: Token,
        following: str,
        next_token: Token | None,
        after_silent: bool,
        prodelided: bool = False,
        desperate: bool = False,
    ) -> tuple[Option, ...]:
        """Return every way a word may fill its place, given what follows it.

        Args:
            token: The word.
            following: The consonants that follow the word, which weight its last syllable.
            next_token: The word after it, or None at the end of the line.
            after_silent: Whether *following* assumes the next word leaves no syllable.
            prodelided: Whether the word before it may lose this word's initial vowel, which is
                the one way an ``est`` contributes no syllable of its own.
            desperate: Whether the readings kept for a line nothing else will scan are offered.

        Returns:
            The options, cheapest first.
        """
        soft = next_token is not None and (next_token.soft or following == '')
        tail = next_token.letters[1:] if next_token is not None and next_token.est else ''
        found: dict[tuple[tuple[Weight, ...], str], Option] = {}
        if prodelided:
            self._keep(
                found,
                token,
                Option(
                    weights=(),
                    syllables=(),
                    cost=0,
                    cuts=(),
                    rules=('prodelision',),
                    elision=Elided(
                        kind=Elision.PRODELISION,
                        onset='',
                        residual=token.letters[:1],
                        break_at=0,
                    ),
                    after_silent=after_silent,
                ),
            )
        for reading in self.readings(token.text):
            self._plain(found, token, reading, following, soft, after_silent)
            # Before `est` or `es`, prodelision is the only elision the language takes.
            if soft and reading.elidable and not tail:
                self._elided(found, reading, following, token, after_silent)
            if tail and reading.elidable:
                self._prodelided(found, reading, tail, after_silent, token)
        for option in list(found.values()):
            self._contracted(found, token, option, after_silent)
        for licence in self.licences.get(token.letters, ()):
            starts = None
            if token.letters[:1] in ('i', 'u') and licence.syllables:
                first = licence.syllables[0][:1].lower()
                if first in ('j', 'v'):
                    starts = CONSONANT
                elif first == token.letters[:1]:
                    starts = VOWEL
            self._keep(
                found,
                token,
                Option(
                    weights=licence.weights,
                    syllables=licence.syllables,
                    cost=getattr(prices, licence.price.upper()),
                    cuts=(),
                    rules=('licence',),
                    after_silent=after_silent,
                    starts=starts,
                ),
            )
        if desperate:
            licence = self.compressions.get(token.letters)
            if licence is not None:
                syllables, weights = licence
                option = Option(
                    weights=weights,
                    syllables=syllables,
                    cost=prices.COMPRESSION_COST,
                    cuts=(),
                    rules=('compression',),
                    after_silent=after_silent,
                )
                if self.entails and self.nuclei is not None:
                    option = replace(
                        option, cost=option.cost + audit.pair_cost(token, option, self.nuclei)
                    )
                found[(weights, 'compression')] = option
        return tuple(sorted(found.values(), key=lambda option: option.cost))

    def _contracted(
        self,
        found: dict[tuple[tuple[Weight, ...], str], Option],
        token: Token,
        option: Option,
        after_silent: bool,
    ) -> None:
        """Offer a reading that scans two vowels across an intervocalic `h` as one long position.

        The letters are not respelt: the merged syllable carries both vowels and the `h` between
        them, and the position is heavy because the contraction lengthens the vowel it keeps. Two
        identical vowels are the `VhV` licence; two different vowels are the semi-normal variant,
        as `dehinc` scans one syllable. The reading is offered beside the uncontracted one, at the
        amount the licence pays.

        Args:
            found: The options gathered so far.
            token: The word the option belongs to.
            option: One uncontracted option to try contracting.
            after_silent: Whether the next word is expected to leave no syllable.
        """
        if option.elision is not None:
            return
        for index in range(len(option.syllables) - 1):
            first, second = option.syllables[index], option.syllables[index + 1]
            if len(first) < 2 or len(second) < 2 or not second.startswith('h'):
                continue
            first_vowel = first[-1].lower()
            second_vowel = second[1].lower()
            if first_vowel not in 'aeiouy' or second_vowel not in 'aeiouy':
                continue
            price = (
                prices.VHV_SYNIZESIS_COST
                if second_vowel == first_vowel
                else prices.NONIDENTICAL_H_SYNIZESIS_COST
            )
            boundary = sum(len(part) for part in option.syllables[: index + 1])
            merged = Option(
                weights=(*option.weights[:index], Weight.LONG, *option.weights[index + 2 :]),
                syllables=(*option.syllables[:index], first + second,
                           *option.syllables[index + 2 :]),
                cost=option.cost + price,
                cuts=tuple(cut for cut in option.cuts if cut != boundary),
                rules=(*option.rules, 'synizesis:h'),
                after_silent=after_silent,
                starts=option.starts,
            )
            self._keep(found, token, merged)


    def _keep(
        self,
        found: dict[tuple[tuple[Weight, ...], str], Option],
        token: Token,
        option: Option,
    ) -> None:
        """Record an option if it is cheaper than the one already known for its shape.

        When the run asks the reader to pay what a reading's structures entail, the pair charge is
        added before the comparison, so two readings with the same weights but different divisions
        are compared on what they really cost.

        Args:
            found: The options gathered so far.
            token: The word the option belongs to.
            option: The option to record.
        """
        if self.entails and self.nuclei is not None:
            option = replace(
                option, cost=option.cost + audit.pair_cost(token, option, self.nuclei)
            )
        marker = (
            option.elision.kind
            if option.elision
            else ('prodelides' if option.prodelides else '')
        )
        key = (option.weights, marker)
        known = found.get(key)
        if known is None or option.cost < known.cost:
            found[key] = option

    def _plain(
        self,
        found: dict[tuple[tuple[Weight, ...], str], Option],
        token: Token,
        reading: Reading,
        following: str,
        soft: bool,
        after_silent: bool,
    ) -> None:
        """Record the readings that keep every syllable of the word.

        A word that could have elided and did not stands in hiatus, which costs more than
        eliding does.

        Args:
            found: The options gathered so far.
            token: The word the reading belongs to.
            reading: The reading to finish.
            following: The consonants that follow the word.
            soft: Whether the next word begins with a vowel or ``h``.
            after_silent: Whether the next word is expected to leave no syllable.
        """
        last = reading.syllables[-1]
        starts = starts_of(token, reading)
        licence = prices.HIATUS_COST if soft and reading.elidable else 0
        weights = weight_options(
            last.nucleus,
            last.coda,
            following,
            False,
            self.position,
            True,
            soft_position=self.soft_position,
        )
        stated = last.weight if 'weight-reading' in reading.rules else Weight.UNKNOWN
        if stated is not Weight.UNKNOWN:
            matching = tuple(option for option in weights if option[0] is stated)
            if matching:
                weights = tuple(
                    (
                        weight,
                        0 if tag == 'unknown-vowel' else extra,
                        'weight-reading' if tag == 'unknown-vowel' else tag,
                    )
                    for weight, extra, tag in matching
                )
        if (
            self.correption
            and soft
            and reading.elidable
            and not last.coda
            and (last.nucleus.length is Length.LONG or stated is Weight.LONG)
            and all(weight is not Weight.SHORT for weight, _, _ in weights)
        ):
            # A final long vowel or diphthong may be shortened before a following vowel in hiatus
            # (correption), at the price of the rare licence rather than the diphthong's weight.
            weights = (*weights, (Weight.SHORT, prices.CORREPTION_COST, 'correption'))
        for weight, extra, tag in weights:
            self._keep(
                found,
                token,
                Option(
                    weights=(*_weights(reading.syllables[:-1]), weight),
                    syllables=(*_texts(reading.syllables[:-1]), _text(last, last.coda)),
                    cost=reading.cost + extra + licence,
                    cuts=reading.cuts,
                    rules=(*reading.rules, tag),
                    after_silent=after_silent,
                    starts=starts,
                ),
            )

    def _elided(
        self,
        found: dict[tuple[tuple[Weight, ...], str], Option],
        reading: Reading,
        following: str,
        token: Token,
        after_silent: bool,
    ) -> None:
        """Record the readings that elide the word's last syllable.

        The letters the elided syllable began with are still pronounced, so they close the
        syllable before it: ``multum`` losing ``um`` leaves ``mult``, closed by ``lt``.

        Args:
            found: The options gathered so far.
            reading: The reading to elide.
            following: The consonants that follow the word.
            token: The word, whose spelling says whether the elision is an enclitic's.
            after_silent: Whether the next word is expected to leave no syllable.
        """
        last = reading.syllables[-1]
        kept = reading.syllables[:-1]
        kind = _kind(token)
        onset = last.onset
        residual = last.nucleus.letters + last.coda
        # The elided syllable's onset belongs to this word and counts in full; the consonants of
        # the next word count one at most, because a word break hides no part of the onset.
        tail = following.replace('h', '')[:1]
        if not kept:
            self._keep(
                found,
                token,
                Option(
                    weights=(),
                    syllables=(),
                    cost=reading.cost + prices.ELISION_COST,
                    cuts=(),
                    rules=(*reading.rules, 'elision'),
                    elision=Elided(kind=kind, onset=onset, residual=residual, break_at=0),
                    after_silent=after_silent,
                    starts=starts_of(token, reading),
                ),
            )
            return
        for weight, extra, tag in weight_options(
            kept[-1].nucleus,
            kept[-1].coda,
            last.onset + tail,
            False,
            self.position,
            False,
            soft_position=self.soft_position,
        ):
            self._keep(
                found,
                token,
                Option(
                    weights=(*_weights(kept[:-1]), weight),
                    syllables=(*_texts(kept[:-1]), _text(kept[-1], kept[-1].coda)),
                    cost=reading.cost + extra + prices.ELISION_COST,
                    cuts=reading.cuts[:-1],
                    rules=(*reading.rules, tag, 'elision'),
                    elision=Elided(kind=kind, onset=onset, residual=residual, break_at=0),
                    after_silent=after_silent,
                    starts=starts_of(token, reading),
                ),
            )

    def _prodelided(
        self,
        found: dict[tuple[tuple[Weight, ...], str], Option],
        reading: Reading,
        tail: str,
        after_silent: bool,
        token: Token,
    ) -> None:
        """Record the readings that keep the word and absorb the next word's tail.

        Prodelision runs the other way round from an elision: the host keeps its own vowel and
        the consonants of ``est`` close it, so ``data est`` scans ``da|tast``. The record shows
        the surviving consonants on the ``est`` word, which prints ``(e)st``, so the host's
        syllable prints only its own letters and its weight is the one the closing gives it.

        Args:
            found: The options gathered so far.
            reading: The reading whose last syllable absorbs the tail.
            tail: The letters of the following ``est`` or ``es`` after its initial vowel.
            after_silent: Always true, since the word after is the one losing a syllable.
            token: The word the option belongs to.
        """
        last = reading.syllables[-1]
        closing = last.coda + tail
        for weight, extra, tag in weight_options(
            last.nucleus, closing, '', False, self.position, soft_position=self.soft_position
        ):
            self._keep(
                found,
                token,
                Option(
                    weights=(*_weights(reading.syllables[:-1]), weight),
                    syllables=(*_texts(reading.syllables[:-1]), _text(last, last.coda)),
                    cost=reading.cost + extra,
                    cuts=reading.cuts,
                    rules=(*reading.rules, tag, 'prodelision'),
                    after_silent=after_silent,
                    prodelides=True,
                    starts=starts_of(token, reading),
                ),
            )


def _option_sets(
    tokens: Sequence[Token], reader: Reader, desperate: bool = False
) -> tuple[tuple[Option, ...], ...]:
    """Return every option of every word, cheap answers first.

    A word's last syllable is weighted against what follows it, and what follows differs when the
    next word leaves no syllable behind. Both readings are generated whenever they differ, and
    each option records which one it was built from and what it requires of the next word's
    opening `i` or `u`; two options with the same weights but opposite requirements are both kept,
    because the next word is what decides which requirement can be met. *desperate* adds the
    readings the knowledge base keeps for a line nothing else will scan.

    Args:
        tokens: The line's words.
        reader: The reader that turns a word into readings.
        desperate: Whether the readings kept for an unscannable line are offered.

    Returns:
        One tuple of options per word.
    """
    out = []
    for index, token in enumerate(tokens):
        following = tokens[index + 1] if index + 1 < len(tokens) else None
        prodelidable = following is not None and following.est and token.elidable
        prodelided = index > 0 and token.est and tokens[index - 1].elidable
        found: dict[tuple[tuple[Weight, ...], str, bool, str | None], Option] = {}
        for after_silent in (False, True):
            for run, requires in _runs(tokens, index, after_silent):
                if after_silent and run == _following(tokens, index, False) and not prodelidable:
                    continue
                for option in reader.options(
                    token, run, following, after_silent, prodelided, desperate
                ):
                    if requires is not None:
                        option = replace(option, requires=requires)
                    marker = (
                        option.elision.kind
                        if option.elision
                        else ('prodelides' if option.prodelides else '')
                    )
                    key = (option.weights, marker, option.after_silent, option.requires)
                    known = found.get(key)
                    if known is None or option.cost < known.cost:
                        found[key] = option
        out.append(tuple(sorted(found.values(), key=lambda option: option.cost)))
    return tuple(out)

