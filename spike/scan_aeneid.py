"""Scan one work of hexameters, and measure the result against two oracles.

This is the experiment the handoff asks for: a scanner that assumes hexameter, accepts only the
divisions the lattice allows, infers elision rather than reading it, and reports one record per
line. The records are compared against hypotactic gold, syllable by syllable, and against
pedecerto, which is an independent opinion and a licence to quote only aggregates from
(CC BY-NC-ND 4.0, `docs/data.md`).

One work is scanned per run. The default is the Aeneid, which is the work every figure in
[`docs/design/spike-report.md`](../docs/design/spike-report.md) was taken on, and ``--author``
with ``--work`` names another. A second work also has to name its own pedecerto file, because
pedecerto stems its filenames by its own author abbreviations rather than by the corpus's names:

    /Users/ben/venv/py314/bin/python spike/scan_aeneid.py --author Juvenal --work Satires \
        --pedecerto datasets/allpedecertoscans/IVV-satu.xml --limit 200

The artefacts it reads are rebuilt with `autoscanner build-gold` and `autoscanner build-lexicon`;
`docs/handoff.md` records the commands and the digests.

It also builds the reader both drivers scan with. The hexameter and iambic runs wrap the same
lexicon in the same chain of priced tables and differ only in which of them they ask for, so
`reader` takes the whole chain as one settings object rather than each driver assembling it.
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO

import audit
import hexameter
import meter
import shapes
from corrections import CorrectedLexicon, Corrections
from divisions import Divisions, StatedDivisions
from finals import Finals, FinalsLexicon
from grammar import Cases, Informed
from lattice import load_compressions, token_of
from lemma_final import LemmaFinalLexicon
from lexicon_rules import LexiconRules
from quantities import CENTRE, CHARGE, GATE, STEEPNESS, Curve, Quantities, Shape, StatedLexicon

from autoscanner import prices
from autoscanner.clitics import load_clitics
from autoscanner.counts import COUNTS_NAME, Count, Counts
from autoscanner.evaluate import strip_macra
from autoscanner.marks import gold_marks, marks_of
from autoscanner.model import Line, Weight
from autoscanner.oracles import PedecertoWord, agree, load_pedecerto
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile
from autoscanner.quantity import Lexicon, load_position_rules
from autoscanner.roles import Roles
from autoscanner.syllabify import load_rules

#: The author and work this experiment is about unless the caller names another.
AUTHOR, WORK = 'Vergil', 'Aeneid'

#: Where the artefacts and the second oracle live unless the caller says otherwise. The scan goes
#: to `artefacts/` because it is cheap to keep and useful to diff between runs; the gold artefact
#: and the lexicon are rebuilt instead, being large.
ARTEFACT = Path('artefacts/gold')
LEXICON = Path('artefacts/lexicon')
PEDECERTO = Path('datasets/allpedecertoscans/VERG-aene.xml')


def slug(work: str) -> str:
    """Return a work's name as a file name that reads plainly.

    Args:
        work: The work, as the gold corpus names it.

    Returns:
        The name in lower case, its words joined by one hyphen each.
    """
    return '-'.join(work.lower().split())


def is_work(poem: Mapping[str, object], author: str, work: str) -> bool:
    """Return whether a poem belongs to the work asked for.

    The corpus files a long work two ways. Vergil's *Aeneid* is one work carrying numbered
    subworks, and Juvenal's *Satires* is sixteen works whose names carry the number, so a work
    asked for by name also claims the works filed under that name with a number after it.

    Args:
        poem: The poem record's ``poem`` field.
        author: The author asked for.
        work: The work asked for, as the corpus names it.

    Returns:
        True when the poem belongs to that author and work.
    """
    if str(poem.get('author') or '') != author:
        return False
    named = str(poem.get('work') or '')
    return named == work or named.startswith(f'{work} ')


def book_of(poem: Mapping[str, object]) -> str:
    """Return the book a poem belongs to, as the corpus files it.

    The number sits in the subwork where the work carries one and in the work's own name where it
    does not, so the book is the last word of whichever field holds it.

    Args:
        poem: The poem record's ``poem`` field.

    Returns:
        The book's label, which is the last word of the field that carries the number.
    """
    label = str(poem.get('subwork') or poem.get('work') or '')
    words = label.split()
    return words[-1] if words else ''


def scan_path(work: str) -> Path:
    """Return where a scan of *work* is written.

    Args:
        work: The work, as the gold corpus names it.

    Returns:
        The path under `artefacts/`, which is gitignored because a scan quotes its oracle.
    """
    return Path('artefacts') / f'{slug(work)}-scan.jsonl'


def default_pedecerto(author: str, work: str) -> Path | None:
    """Return the second oracle for a work, or nothing when the caller has to name one.

    Pedecerto stems its files by its own author abbreviations, `VERG-aene` for Vergil's *Aeneid*
    and `IVV-satu` for Juvenal's *Satires*, which do not follow from the names the gold corpus
    files a work under. So only the default work has a known oracle, and anything else says which.

    Args:
        author: The author the gold artefact files the work under.
        work: The work, as the corpus names it.

    Returns:
        The pedecerto file this experiment was built on, or None for another work.
    """
    return PEDECERTO if (author, work) == (AUTHOR, WORK) else None


OUT = scan_path(WORK)

#: Whether the text a run scans is stripped of its macra before a word is read.
#:
#: The corpora print macra on half their words and a verse scanned in earnest will not have them, so
#: a figure taken with them is a figure about a text nobody has. They are used to compile corpus
#: statistics, where the corpus's own marks are evidence about the language, and never to scan with:
#: the mark is stripped here and the flag exists only so that the ablation can be measured.
STRIP_MACRA = True


def input_text(text: str) -> str:
    """Return a word as a run is to read it, which is without its macra unless asked otherwise.

    Args:
        text: The word as the corpus prints it.

    Returns:
        The same letters, with a long vowel written plain.
    """
    return strip_macra(text) if STRIP_MACRA else text

#: The prices the decoder charged, under the names the module holds them. A price is neither
#: evidence nor code: it says how much a reading the meter would rather not see costs, so two runs
#: at different prices are two experiments, and the records have to say which one they belong to.
#: `--glide-i`, `--glide-u`, `--join` and `--count-penalty` set four of these from the command line,
#: which is exactly why the artefact records all of them rather than the ones that were passed.
PRICE_NAMES: tuple[str, ...] = (
    'GEMINATE_COST',
    'EE_SPLIT_COST',
    'SPONDAIC_COST',
    'ELISION_COST',
    'PRODELISION_COST',
    'HIATUS_COST',
    'GLIDE_ONSET_COST',
    'GLIDE_U_COST',
    'GLIDE_I_COST',
    'JOIN_COST',
    'COUNT_PENALTY',
    'DIVISION_PENALTY',
    'UNSUPPORTED_LONG_COST',
    'CAESURA_COST',
    'COMPRESSION_COST',
)


def price_table() -> dict[str, int]:
    """Return the price table a run is charged at.

    Returns:
        Every price the scanner applies to a reading, keyed by the constant that holds it.
    """
    return {
        name: int(getattr(prices, name)) for name in PRICE_NAMES
    }


def run_meta(args: argparse.Namespace, settings: ReaderSettings) -> dict[str, Any]:
    """Return what a run needs recorded beside the records it writes.

    The records say what the scanner decided and never what it was charged for deciding, so the
    price table is written once beside them. The evidence directories go with it, because a report
    built on different artefacts is a different report; they are the directories the reader actually
    read, after the defaults and the corpus fallbacks were resolved.

    Args:
        args: The parsed command line.
        settings: The settings the reader was built from.

    Returns:
        The run's metadata, ready to serialise.
    """
    return {
        'generator': 'spike/scan_aeneid.py',
        'schema': 2,
        'written': datetime.datetime.now(tz=datetime.UTC).isoformat(timespec='seconds'),
        'work': {'author': args.author, 'work': args.work},
        'prices': price_table(),
        'profile': str(args.profile),
        'audit': 'none' if args.no_entailments else 'inline',
        # A preference rather than evidence, so a run states what it was charged and where.
        'lemma_final': {'charge': args.lemma_final_charge},
        # The quantity record is priced rather than read as evidence, so a run states the record it
        # consulted and the curve and amounts that turn it into a charge.
        'quantities': {
            'record': None if settings.quantities is None else str(settings.quantities),
            'shape': str(args.quantities_shape),
            'charge': args.quantities_charge,
            'gate': args.quantities_gate,
            'centre': args.quantities_centre,
            'steepness': args.quantities_steepness,
            'shifted': args.quantities_shifted,
            'final': not args.quantities_skip_final,
        },
        'sources': {
            'artefact': str(args.artefact),
            'lexicon': str(settings.lexicon),
            'pedecerto': str(args.pedecerto),
            'counts': None if settings.counts is None else str(settings.counts),
            'names': None if settings.names is None else str(settings.names),
            'clusters': None if settings.clusters is None else str(settings.clusters),
            'nuclei': None if settings.nuclei is None else str(settings.nuclei),
            'roles': None if settings.roles is None else str(settings.roles),
            'finals': None if settings.finals is None else str(settings.finals),
        },
    }


def gold_words(line: Line) -> list[tuple[str, ...]]:
    """Return each word's weights as gold gives them, with elided syllables dropped.

    Args:
        line: The verse.

    Returns:
        One string of ``S`` and ``w`` per word.
    """
    return [
        ''.join(
            'S' if syllable.weight is Weight.LONG else 'w'
            for syllable in word.syllables
            if syllable.weight in (Weight.LONG, Weight.SHORT)
        )
        for word in line.words
    ]


def align(ours: list[str], theirs: list[str]) -> list[tuple[int, int]]:
    """Return the pairs of words two lines spell the same way.

    Pedecerto prints its own orthography, so a word is aligned only when its letters match
    exactly; anything else is left out of the comparison rather than guessed at.

    Args:
        ours: The letters of the artefact's words.
        theirs: The letters of pedecerto's words.

    Returns:
        ``(index in ours, index in theirs)`` for each word that matches.
    """
    import difflib

    pairs = []
    matcher = difflib.SequenceMatcher(a=ours, b=theirs, autojunk=False)
    for block in matcher.get_matching_blocks():
        for offset in range(block.size):
            pairs.append((block.a + offset, block.b + offset))
    return pairs


def _compare(ours: str, theirs: str) -> tuple[int, int, bool]:
    """Compare two weight strings for one word.

    Args:
        ours: The scanned weights of the word.
        theirs: The oracle's weights, in which ``x`` accepts either reading.

    Returns:
        The agreeing positions, the disagreeing ones, and whether the counts matched at all.
    """
    if len(ours) != len(theirs):
        return 0, 0, False
    same = sum(1 for left, right in zip(ours, theirs, strict=True) if right == 'x' or left == right)
    return same, len(ours) - same, True


def measure(
    lines: list[tuple[str, Line]],
    reader: hexameter.Reader,
    pedecerto: dict[tuple[str, str], tuple[PedecertoWord, ...]],
    out: Path,
    meta: dict[str, Any] | None = None,
    entails: bool = True,
) -> Counter[str]:
    """Scan each line, compare it with both oracles, write the records and count the results.

    Args:
        lines: The verses, each with the book it belongs to.
        reader: The reader that turns a word into readings.
        pedecerto: The second oracle, keyed by book and line number.
        out: The JSONL file to write one record per line to.
        meta: What the run should record beside its records, such as the prices it was charged at.
        entails: Whether the search pays what each reading's structures entail as it runs.

    Returns:
        The counters the report is printed from.
    """
    counts: Counter[str] = Counter()
    wrong: Counter[str] = Counter()
    boundary = audit.boundary(reader.roles) if entails else None
    with out.open('w', encoding='utf-8') as handle:
        for book, line in lines:
            counts['lines'] += 1
            tokens = [token_of(input_text(word.text), reader.profiles) for word in line.words]
            scan = hexameter.scan_line(tokens, reader, alternatives=3, boundary=boundary)
            counts[f'status:{scan.status}'] += 1
            if scan.licences:
                counts['licence:lines'] += 1
                for licence in scan.licences:
                    counts[f'licence:{licence.split(":")[-1]}'] += 1
            if scan.note:
                counts[f'note:{scan.note}'] += 1
            ours = marks_of([weight for option in scan.options for weight in option.weights])
            theirs = gold_marks(line)
            counts['sequence_agree'] += agree(ours, theirs)
            counts['sequence_same_length'] += len(ours) == len(theirs)
            ours_words = (
                [marks_of(option.weights) for option in scan.options]
                if len(scan.options) == len(tokens)
                else [''] * len(tokens)
            )
            theirs_words = gold_words(line)
            elided_gold = {
                index
                for index, word in enumerate(line.words)
                if any(syllable.weight is Weight.ELIDED for syllable in word.syllables)
            }
            elided_ours = {
                index for index, option in enumerate(scan.options) if option.elision is not None
            }
            counts['elided_gold'] += len(elided_gold)
            counts['elided_ours'] += len(elided_ours)
            counts['elided_both'] += len(elided_gold & elided_ours)
            for option in scan.options:
                if option.elision is not None:
                    counts[f'elision:{option.elision.kind}'] += 1
            for index, (mine, other) in enumerate(zip(ours_words, theirs_words, strict=True)):
                counts['words'] += 1
                same, different, matched = _compare(mine, other)
                counts['word_agree'] += same
                counts['word_disagree'] += different
                counts['word_compared'] += same + different
                if not matched:
                    counts['word_count_mismatch'] += 1
                if (not matched or different) and index < len(tokens):
                    wrong[tokens[index].letters] += 1
            record = _record(book, line, scan, tokens, pedecerto.get((book, line.number)))
            counts['pedecerto_lines'] += record['pedecerto'] is not None
            ped = record['pedecerto']
            if ped is not None:
                counts['pedecerto_words'] += ped['words']
                counts['pedecerto_agree'] += ped['agree']
                counts['pedecerto_disagree'] += ped['disagree']
                counts['pedecerto_count_mismatch'] += ped['count_mismatch']
                counts['pedecerto_elision_both'] += ped['elision_both']
                counts['pedecerto_elision_ours_only'] += ped['elision_ours_only']
                counts['pedecerto_elision_ped_only'] += ped['elision_ped_only']
                second = ''.join(word.marks for word in pedecerto[(book, line.number)])
                counts['ped_line_agree'] += agree(ours, second)
                counts['ped_line_same_length'] += len(ours) == len(second)
                counts['oracle_agree'] += agree(theirs, second)
            handle.write(json.dumps(record, ensure_ascii=False) + '\n')
    for letters, count in wrong.most_common(20):
        counts[f'wrong:{letters}'] = count
    if meta is not None:
        written = dict(meta)
        written['lines'] = counts['lines']
        sidecar = out.with_suffix('.meta.json')
        text = json.dumps(written, indent=2, ensure_ascii=False)
        sidecar.write_text(text + '\n', encoding='utf-8')
    return counts


def _clitic(rules: Sequence[str]) -> dict[str, str] | None:
    """Return the enclitic split a reading records, if it records one.

    A token that carries an enclitic is read as two words, and the reading says which two so that
    the record carries the split rather than only the lengths it produced.

    Args:
        rules: The tags the chosen reading carries.

    Returns:
        The host and the clitic it was read with, or None when the token was read whole.
    """
    for rule in rules:
        if rule.startswith('clitic:'):
            host, _, clitic = rule[len('clitic:') :].partition('+')
            return {'host': host, 'clitic': clitic}
    return None


def _word(token: hexameter.Token, option: hexameter.Option | None, chosen: bool) -> dict[str, Any]:
    """Return one word of a line's record.

    Args:
        token: The word as the scanner read it.
        option: The reading chosen for it, or None when the line has none.
        chosen: Whether *option* belongs to a parse of the line. When it does not, it is the
            word's cheapest reading and the record says so rather than passing it off as a
            scansion.

    Returns:
        The word's record, ready to serialise. A syllable text spells a consonantal `i` or `u`
        `j` or `v`, as the corpus spells them, so the record states the role the division chose.
    """
    if option is None:
        return {
            'text': token.text,
            'chosen': False,
            'syllables': '',
            'weights': '',
            'cost': 0,
            'elision': None,
            'clitic': None,
        }
    elision = option.elision
    return {
        'text': token.text,
        'chosen': chosen,
        'syllables': '|'.join(option.syllables),
        'weights': marks_of(option.weights),
        'cost': option.cost,
        'clitic': _clitic(option.rules),
        'elision': None
        if elision is None
        else {
            'kind': elision.kind.value,
            'onset': elision.onset,
            'residual': elision.residual,
            'break': elision.break_at,
        },
    }


def _record(
    book: str,
    line: Line,
    scan: hexameter.Scan,
    tokens: list[hexameter.Token],
    ped: tuple[PedecertoWord, ...] | None,
) -> dict[str, Any]:
    """Build the JSON record of one scanned line.

    Args:
        book: The book the line belongs to.
        line: The verse.
        scan: What the scanner made of it.
        tokens: The line's words, as the scanner read them.
        ped: Pedecerto's words for the line, or None when it has none.

    Returns:
        The record, ready to serialise.
    """
    ours_words = [marks_of(option.weights) for option in scan.options]
    if len(ours_words) != len(tokens):
        ours_words = [''] * len(tokens)
    gold = gold_words(line)
    record: dict[str, Any] = {
        'book': book,
        'line': line.number,
        'status': scan.status,
        'note': scan.note,
        'licences': list(scan.licences),
        'path': scan.path,
        'spondaic': scan.spondaic,
        'cost': scan.cost,
        'syllables': scan.syllables,
        'marks': scan.marks,
        'extra': scan.extra,
        'feet': list(scan.feet),
        'metra': list(scan.metra),
        'reached': scan.reached,
        'words': [
            _word(token, scan.options[index] if index < len(scan.options) else None, scan.path)
            for index, token in enumerate(tokens)
        ],
        'gold': {
            'marks': gold_marks(line),
            'words': gold,
            'same_length': len(ours_words) == len(gold),
        },
        'pedecerto': None,
    }
    if scan.others:
        record['alternatives'] = [
            {
                'cost': other.cost,
                'marks': other.marks,
                'words': [
                    _word(token, other.options[index] if index < len(other.options) else None, True)
                    for index, token in enumerate(tokens)
                ],
            }
            for other in scan.others
        ]
    if ped is None:
        return record
    pairs = align([token.letters for token in tokens], [word.letters for word in ped])
    agree = disagree = mismatch = 0
    both = ours_only = ped_only = 0
    for mine, theirs in pairs:
        same, different, matched = _compare(ours_words[mine], ped[theirs].marks)
        if not matched:
            mismatch += 1
        else:
            agree += same
            disagree += different
        elided = (
            mine < len(scan.options) and scan.options[mine].elision is not None
        )
        figure = ped[theirs].mf
        if elided and figure in ('SY', 'PE'):
            both += 1
        elif elided:
            ours_only += 1
        elif figure in ('SY', 'PE'):
            ped_only += 1
    record['pedecerto'] = {
        'marks': ''.join(word.marks for word in ped),
        'words': len(pairs),
        'agree': agree,
        'disagree': disagree,
        'count_mismatch': mismatch,
        'elision_both': both,
        'elision_ours_only': ours_only,
        'elision_ped_only': ped_only,
    }
    return record


def read_lines(
    artefact: Path, limit: int, book: str | None, author: str, work: str
) -> list[tuple[str, Line]]:
    """Read the verses of one work from the gold artefact.

    Args:
        artefact: The directory holding ``gold.jsonl``.
        limit: How many lines to read, or 0 for all of them.
        book: A book number to restrict the run to, or None for every book.
        author: The author the work is filed under.
        work: The work to read, as the corpus names it.

    Returns:
        Each verse with the book it belongs to, in artefact order.
    """
    out: list[tuple[str, Line]] = []
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            poem = record['poem']
            if not is_work(poem, author, work):
                continue
            number = book_of(poem)
            if book is not None and number != book:
                continue
            out.append((number, Line.from_dict(record['line'])))
            if limit and len(out) >= limit:
                break
    return out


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
    lemma_final_charge: int = 0
    entails: bool = True


#: The corpus table an artefact name falls back to when the work has no table of its own.
CORPUS_TABLES: dict[str, str] = {
    'counts': 'counts-aeneid',
    'names': 'names-aeneid',
    'clusters': 'clusters-corpus',
    'nuclei': 'nuclei-corpus',
    'quantities': 'quantities-corpus',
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
    lemma_final_charge: int = 0,
    entails: bool = True,
) -> ReaderSettings:
    """Return the settings every driver hands the shared reader.

    The chain is the same for every meter: the rules and corrections layers are on, the work's own
    counts and names are read where they exist, and the corpus tables stand in where they do not.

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
        entails: Whether each reading pays what its structures entail.

    Returns:
        The settings the shared reader is built from.
    """
    return ReaderSettings(
        lexicon=lexicon,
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
        entails=entails,
    )


def reader(settings: ReaderSettings) -> tuple[hexameter.Reader, Informed | None]:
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
    settled: object = Lexicon.load(settings.lexicon / 'lexicon.jsonl')
    if settings.rules:
        settled = LexiconRules(settled)
    if settings.lemma_final_charge:
        settled = LemmaFinalLexicon(settled, settings.lemma_final_charge)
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
            Corrections.load(KB_ROOT / 'quantity' / 'corrections.toml'),
        )
    if settings.finals is not None:
        known = FinalsLexicon(known, Finals.load(settings.finals))
    informed = None
    if settings.cases is not None:
        informed = Informed(
            inner=known, cases=settings.cases, charge=settings.case_charge,
            lemma_charge=settings.lemma_charge,
        )
        known = informed
    scan_reader = hexameter.Reader(
        profiles,
        load_rules(KB_ROOT / 'syllabify' / 'latin.toml'),
        load_position_rules(KB_ROOT / 'quantity' / 'position.toml'),
        known,
        StatedDivisions(
            Counts(entries=entries),
            Divisions.load(KB_ROOT / 'syllabify' / 'divisions.toml'),
        ),
        load_clitics(KB_ROOT / 'clitics' / 'latin.toml'),
        load_compressions(KB_ROOT / 'syllabify' / 'compressions.toml'),
        nuclei=hexameter.Nuclei.load(settings.nuclei) if settings.nuclei is not None else None,
        clusters=(
            hexameter.Clusters.load(settings.clusters) if settings.clusters is not None else None
        ),
        roles=Roles.load(settings.roles) if settings.roles is not None else None,
        entails=settings.entails,
    )
    return scan_reader, informed


def main(argv: list[str] | None = None) -> int:
    """Run the experiment and print what it measured.

    Args:
        argv: The arguments to parse, defaulting to the process arguments.

    Returns:
        The process exit status.
    """
    parser = argparse.ArgumentParser(
        description='Scan one work and measure it against two oracles.'
    )
    parser.add_argument(
        '--author', default=AUTHOR, help='the author the gold artefact files it under'
    )
    parser.add_argument('--work', default=WORK, help='the work to scan, as the corpus names it')
    parser.add_argument(
        '--profile',
        type=Path,
        default=None,
        help='the amounts to charge, `knowledge/profile/default.toml` by default',
    )
    parser.add_argument('--artefact', type=Path, default=ARTEFACT)
    parser.add_argument('--lexicon', type=Path, default=LEXICON)
    parser.add_argument(
        '--pedecerto',
        type=Path,
        default=None,
        help='the second oracle, which is named per work because its file stems are its own',
    )
    parser.add_argument(
        '--out',
        type=Path,
        default=None,
        help='where the records go, `artefacts/<work>-scan.jsonl` by default',
    )
    parser.add_argument(
        '--keep-macra',
        action='store_true',
        help='read the corpus with its macra, which no text scanned in earnest will have',
    )
    parser.add_argument('--limit', type=int, default=0, help='stop after N lines')
    parser.add_argument('--book', default=None, help='restrict the run to one book')
    parser.add_argument('--counts', type=Path, default=None, help='counts artefact directory')
    parser.add_argument(
        '--quantities',
        type=Path,
        default=None,
        help='the quantity record, which prices a reading against the record of its syllables',
    )
    parser.add_argument(
        '--quantities-charge',
        type=float,
        default=CHARGE,
        help='what a reading pays for contradicting a unanimous quantity record',
    )
    parser.add_argument(
        '--quantities-gate',
        type=float,
        default=GATE,
        help='the minority share above which a ramp prices nothing',
    )
    parser.add_argument(
        '--quantities-shape',
        type=Shape,
        choices=list(Shape),
        default=Shape.RAMP,
        help='the curve that turns a quantity record into a charge',
    )
    parser.add_argument(
        '--quantities-centre',
        type=float,
        default=CENTRE,
        help='where the sigmoid inflection sits, as a share of the better-supported weight',
    )
    parser.add_argument(
        '--quantities-steepness',
        type=float,
        default=STEEPNESS,
        help='how sharply the sigmoid turns at its centre',
    )
    parser.add_argument(
        '--quantities-shifted',
        action='store_true',
        help='read the sigmoid on the excess over even, so it starts at a ratio of two to one',
    )
    parser.add_argument(
        '--nucleus-max',
        type=int,
        default=None,
        help='the ceiling a joined vowel pair is charged against',
    )
    parser.add_argument(
        '--nucleus-exponent',
        type=float,
        default=None,
        help='how sharply the price of joining a pair rises as its record falls from unanimous',
    )
    parser.add_argument(
        '--macron-join',
        type=int,
        default=None,
        help='what a printed macron adds to the price of joining the pair',
    )
    parser.add_argument(
        '--role-max',
        type=int,
        default=None,
        help='the ceiling a choice between the two roles of an i or u is charged against',
    )
    parser.add_argument(
        '--lemma-final-charge',
        type=int,
        default=0,
        help="what a reading pays for making a lone lemma's final vowel long, 0 to charge nothing",
    )
    parser.add_argument(
        '--quantities-skip-final',
        action='store_true',
        help="leave each word's last syllable unpriced, where position and anceps decide",
    )
    parser.add_argument(
        '--no-entailments',
        action='store_true',
        help="scan without paying what each reading's structures entail",
    )
    parser.add_argument(
        '--without',
        default='',
        help=(
            'artefacts a run is to ignore, comma separated: counts, names, clusters, nuclei, '
            'roles, finals, quantities'
        ),
    )
    parser.add_argument('--names', type=Path, default=None, help='names artefact directory')
    parser.add_argument('--finals', type=Path, default=None, help='finals artefact directory')
    parser.add_argument(
        '--count-penalty', type=int, default=None, help='what a contradicted count costs a syllable'
    )
    parser.add_argument('--glide-i', type=int, default=None, help='what an i-glide costs')
    parser.add_argument('--glide-u', type=int, default=None, help='what a u-glide costs')
    parser.add_argument(
        '--join',
        type=int,
        default=None,
        help='what joining a vowel pair costs when the corpus has no record of the pair',
    )
    parser.add_argument(
        '--division-penalty',
        type=int,
        default=None,
        help='what a boundary the corpus draws elsewhere costs',
    )
    parser.add_argument(
        '--unsupported-long',
        type=int,
        default=None,
        help='what making a vowel long on no evidence costs a syllable',
    )
    parser.add_argument(
        '--caesura-cost',
        type=int,
        default=None,
        help='what a fragment breaking at a foot end pays',
    )
    parser.add_argument(
        '--nuclei', type=Path, default=None, help='the nuclei artefact, which prices a joined pair'
    )
    parser.add_argument(
        '--roles',
        type=Path,
        default=None,
        help='the roles artefact, which prices an i or u by the role the corpus gives it',
    )
    parser.add_argument(
        '--clusters',
        type=Path,
        default=None,
        help='the clusters artefact, which prices a coda the corpus does not close',
    )
    args = parser.parse_args(argv)
    if args.pedecerto is None:
        args.pedecerto = default_pedecerto(args.author, args.work)
    if args.pedecerto is None:
        parser.error(
            '--pedecerto is required for a work other than the Aeneid: pedecerto names its files '
            "by its own author stems rather than by the corpus's names"
        )
    if args.out is None:
        args.out = scan_path(args.work)
    # Every artefact was built to be read, so a run reads the standard ones and an ablation
    # has to ask for its absence. The default run is then the best-informed one, and a figure
    # taken without an artefact is a figure that says so.
    skipped = {name.strip() for name in args.without.split(',') if name.strip()}
    global STRIP_MACRA
    STRIP_MACRA = not args.keep_macra
    if args.profile is None:
        args.profile = shapes.PROFILE
    # Charging the profile before the metre is expanded is what puts an author's amounts into
    # the template; rebuilding afterwards would be too late (see meter.build).
    meter.build(args.profile)
    if args.glide_i is not None:
        prices.GLIDE_I_COST = args.glide_i
    if args.glide_u is not None:
        prices.GLIDE_U_COST = args.glide_u
    if args.join is not None:
        prices.JOIN_COST = args.join
    if args.count_penalty is not None:
        prices.COUNT_PENALTY = args.count_penalty
    if args.division_penalty is not None:
        prices.DIVISION_PENALTY = args.division_penalty
    if args.unsupported_long is not None:
        prices.UNSUPPORTED_LONG_COST = args.unsupported_long
    if args.caesura_cost is not None:
        prices.CAESURA_COST = args.caesura_cost
    if args.nucleus_max is not None:
        prices.NUCLEUS_MAX_COST = args.nucleus_max
    if args.nucleus_exponent is not None:
        prices.NUCLEUS_EXPONENT = args.nucleus_exponent
    if args.macron_join is not None:
        prices.MACRON_JOIN_COST = args.macron_join
    if args.role_max is not None:
        prices.ROLE_MAX_COST = args.role_max

    profiles = OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )
    settings = settings_for(
        lexicon=args.lexicon,
        work=args.work,
        skipped=skipped,
        counts=args.counts,
        names=args.names,
        clusters=args.clusters,
        nuclei=args.nuclei,
        roles=args.roles,
        finals=args.finals,
        quantities=args.quantities,
        charge=args.quantities_charge,
        gate=args.quantities_gate,
        final=not args.quantities_skip_final,
        shape=args.quantities_shape,
        centre=args.quantities_centre,
        steepness=args.quantities_steepness,
        shifted=args.quantities_shifted,
        lemma_final_charge=args.lemma_final_charge,
        entails=not args.no_entailments,
    )
    scan_reader, _ = reader(settings)
    if not args.pedecerto.exists():
        parser.error(f'no pedecerto file at {args.pedecerto}, which is the second oracle')
    pedecerto = load_pedecerto(args.pedecerto, profiles)
    lines = read_lines(args.artefact, args.limit, args.book, args.author, args.work)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    counts = measure(
        lines,
        scan_reader,
        pedecerto,
        args.out,
        run_meta(args, settings),
        entails=not args.no_entailments,
    )
    report(counts, sys.stdout)
    print(f'records: {args.out}  meta: {args.out.with_suffix(".meta.json")}')
    return 0


def report(counts: Counter[str], stream: TextIO) -> None:
    """Print what the run measured, line first and word behind it.

    The line is the unit the scanner is judged on. A line either ends up with the weights the
    oracle gives it or it does not, and a word-level share can look healthy while a line carries
    one error that moves every weight after it. The word figures are printed underneath as the
    diagnosis of the line figure, never as the headline.

    Args:
        counts: The counters :func:`measure` returned.
        stream: Where the report goes.
    """
    lines = counts['lines'] or 1
    print(f'lines {counts["lines"]}', file=stream)
    for status in ('ok', 'hypermetric', 'partial', 'unscannable'):
        found = counts[f'status:{status}']
        print(f'  {status:<12} {found:6d}  {found / lines:8.4%}', file=stream)
    for note in sorted(key for key in counts if key.startswith('note:')):
        print(f'  {note:<24} {counts[note]:6d}', file=stream)
    for licence in sorted(key for key in counts if key.startswith('licence:')):
        print(f'  {licence:<24} {counts[licence]:6d}', file=stream)
    for label, key in (
        ('line ~ gold', 'sequence_agree'),
        ('line = gold length', 'sequence_same_length'),
        ('line ~ pedecerto', 'ped_line_agree'),
        ('line = pedecerto length', 'ped_line_same_length'),
        ('gold ~ pedecerto', 'oracle_agree'),
    ):
        print(f'  {label:<22} {counts[key]:6d}  {counts[key] / lines:8.4%}', file=stream)
    compared = counts['word_compared'] or 1
    print(
        f'diagnosis: words {counts["words"]} compared {counts["word_compared"]} '
        f'weight agree {counts["word_agree"] / compared:8.4%} '
        f'count mismatch {counts["word_count_mismatch"] / (counts["words"] or 1):8.4%}',
        file=stream,
    )
    ours = counts['elided_ours'] or 1
    gold = counts['elided_gold'] or 1
    print(
        f'  elision ours {counts["elided_ours"]} gold {counts["elided_gold"]} '
        f'both {counts["elided_both"]} precision {counts["elided_both"] / ours:8.4%} '
        f'recall {counts["elided_both"] / gold:8.4%}',
        file=stream,
    )
    for kind in ('standard', 'prodelision', 'enclitic'):
        print(f'  {kind:<12} {counts[f"elision:{kind}"]:6d}', file=stream)
    both = counts['pedecerto_elision_both']
    ours_only = counts['pedecerto_elision_ours_only']
    ped_only = counts['pedecerto_elision_ped_only']
    print(
        f'  elision vs pedecerto both {both} ours_only {ours_only} its_only {ped_only} '
        f'precision {both / (both + ours_only or 1):8.4%} '
        f'recall {both / (both + ped_only or 1):8.4%}',
        file=stream,
    )
    ped_total = counts['pedecerto_words'] or 1
    ped_words = counts['pedecerto_agree'] + counts['pedecerto_disagree'] or 1
    print(
        f'  pedecerto words {counts["pedecerto_words"]} weight agree '
        f'{counts["pedecerto_agree"] / ped_words:8.4%} '
        f'count mismatch {counts["pedecerto_count_mismatch"] / ped_total:8.4%}',
        file=stream,
    )
    for letters, count in sorted(
        ((key[6:], value) for key, value in counts.items() if key.startswith('wrong:')),
        key=lambda item: -item[1],
    ):
        print(f'  wrong {letters:<14} {count:5d}', file=stream)


if __name__ == '__main__':
    raise SystemExit(main())





