r"""Search the price table by perturbing it and rescoring the benchmarks.

The search is a Metropolis chain with a cooling step: each iteration perturbs one or a few of the
amounts, writes them to a candidate profile, rescans the works, and moves the chain to the
candidate when it gains lines or, with probability ``exp(-loss/T)``, when it loses them. The
temperature starts at `--temperature-start` and cools to `--temperature-end`; the proposal size
cools alongside it. Equal totals are always accepted, so the chain diffuses across the plateaus
this objective is mostly made of. It samples rather than tours: the space is never enumerated, and
the best vector seen is written to `best.toml` beside `search.jsonl`, separately from where the
chain ends.

The run is made of `--cycles` cycles, three by default. A cycle re-heats the temperature to
`--temperature-start` and continues from where the chain stood, so a local maximum cannot hold
it; the proposal size resets with the temperature. `--scramble N` or `--scramble-costs` corrupts
costs before the search and scores the pristine vector first, then prints whether the best found
recovered it: that is the check to run before an overnight search is trusted. A work whose inputs
are missing is skipped with a warning.

The objective is `autoscanner.oracles.agree` for every line of every work in `--works`, summed,
with the line-final anceps free as in the drivers' `line ~ gold` figure. A vector is every numeric
cost the run assigns: the profile amounts and the dials that are not amounts, the nucleus exponent,
the lemma-final charge and the quantity curve's charge, gate, centre and steepness, which the
drivers take on the command line. The base vector is `knowledge/profile/default.toml` over the
current price table; each work's own profile is then applied over it, so the Catullan works start
at `knowledge/profile/catullus.toml`'s fitted soft position of sixteen and synizesis amounts of
four while the Aeneid, Satires and Epodes start at the corpus-wide vector.

The works are every scan this branch has: the Aeneid, the Satires, Horace's Odes, full Epodes,
Sermones, Epistulae and Ars Poetica, and Catullus' asc5, elegy, galliamb, glycpher,
hendecasyllables, hexameter, ia6g, iamtetcata, priapean, sapadon and scazon scans. All read the
gold artefact under `artefacts/gold`; a work whose inputs are missing is skipped with a warning.
`--limit` passes a line cap to every driver that accepts one,
which is the quick way to sample the search; a vector found on a sample must be checked at full
scale before it is believed, and `--limit 0`, the default, scans everything.

`--sequester`, on by default, leaves gold lines out of the objective when their weights are all
known, their length is one the meter's template has, and no variant of that length matches them
but at the final anceps — a sequence that cannot be scanned at all, such as three short syllables
in a row in a hexameter. A hypermetric line, a line with an unknown weight and a line of another
meter are never left out, so the exclusion is for the impossible and not for the merely odd; the
list is written to `sequestered.jsonl`, and `--sequester-only` writes it and stops before any
scan, so it can be read before it is trusted. The lines the current gold set cannot scan are
therefore always left out; `--no-sequester` puts them back, since a line that looks odd is
often the line worth getting right. Every line carrying a `grammar-only` or `gold-error` review
mark in `--marks` is also left out of the objective, while a `WONTFIX` line stays in it as a
target. A line marked `unscannable` stays in the objective too, overriding the sequester, and
counts as correct only when its scanner reports `unscannable`; `marked.jsonl` and
`unscannable.jsonl` record the two groups beside the sequester list.

The best vector is written to `best.toml` and `best.dials.json` at every improvement, so an
interrupted run still leaves its best on disk and `--resume` starts from it, merging in any price
the current code holds that the old vector lacks; SIGINT and SIGTERM both stop the run cleanly.
Each iteration scores `--batch` proposals at once, and every scan is a Ray task, so `--jobs 0`, the
default, puts one scan on every core; the batch's best candidate is the one the chain considers,
which is the parallel form of a Metropolis proposal. A run can be split into `--chains`
independent chains, each with its own random stream; at the cycle boundaries, and every `--sync`
iterations when it is set, each chain is given its neighbour's best state when that state beats
its own. With a single chain nothing is shared, so the chain continues from where it stands rather
than restarting from its best.

Run it from the repository root:

    /Users/ben/venv/py314/bin/python spike/anneal_prices.py --hours 6 --batch 6 \\
        --out artefacts/anneal/run4
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import gap_marks
import poem_shapes
import scan_common as sa
import shapes
from mismatches import free_positions
from quantities import CENTRE, CHARGE, GATE, STEEPNESS

try:
    import ray
except ModuleNotFoundError:  # optional dependency used only by the distributed search
    ray = None

from autoscanner import prices, profiles
from autoscanner.oracles import agree

#: The interpreter the scans are run with, so a run does not depend on the shell's PATH.
PY = sys.executable

#: What each work's scan is, without the profile, the output and the line cap, which `commands`
#: appends. The arguments are the ones the branch's runs use today.
WORK_ARGV: dict[str, tuple[str, ...]] = {
    'aeneid': (
        PY, 'spike/scan_poems.py', '--author', 'Vergil', '--work', 'Aeneid',
        '--artefact', 'artefacts/gold', '--pedecerto', 'datasets/allpedecertoscans/VERG-aene.xml',
    ),
    'satires': (
        PY, 'spike/scan_poems.py', '--author', 'Juvenal', '--work', 'Satires',
        '--artefact', 'artefacts/gold', '--pedecerto', 'datasets/allpedecertoscans/IVV-satu.xml',
    ),
    'odes': (
        PY, 'spike/scan_poems.py', '--author', 'Horace', '--work', 'Odes',
    ),
    'epodes': (
        PY, 'spike/scan_poems.py', '--author', 'Horace', '--work', 'Epodes',
    ),
    'sermones': (
        PY, 'spike/scan_poems.py', '--author', 'Horace', '--work', 'Sermones',
    ),
    'epistulae': (
        PY, 'spike/scan_poems.py', '--author', 'Horace', '--work', 'Epistulae',
    ),
    'ars-poetica': (
        PY, 'spike/scan_poems.py', '--author', 'Horace', '--work', 'Ars Poetica',
    ),
    'catullus-asc5': (
        PY, 'spike/scan_poems.py', '--author', 'Catullus', '--work', 'Poems',
    ),
    'catullus-elegy': (
        PY, 'spike/scan_poems.py', '--author', 'Catullus', '--work', 'Poems',
    ),
    'catullus-galliamb': (
        PY, 'spike/scan_poems.py', '--author', 'Catullus', '--work', 'Poems',
    ),
    'catullus-glycpher': (
        PY, 'spike/scan_poems.py', '--author', 'Catullus', '--work', 'Poems',
    ),
    'catullus-hendecasyllables': (
        PY, 'spike/scan_poems.py', '--author', 'Catullus', '--work', 'Poems',
    ),
    'catullus-hexameter': (
        PY, 'spike/scan_poems.py', '--author', 'Catullus', '--work', 'Poems',
        '--artefact', 'artefacts/gold',
        '--pedecerto', 'datasets/allpedecertoscans/CATVLL-carm.xml',
        '--onset', 'squ', '--onset', 'phth', '--onset', 'zm', '--strict-onsets',
    ),
    'catullus-ia6g': (
        PY, 'spike/scan_poems.py', '--author', 'Catullus', '--work', 'Poems',
    ),
    'catullus-iamtetcata': (
        PY, 'spike/scan_poems.py', '--author', 'Catullus', '--work', 'Poems',
    ),
    'catullus-priapean': (
        PY, 'spike/scan_poems.py', '--author', 'Catullus', '--work', 'Poems',
    ),
    'catullus-sapadon': (
        PY, 'spike/scan_poems.py', '--author', 'Catullus', '--work', 'Poems',
    ),
    'catullus-scazon': (
        PY, 'spike/scan_poems.py', '--author', 'Catullus', '--work', 'Poems',
    ),
}

#: The inputs a work needs, so a run can skip a work the machine does not hold.
WORK_NEEDS: dict[str, tuple[Path, ...]] = {
    'aeneid': (
        Path('artefacts/gold'),
        Path('artefacts/lemmas-corpus'),
        Path('datasets/allpedecertoscans/VERG-aene.xml'),
    ),
    'satires': (
        Path('artefacts/gold'),
        Path('artefacts/lemmas-corpus'),
        Path('datasets/allpedecertoscans/IVV-satu.xml'),
    ),
    'odes': (Path('artefacts/gold'), Path('artefacts/lemmas-corpus')),
    'epodes': (Path('artefacts/gold'), Path('artefacts/lemmas-corpus')),
    'sermones': (Path('artefacts/gold'), Path('artefacts/lemmas-corpus')),
    'epistulae': (Path('artefacts/gold'), Path('artefacts/lemmas-corpus')),
    'ars-poetica': (Path('artefacts/gold'), Path('artefacts/lemmas-corpus')),
    'catullus-asc5': (Path('artefacts/gold'), Path('artefacts/lemmas-corpus')),
    'catullus-elegy': (Path('artefacts/gold'), Path('artefacts/lemmas-corpus')),
    'catullus-galliamb': (Path('artefacts/gold'), Path('artefacts/lemmas-corpus')),
    'catullus-glycpher': (Path('artefacts/gold'), Path('artefacts/lemmas-corpus')),
    'catullus-hendecasyllables': (Path('artefacts/gold'), Path('artefacts/lemmas-corpus')),
    'catullus-hexameter': (
        Path('artefacts/gold'),
        Path('artefacts/lemmas-corpus'),
        Path('datasets/allpedecertoscans/CATVLL-carm.xml'),
    ),
    'catullus-ia6g': (Path('artefacts/gold'), Path('artefacts/lemmas-corpus')),
    'catullus-iamtetcata': (Path('artefacts/gold'), Path('artefacts/lemmas-corpus')),
    'catullus-priapean': (Path('artefacts/gold'), Path('artefacts/lemmas-corpus')),
    'catullus-sapadon': (Path('artefacts/gold'), Path('artefacts/lemmas-corpus')),
    'catullus-scazon': (Path('artefacts/gold'), Path('artefacts/lemmas-corpus')),
}


#: Where each work's gold lines come from, so `--sequester` can test gold's own weights.
WORK_SOURCE: dict[str, tuple[Path, str, str]] = {
    'aeneid': (Path('artefacts/gold'), 'Vergil', 'Aeneid'),
    'satires': (Path('artefacts/gold'), 'Juvenal', 'Satires'),
    'odes': (Path('artefacts/gold'), 'Horace', 'Odes'),
    'epodes': (Path('artefacts/gold'), 'Horace', 'Epodes'),
    'sermones': (Path('artefacts/gold'), 'Horace', 'Sermones'),
    'epistulae': (Path('artefacts/gold'), 'Horace', 'Epistulae'),
    'ars-poetica': (Path('artefacts/gold'), 'Horace', 'Ars Poetica'),
    'catullus-asc5': (Path('artefacts/gold'), 'Catullus', 'Poems'),
    'catullus-elegy': (Path('artefacts/gold'), 'Catullus', 'Poems'),
    'catullus-galliamb': (Path('artefacts/gold'), 'Catullus', 'Poems'),
    'catullus-glycpher': (Path('artefacts/gold'), 'Catullus', 'Poems'),
    'catullus-hendecasyllables': (Path('artefacts/gold'), 'Catullus', 'Poems'),
    'catullus-hexameter': (Path('artefacts/gold'), 'Catullus', 'Poems'),
    'catullus-ia6g': (Path('artefacts/gold'), 'Catullus', 'Poems'),
    'catullus-iamtetcata': (Path('artefacts/gold'), 'Catullus', 'Poems'),
    'catullus-priapean': (Path('artefacts/gold'), 'Catullus', 'Poems'),
    'catullus-sapadon': (Path('artefacts/gold'), 'Catullus', 'Poems'),
    'catullus-scazon': (Path('artefacts/gold'), 'Catullus', 'Poems'),
}

#: The poem-level meter a work selects, where its driver selects by one.
WORK_POEM_METER: dict[str, str] = {
    'catullus-asc5': 'asc5',
    'catullus-elegy': 'elegy',
    'catullus-galliamb': 'galliamb',
    'catullus-glycpher': 'glycpher',
    'catullus-hendecasyllables': 'hendecasyllables',
    'catullus-hexameter': 'hexameter',
    'catullus-ia6g': 'ia6g',
    'catullus-iamtetcata': 'iamtetcata',
    'catullus-priapean': 'priapean',
    'catullus-sapadon': 'sapadon',
    'catullus-scazon': 'scazon',
}

#: The profile each author's works are charged at, on top of the shared search vector. The
#: author's poem register entry names it, so there is no separate work-to-profile table here.
def _work_profile(name: str) -> Path | None:
    """Return the author profile named by a work's register entry, or None.

    Args:
        name: The work's name as this script knows it.

    Returns:
        The author's profile path, or None when the work's author has no profile entry.
    """
    argv = WORK_ARGV[name]
    try:
        index = argv.index('--author')
    except ValueError:
        return None
    if index + 1 >= len(argv):
        return None
    return poem_shapes.author_profile(argv[index + 1])

#: Price-table names that travel as dials instead of profile amounts. They are excluded from the
#: profile vector so a candidate does not set them twice, once in the file and once on the command.
DIAL_AMOUNTS: frozenset[str] = frozenset({'nucleus_exponent', 'lemma_final_cost'})

#: The numeric costs that are not profile amounts: the nucleus exponent, the lemma-final charge and
#: the quantity curve's four amounts. Each is a CLI dial on every driver, so a proposal's value
#: travels with the command rather than in the profile, and the tuple holds the flag, the starting
#: value and the range the search keeps it in.
DIALS: dict[str, tuple[str, float, float, float]] = {
    'nucleus_exponent': ('--nucleus-exponent', prices.NUCLEUS_EXPONENT, 0.1, 4.0),
    'lemma_final_charge': ('--lemma-final-charge', prices.LEMMA_FINAL_COST, 0.0, 20.0),
    'quantities_charge': ('--quantities-charge', CHARGE, 0.0, 40.0),
    'quantities_gate': ('--quantities-gate', GATE, 0.0, 0.95),
    'quantities_centre': ('--quantities-centre', CENTRE, 0.05, 0.95),
    'quantities_steepness': ('--quantities-steepness', STEEPNESS, 1.0, 60.0),
}


def commands(
    amounts: dict[str, float],
    out: Path,
    suffix: str,
    limit: int,
    works: list[str],
    dials: dict[str, float],
) -> dict[str, tuple[list[str], Path]]:
    """Return each work's command and the path its records will be written to.

    Args:
        amounts: The shared candidate vector.
        out: The directory the profiles and records go in.
        suffix: The vector file suffix, `toml` or `json`.
        limit: A line cap for every driver that accepts one, or 0 for every line.
        works: The works this run scores.
        dials: The numeric costs that travel as command-line dials.

    Returns:
        One ``(argv, records)`` pair per work.
    """
    table: dict[str, tuple[list[str], Path]] = {}
    for name in works:
        records = out / f'{name}.jsonl'
        profile = out / f'{name}.{suffix}'
        selected = dict(amounts)
        overlay = _work_profile(name)
        if overlay is not None:
            selected.update(profiles.load(overlay).amounts)
        write_vector(profile, selected)
        argv = [*WORK_ARGV[name], '--profile', str(profile), '--out', str(records)]
        if name in WORK_POEM_METER:
            argv += ['--poem-meter', WORK_POEM_METER[name]]
        for dial, (flag, _, _, _) in DIALS.items():
            argv += [flag, f'{dials[dial]:.4f}']
        if limit:
            argv += ['--limit', str(limit)]
        table[name] = (argv, records)
    return table


#: A line's place in a scan: its zero-based record position, or its old ``(book, line)`` key.
LineRef = int | tuple[str, str]


def agreeing_lines(
    path: Path,
    skip: frozenset[LineRef] = frozenset(),
    unscannable: frozenset[LineRef] = frozenset(),
) -> int:
    """Return how many of a scan's lines are correct, the positions its shape marks X free.

    A line marked unscannable is correct only when its record reports ``unscannable``, and is
    never compared with gold's weights: the correct output for that text is that no scansion
    exists. A skip may name zero-based record positions, which stay unique where a work restarts
    its line numbers in every poem, or the legacy ``(book, line)`` keys.

    Args:
        path: The scan's JSONL.
        skip: The record positions, or legacy ``(book, line)`` keys, to leave out.
        unscannable: The record positions, or legacy keys, whose correct output is ``unscannable``.

    Returns:
        The count of lines whose weights match the oracle's at every position the shape does not
        mark X, or whose status is ``unscannable`` where the review requires it.
    """
    total = 0
    with path.open(encoding='utf-8') as handle:
        for index, raw in enumerate(handle):
            record = json.loads(raw)
            key = (str(record['book']), str(record['line']))
            if index in skip or key in skip:
                continue
            if index in unscannable or key in unscannable:
                total += record.get('status') == 'unscannable'
                continue
            ours = ''.join(str(word['weights']) for word in record['words'])
            theirs = str((record.get('gold') or {}).get('marks') or '')
            shape = str(record.get('shape') or '')
            free = free_positions(shape, ours)
            total += bool(theirs) and agree(ours, theirs, free=free)
    return total


#: The gold line meter label of every scanned work, and the shapes that meter admits. A poem label
#: can cover several line shapes: the register decides which line gets which, and the sequester only
#: asks whether any shape of the label admits the gold sequence.
METER_SHAPES: dict[str, tuple[str, ...]] = {
    'hexameter': ('hexameter',),
    'pentameter': ('pentameter',),
    'glycpher': ('glycpher',),
    'hendecasyllables': ('hendecasyllable_catullus',),
    'priapean': ('priapean',),
    'scazon': ('scazon',),
    'galliamb': ('galliambic',),
    'sapadon': ('sapphic_hendecasyllable', 'adonic'),
    'iamtetcata': ('iambic_tetrameter_catalectic',),
    'asc5': ('fifth_asclepiadean',),
    'ia6g': ('pure_ia3', 'senarius'),
    'iambic_strophe': ('epode_ia3', 'epode_ia2'),
    'alcaic': ('alcaic_hendecasyllable', 'alcaic_enneasyllable', 'alcaic_decasyllable'),
    'alcmanic_strophe': ('hexameter', 'dactylic_tetrameter'),
    'arch1': ('hemiepes',),
    'arch2': ('archilochian_second',),
    'arch3': ('epode_ia3', 'archilochian_third'),
    'arch4': ('archilochian_fourth_long', 'iambic_trimeter_catalectic'),
    'asc1': ('asclepiad',),
    'asc2': ('glyconic', 'asclepiad'),
    'asc3': ('asclepiad', 'glyconic'),
    'asc4': ('asclepiad', 'pherecratean', 'glyconic'),
    'ionaminore': ('ionic_minore_long', 'ionic_minore_short'),
    'sapphic2': ('sapphic_short', 'greater_sapphic'),
    'trocstrophe': ('trochaic_dimeter_catalectic', 'iambic_trimeter_catalectic'),
    '1st_pythiambic': ('pythiambic_iambic',),
    '2nd_pythiambic': ('pythiambic_iambic',),
    'ia6': ('senarius',),
}


def templates() -> dict[str, tuple[str, ...]]:
    """Return the weight strings each scanned meter's shapes admit.

    Returns:
        One tuple of sequences per meter label the scans use, expanded from the shapes file.
    """
    table = shapes.load(Path('knowledge/meters/latin.toml'))
    out: dict[str, tuple[str, ...]] = {}
    for meter, names in METER_SHAPES.items():
        variants: list[str] = []
        for name in names:
            variants.extend(variant.weights for variant in shapes.readings(name, table))
        out[meter] = tuple(dict.fromkeys(variants))
    return out


def gold_weights(line: dict[str, object]) -> str | None:
    """Return gold's weights for a line, or None when a syllable has no known weight.

    Args:
        line: The gold record's ``line`` field.

    Returns:
        One ``S`` or ``w`` per position, elided syllables omitted; None if a weight is unknown,
        because then the line cannot be tested against a template.
    """
    out = ''
    segments = line['segments']
    assert isinstance(segments, list)
    for segment in segments:
        for word in segment['words']:
            for syllable in word['syllables']:
                weight = syllable['weight']
                if weight == 'long':
                    out += 'S'
                elif weight == 'short':
                    out += 'w'
                elif weight == 'elided':
                    continue
                else:
                    return None
    return out or None


@dataclass(frozen=True, slots=True)
class _GoldLine:
    """One gold line as a scan sees it, with the review key it answers to."""

    book: str
    line: str
    mark_key: str
    meter: str
    weights: str | None


_GOLD: dict[str, tuple[_GoldLine, ...]] | None = None


def _poem_label(poem: dict[str, object]) -> str:
    """Return a poem's label in a citation, with its book when it has one.

    Args:
        poem: The gold record's ``poem`` field.

    Returns:
        The number, or ``book.number`` where the poem sits in a book.
    """
    number = str(poem.get('number') or '')
    if str(poem.get('subwork') or '').strip():
        return f'{sa.book_of(poem)}.{number}'
    return number


def _gold_index() -> dict[str, tuple[_GoldLine, ...]]:
    """Return every work's gold lines in scan order, with the review key of each.

    Reading the gold file once keeps the marks, unscannable list and sequester pass from each
    reopening it per work. The order is the corpus order, which is also the order ``read_poems``
    writes records in.

    Returns:
        One tuple of gold lines per work name.
    """
    global _GOLD
    if _GOLD is not None:
        return _GOLD
    by_work: dict[str, list[_GoldLine]] = {name: [] for name in WORK_SOURCE}
    artefact = next(iter(WORK_SOURCE.values()))[0] / 'gold.jsonl'
    with artefact.open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            poem = record['poem']
            line = record['line']
            meter = str(line.get('meter') or '')
            weights = gold_weights(line)
            number = str(line['number'])
            label = _poem_label(poem)
            for name, (_, author, title) in WORK_SOURCE.items():
                if not sa.is_work(poem, author, title):
                    continue
                wanted_meter = WORK_POEM_METER.get(name)
                if wanted_meter and str(poem.get('meter') or '') != wanted_meter:
                    continue
                display = gap_marks.WORK_TITLES.get(title, title)
                by_work[name].append(
                    _GoldLine(
                        book=label,
                        line=number,
                        mark_key=f'{author}/{display} {label}.{number}',
                        meter=meter,
                        weights=weights,
                    )
                )
    _GOLD = {name: tuple(entries) for name, entries in by_work.items()}
    return _GOLD


def _impossible_positions(work: str, admitted: dict[str, tuple[str, ...]]) -> frozenset[int]:
    """Return the scan-order positions of a work's gold lines no template admits.

    Args:
        work: The work, as this script names it.
        admitted: The weight strings each template meter admits.

    Returns:
        The zero-based record positions whose gold weights are impossible in their meter.
    """
    found: set[int] = set()
    for position, entry in enumerate(_gold_index()[work]):
        variants = admitted.get(entry.meter)
        if not variants:
            continue
        gold = entry.weights
        if gold is None or len(gold) not in {len(variant) for variant in variants}:
            continue
        if any(len(v) == len(gold) and v[:-1] == gold[:-1] for v in variants):
            continue
        found.add(position)
    return frozenset(found)


def impossible_lines(work: str, admitted: dict[str, tuple[str, ...]]) -> list[dict[str, str]]:
    """Return the gold lines of a work whose weights no template of their meter admits.

    A line is named only when its weights are all known, its length is one a template has, and no
    variant of that length matches it but at the final anceps. A hypermetric line, a line with an
    unknown weight and a line of any other meter are left alone: the test is for a weight sequence
    that cannot be scanned at all, not for one this project's shape happens not to list.

    Args:
        work: The work, as this script names it.
        admitted: The weight strings each template meter admits.

    Returns:
        One entry per impossible line, with its work, book, line number, meter and weights.
    """
    entries = _gold_index()[work]
    found: list[dict[str, str]] = []
    for position in sorted(_impossible_positions(work, admitted)):
        entry = entries[position]
        found.append(
            {
                'work': work,
                'book': entry.book,
                'line': entry.line,
                'meter': entry.meter,
                'gold': entry.weights or '',
            }
        )
    return found


def _marked_keys(
    works: list[str], marks: dict[str, str], wanted: frozenset[str]
) -> dict[str, frozenset[int]]:
    """Return the positions in scan order of each work's wanted review marks.

    A work is matched against its own gold lines and poem meter, because the Catullan scans share
    one title and would otherwise each claim every marked Catullus line. Positions are used rather
    than ``(book, line)`` keys because a work restarting its line numbers in every poem, as the
    Odes do, would otherwise collide.

    Args:
        works: The works this run scores.
        marks: The review's marks, keyed by the citation key the review writes.
        wanted: The mark values to collect.

    Returns:
        One set of zero-based record positions per work.
    """
    index = _gold_index()
    return {
        name: frozenset(
            position
            for position, entry in enumerate(index[name])
            if marks.get(entry.mark_key) in wanted
        )
        for name in works
    }


def _marked_refs(
    works: list[str], selected: dict[str, frozenset[int]]
) -> list[dict[str, str]]:
    """Return the audit entries for selected record positions, with their citations.

    Args:
        works: The works the run scores.
        selected: Record positions by work.

    Returns:
        One ``work``, ``book`` and ``line`` entry per selected position.
    """
    index = _gold_index()
    out: list[dict[str, str]] = []
    for name in works:
        entries = index[name]
        for position in sorted(selected.get(name, frozenset())):
            entry = entries[position]
            out.append({'work': name, 'book': entry.book, 'line': entry.line})
    return out


def marked_lines(works: list[str], marks: dict[str, str]) -> dict[str, frozenset[int]]:
    """Return the lines of each work that carry a mark excluded from the objective.

    A grammar-only line would only reward a stochastic improvement, and a gold-error line is not
    a clean target until its verdict changes, so both are left out; a WONTFIX line stays in the
    objective, and an unscannable line stays in it as a target whose correct output is the
    ``unscannable`` status.

    Args:
        works: The works this run scores.
        marks: The review's marks, keyed by the citation key the review writes.

    Returns:
        One set of zero-based record positions per work.
    """
    return _marked_keys(works, marks, frozenset({gap_marks.GRAMMAR, gap_marks.GOLD}))


def unscannable_lines(works: list[str], marks: dict[str, str]) -> dict[str, frozenset[int]]:
    """Return the lines of each work whose correct output is ``unscannable``.

    Args:
        works: The works this run scores.
        marks: The review's marks, keyed by the citation key the review writes.

    Returns:
        One set of zero-based record positions per work.
    """
    return _marked_keys(works, marks, frozenset({gap_marks.UNSCANNABLE}))


def base_dials() -> dict[str, float]:
    """Return the dial values the search starts from.

    Returns:
        The starting value of every numeric cost that is not a profile amount.
    """
    return {name: value for name, (_, value, _, _) in DIALS.items()}


def write_dials(path: Path, dials: dict[str, float]) -> None:
    """Write the dial part of a vector beside its profile.

    Args:
        path: The JSON file to write.
        dials: The dial values.
    """
    path.write_text(json.dumps(dials, indent=2, sort_keys=True) + '\n', encoding='utf-8')


def read_dials(path: Path) -> dict[str, float]:
    """Return the dials a previous run left beside its best profile.

    Args:
        path: The JSON file, or a path that does not exist.

    Returns:
        The dials it holds, or the code's starting values when it is absent.
    """
    if not path.exists():
        return base_dials()
    data = json.loads(path.read_text(encoding='utf-8'))
    dials = base_dials()
    dials.update({str(name): float(value) for name, value in data.items()})
    return dials


def write_profile(path: Path, amounts: dict[str, int], note: str = 'candidate') -> None:
    """Write a profile the drivers can be charged at.

    Args:
        path: The TOML file to write.
        amounts: Every amount, by its lowercased price name.
        note: What the `[about]` table calls this vector.
    """
    lines = [
        '# Written by spike/anneal_prices.py.',
        '[about]',
        f'name = "{note}"',
        '',
        '[price]',
    ]
    lines.extend(f'{name} = {amounts[name]}' for name in sorted(amounts))
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def write_vector(path: Path, amounts: dict[str, float], note: str = 'candidate') -> None:
    """Write a vector in the form its path names: an integer profile, or a real-numbered JSON file.

    Args:
        path: The file to write; a `.json` suffix carries real numbers.
        amounts: Every amount, by its lowercased price name.
        note: What the profile's `[about]` table calls the vector; JSON has no such table.
    """
    if path.suffix == '.json':
        payload = {name: amounts[name] for name in sorted(amounts)}
        path.write_text(json.dumps(payload, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    else:
        write_profile(path, amounts, note)


def read_vector(path: Path) -> dict[str, float]:
    """Return the vector a previous run's best file holds.

    Args:
        path: A profile or a JSON vector written by `write_vector`.

    Returns:
        Every amount the file names.
    """
    if path.suffix == '.json':
        data = json.loads(path.read_text(encoding='utf-8'))
        return {str(name): float(value) for name, value in data.items()}
    return base_amounts([path])


def base_amounts(paths: list[Path]) -> dict[str, float]:
    """Return the vector the search starts from, the price table with each profile applied.

    Args:
        paths: The profiles to apply in order over the code's own amounts.

    Returns:
        Every amount a profile may name, excluding the amounts that travel as dials.
    """
    amounts = {
        name: int(getattr(prices, name.upper()))
        for name in profiles.names()
        if name not in DIAL_AMOUNTS
    }
    for path in paths:
        amounts.update(profiles.load(path).amounts)
    return amounts


def _remote(function: Callable[..., object]) -> Callable[..., object]:
    """Return the ray remote wrapper, or the plain function when ray is absent."""
    return function if ray is None else ray.remote(function)


@_remote
def _scan_remote(
    name: str,
    argv: list[str],
    records: Path,
    skipped: frozenset[LineRef],
    unscannable: frozenset[LineRef],
    timeout: float,
) -> int:
    """Run one driver and return the number of its lines that are correct.

    Args:
        name: The work's name, used in the error a failed scan raises.
        argv: The driver command, already carrying the profile and dials.
        records: The JSONL file the driver writes.
        skipped: The record positions or legacy keys the sequester leaves out.
        unscannable: The record positions or legacy keys whose output is ``unscannable``.
        timeout: The seconds the scan may take.

    Returns:
        The count of lines that agree with gold, or report ``unscannable`` where required.

    Raises:
        RuntimeError: If the driver fails or times out, with the tail of its output.
    """
    try:
        result = subprocess.run(
            argv, capture_output=True, text=True, timeout=timeout, check=False
        )
    except subprocess.TimeoutExpired as error:
        raise RuntimeError(f'{name}: timed out after {timeout}s') from error
    if result.returncode != 0:
        tail = (result.stderr or result.stdout)[-400:].strip()
        raise RuntimeError(f'{name}: {tail}')
    return agreeing_lines(records, skipped, unscannable)


def evaluate(
    table: dict[str, tuple[list[str], Path]],
    timeout: float,
    skip: dict[str, frozenset[LineRef]] | None = None,
    unscannable: dict[str, frozenset[LineRef]] | None = None,
) -> dict[str, int]:
    """Run every work's scan and return the number of correct lines in each.

    Args:
        table: One ``(argv, records)`` pair per work.
        timeout: The seconds one scan may take.
        skip: The record positions or legacy keys a sequester leaves out, per work.
        unscannable: The record positions or legacy keys whose output is ``unscannable``, per work.

    Returns:
        The correct count per work.

    Raises:
        RuntimeError: If a scan fails or times out, naming the work and the tail of its output.
    """
    omitted = skip or {}
    required = unscannable or {}
    refs = [
        (
            name,
            _scan_remote.remote(
                name,
                argv,
                records,
                omitted.get(name, frozenset()),
                required.get(name, frozenset()),
                timeout,
            ),
        )
        for name, (argv, records) in table.items()
    ]
    try:
        return {name: ray.get(ref) for name, ref in refs}
    except ray.exceptions.RayTaskError as error:
        for _, ref in refs:
            ray.cancel(ref, force=True)
        detail = getattr(error, 'cause', None) or error
        raise RuntimeError(str(detail)) from error


def evaluate_batch(
    amounts_list: list[dict[str, int]],
    dials_list: list[dict[str, float]],
    root: Path,
    limit: int,
    works: list[str],
    timeout: float,
    skip: dict[str, frozenset[LineRef]] | None = None,
    suffix: str = 'toml',
    unscannable: dict[str, frozenset[LineRef]] | None = None,
) -> list[dict[str, int]]:
    """Run every candidate's scans at once and return each candidate's correct counts.

    Args:
        amounts_list: One profile vector per candidate.
        dials_list: One dial vector per candidate.
        root: The directory the candidates' profiles and records go under.
        limit: A line cap for every driver that accepts one, or 0 for every line.
        works: The works to scan.
        timeout: The seconds one scan may take.
        skip: The record positions or legacy keys a sequester leaves out, per work.
        suffix: The vector file's suffix, `toml` for integers and `json` for real numbers.
        unscannable: The record positions or legacy keys whose output is ``unscannable``, per work.

    Returns:
        The correct counts for each candidate, in the order the candidates were given.

    Raises:
        RuntimeError: If a scan fails or times out, naming the work and the tail of its output.
    """
    omitted = skip or {}
    required = unscannable or {}
    refs: list[tuple[int, str, ray.ObjectRef]] = []
    for index, (amounts, dials) in enumerate(zip(amounts_list, dials_list, strict=True)):
        folder = root / f'cand{index}'
        folder.mkdir(parents=True, exist_ok=True)
        for name, (argv, records) in commands(
            amounts, folder, suffix, limit, works, dials
        ).items():
            refs.append(
                (
                    index,
                    name,
                    _scan_remote.remote(
                        name,
                        argv,
                        records,
                        omitted.get(name, frozenset()),
                        required.get(name, frozenset()),
                        timeout,
                    ),
                )
            )
    counts: list[dict[str, int]] = [{} for _ in amounts_list]
    try:
        for index, name, ref in refs:
            counts[index][name] = ray.get(ref)
    except ray.exceptions.RayTaskError as error:
        for _, _, ref in refs:
            ray.cancel(ref, force=True)
        detail = getattr(error, 'cause', None) or error
        raise RuntimeError(str(detail)) from error
    return counts


def propose(
    amounts: dict[str, int],
    dials: dict[str, float],
    sigma: float,
    changes: int,
    rng: random.Random,
    count: int | None = None,
    whole: bool = True,
) -> tuple[dict[str, int], dict[str, float], dict[str, list[float]]]:
    """Return a perturbed vector over every numeric cost.

    A positive amount moves by a log-normal factor, so a price of forty and a price of two take
    the same relative step; a zero amount takes an additive draw from the same scale and is usually
    raised, so the search can discover that a free reading should be charged. A dial is positive
    and always takes the factor, kept inside the range its meaning allows.

    Args:
        amounts: The profile amounts to perturb.
        dials: The command-line dials to perturb.
        sigma: The standard deviation of the log step, in nats.
        changes: The largest number of costs one proposal may move.
        rng: The run's random source.
        count: How many costs to move, or None to draw from one to *changes*.
        whole: Round a moved amount to an integer, or keep the fractional step.

    Returns:
        The perturbed amounts, the perturbed dials, and each moved cost's old and new value, the
        dials named with a ``dial:`` prefix.
    """
    out_amounts = dict(amounts)
    out_dials = dict(dials)
    moved: dict[str, list[float]] = {}
    keys = [('price', name) for name in out_amounts] + [('dial', name) for name in out_dials]
    if count is None:
        count = rng.randint(1, max(1, min(changes, len(keys))))
    count = max(1, min(count, len(keys)))
    for kind, name in rng.sample(keys, count):
        if kind == 'price':
            current = out_amounts[name]
            if current <= 0:
                lift = round(abs(rng.gauss(0.0, sigma * 10.0)))
                new = current + max(1, lift)
            else:
                new = current * math.exp(rng.gauss(0.0, sigma))
                if whole:
                    new = round(new)
                if new == current:
                    if whole:
                        new = current + (1 if rng.random() < 0.5 else -1)
                    else:
                        step = max(0.01, abs(current) * 0.02)
                        new = current + (step if rng.random() < 0.5 else -step)
            new = min(1000, max(0, new))
            if new != current:
                moved[name] = [current, new]
                out_amounts[name] = new
        else:
            _, _, low, high = DIALS[name]
            current = out_dials[name]
            new = round(min(high, max(low, current * math.exp(rng.gauss(0.0, sigma)))), 3)
            if new == current:
                step = max(0.01, round(current * 0.02, 2))
                side = step if rng.random() < 0.5 else -step
                new = round(min(high, max(low, current + side)), 3)
            if new != current:
                moved[f'dial:{name}'] = [current, new]
                out_dials[name] = new
    return out_amounts, out_dials, moved



def scramble_costs(
    amounts: dict[str, int],
    dials: dict[str, float],
    names: list[str],
    sigma: float,
    rng: random.Random,
) -> tuple[dict[str, int], dict[str, float], dict[str, list[float]]]:
    """Return a vector with the named costs corrupted, for the recovery check.

    Args:
        amounts: The profile amounts to corrupt.
        dials: The command-line dials to corrupt.
        names: The costs to move; a dial is named ``dial:NAME``.
        sigma: The standard deviation of the log step, in nats.
        rng: The run's random source.

    Returns:
        The corrupted amounts, the corrupted dials, and each moved cost's old and new value.

    Raises:
        KeyError: If a name is neither an amount nor a dial.
    """
    out_amounts = dict(amounts)
    out_dials = dict(dials)
    moved: dict[str, list[float]] = {}
    for name in names:
        if name.startswith('dial:'):
            key = name[5:]
            _, _, low, high = DIALS[key]
            current = out_dials[key]
            new = round(min(high, max(low, current * math.exp(rng.gauss(0.0, sigma)))), 3)
            if new == current:
                new = round(min(high, max(low, current * (1.0 + sigma))), 3)
            out_dials[key] = new
            moved[f'dial:{key}'] = [current, new]
        else:
            current = out_amounts[name]
            new = min(1000, max(0, round(current * math.exp(rng.gauss(0.0, sigma)))))
            if new == current:
                new = min(1000, max(0, current + (1 if rng.random() < 0.5 else -1)))
            out_amounts[name] = new
            moved[name] = [current, new]
    return out_amounts, out_dials, moved


@dataclass
class ChainState:
    """One chain's current vector and the best vector its own search has reached.

    The current vector is where the chain stands after its Metropolis moves; the best is the
    highest-scoring vector it has itself seen, which is what a neighbouring chain receives when
    states are shared.
    """

    amounts: dict[str, int]
    dials: dict[str, float]
    current: int
    best: int
    best_amounts: dict[str, int]
    best_dials: dict[str, float]


def migrate(
    states: list[ChainState],
    log: Path,
    iteration: int,
    cycle: int,
    start: float,
) -> None:
    """Give each chain its neighbour's best state when that state beats the chain's own best.

    The donation is a ring and is simultaneous: every donor is read from the states as they stood
    when the round began, so a chain cannot pass on a vector it received in the same migration.
    With one chain and no sharing requested the function does nothing.

    Args:
        states: The chains, whose current and best vectors are updated in place.
        log: The JSONL file the sharing events are recorded in.
        iteration: The run's iteration count, for the record.
        cycle: The cycle the sharing happens in.
        start: The run's start, so the record carries the elapsed time.
    """
    if len(states) < 2:
        return
    donors = [(state.best, state.best_amounts, state.best_dials) for state in states]
    for chain, state in enumerate(states):
        best, amounts, dials = donors[(chain + 1) % len(states)]
        if best <= state.best:
            continue
        previous = state.best
        state.amounts = dict(amounts)
        state.dials = dict(dials)
        state.current = best
        state.best = best
        state.best_amounts = dict(amounts)
        state.best_dials = dict(dials)
        with log.open('a', encoding='utf-8') as handle:
            handle.write(
                json.dumps(
                    {'iteration': iteration, 'cycle': cycle, 'sync': True, 'chain': chain,
                     'from': previous, 'to': best, 'elapsed': time.monotonic() - start},
                    ensure_ascii=False,
                )
                + '\n'
            )


def main(argv: list[str] | None = None) -> int:
    """Run the search and print every iteration it keeps.

    Args:
        argv: The command line, or None to read ``sys.argv``.

    Returns:
        The process exit status.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hours', type=float, default=1.0)
    parser.add_argument('--iterations', type=int, default=0)
    parser.add_argument('--cycles', type=int, default=3)
    parser.add_argument('--out', type=Path, default=Path('artefacts/anneal'))
    parser.add_argument(
        '--base',
        type=Path,
        action='append',
        default=None,
        help='profiles to start from, applied in order over the code amounts; the default '
        'vector by default, with each work profile applied over it',
    )
    parser.add_argument('--resume', action='store_true')
    parser.add_argument(
        '--sequester',
        action=argparse.BooleanOptionalAction,
        default=True,
        help='leave out gold lines whose weights no template of their meter admits (default on)',
    )
    parser.add_argument(
        '--sequester-only',
        action='store_true',
        help='write the sequester list to sequestered.jsonl and stop before any scan',
    )
    parser.add_argument(
        '--marks',
        type=Path,
        default=gap_marks.MARKS,
        help='the review marks whose lines are left out of the objective',
    )
    parser.add_argument(
        '--scramble',
        type=int,
        default=0,
        help='corrupt this many costs before searching, to test that the search recovers',
    )
    parser.add_argument(
        '--scramble-costs',
        default='',
        help='comma-separated costs to corrupt instead of drawing them, a dial named dial:NAME',
    )
    parser.add_argument('--scramble-sigma', type=float, default=0.4)
    parser.add_argument('--works', default=','.join(WORK_ARGV))
    parser.add_argument('--limit', type=int, default=0, help='a line cap for a sampled search')
    parser.add_argument('--jobs', type=int, default=0, help='scans at once; 0 uses every core')
    parser.add_argument('--batch', type=int, default=4, help='proposals scored per iteration')
    parser.add_argument(
        '--chains', type=int, default=1, help='independent chains that share their best states'
    )
    parser.add_argument(
        '--sync',
        type=int,
        default=0,
        help='iterations between sharing rounds; 0 shares at the cycle boundaries',
    )
    parser.add_argument('--timeout', type=float, default=900.0, help='seconds one scan may take')
    parser.add_argument('--sigma-start', type=float, default=0.5)
    parser.add_argument('--sigma-end', type=float, default=0.03)
    parser.add_argument('--temperature-start', type=float, default=5.0)
    parser.add_argument('--temperature-end', type=float, default=0.1)
    parser.add_argument('--changes', type=int, default=2)
    parser.add_argument('--seed', type=int, default=1)
    parser.add_argument(
        '--float-amounts',
        action='store_true',
        help='let amounts take fractional values, written as a JSON vector',
    )
    args = parser.parse_args(argv)

    base_paths = args.base or [Path('knowledge/profile/default.toml')]
    works = [name.strip() for name in args.works.split(',') if name.strip()]
    unknown = [name for name in works if name not in WORK_ARGV]
    if unknown:
        parser.error(f'unknown work {unknown[0]!r}')
    kept: list[str] = []
    for name in works:
        missing = [path for path in WORK_NEEDS[name] if not path.exists()]
        if missing:
            print(f'skipping {name}: {missing[0]} is not on this machine', flush=True)
            continue
        kept.append(name)
    if not kept:
        parser.error('no work has its inputs on this machine')
    jobs = args.jobs or (os.cpu_count() or 8)
    ray.init(num_cpus=jobs, include_dashboard=False, log_to_driver=False)
    signal.signal(signal.SIGTERM, _interrupt)
    args.out.mkdir(parents=True, exist_ok=True)
    suffix = 'json' if args.float_amounts else 'toml'
    candidate = args.out / f'candidate.{suffix}'
    best = args.out / f'best.{suffix}'
    best_dials_path = args.out / 'best.dials.json'
    log = args.out / 'search.jsonl'
    sequestered: dict[str, frozenset[int]] = {}
    if args.sequester or args.sequester_only:
        admitted = templates()
        entries: list[dict[str, str]] = []
        for name in kept:
            positions = _impossible_positions(name, admitted)
            sequestered[name] = positions
            index = _gold_index()[name]
            for position in sorted(positions):
                entry = index[position]
                entries.append(
                    {
                        'work': name,
                        'book': entry.book,
                        'line': entry.line,
                        'meter': entry.meter,
                        'gold': entry.weights or '',
                    }
                )
        (args.out / 'sequestered.jsonl').write_text(
            ''.join(json.dumps(entry, ensure_ascii=False) + '\n' for entry in entries),
            encoding='utf-8',
        )
        summary = ', '.join(f'{name} {len(keys)}' for name, keys in sequestered.items())
        print(f'sequestered {len(entries)} lines: {summary}', flush=True)
    marks = gap_marks.Marks.load(args.marks).marks
    marked = marked_lines(kept, marks)
    unscannable = unscannable_lines(kept, marks)
    marked_entries = _marked_refs(kept, marked)
    unscannable_entries = _marked_refs(kept, unscannable)
    (args.out / 'marked.jsonl').write_text(
        ''.join(json.dumps(entry, ensure_ascii=False) + '\n' for entry in marked_entries),
        encoding='utf-8',
    )
    (args.out / 'unscannable.jsonl').write_text(
        ''.join(json.dumps(entry, ensure_ascii=False) + '\n' for entry in unscannable_entries),
        encoding='utf-8',
    )
    marked_summary = ', '.join(f'{name} {len(keys)}' for name, keys in marked.items())
    unscannable_summary = ', '.join(f'{name} {len(keys)}' for name, keys in unscannable.items())
    print(f'marked {len(marked_entries)} lines: {marked_summary}', flush=True)
    print(f'unscannable {len(unscannable_entries)} lines: {unscannable_summary}', flush=True)
    if args.sequester_only:
        return 0
    skipped = {
        name: (sequestered.get(name, frozenset()) | marked[name]) - unscannable[name]
        for name in kept
    }


    pristine_amounts = base_amounts(base_paths)
    pristine_dials = base_dials()
    amounts = dict(pristine_amounts)
    dials = dict(pristine_dials)
    if args.resume and best.exists():
        loaded = read_vector(best)
        amounts.update({name: value for name, value in loaded.items() if name in amounts})
        dials = read_dials(best_dials_path)
        print(f'resuming from {best} and {best_dials_path}', flush=True)

    def score(
        candidate_amounts: dict[str, int], candidate_dials: dict[str, float]
    ) -> dict[str, int]:
        write_vector(candidate, candidate_amounts)
        table = commands(candidate_amounts, args.out, suffix, args.limit, kept, candidate_dials)
        return evaluate(table, args.timeout, skipped, unscannable)

    start = time.monotonic()
    target: int | None = None
    if args.scramble or args.scramble_costs:
        try:
            counts = score(pristine_amounts, pristine_dials)
        except RuntimeError as error:
            print(f'the pristine vector does not score: {error}', file=sys.stderr)
            return 1
        target = sum(counts.values())
        with log.open('a', encoding='utf-8') as handle:
            handle.write(
                json.dumps(
                    {'iteration': -1, 'total': target, 'works': counts, 'pristine': True,
                     'dials': pristine_dials, 'elapsed': 0.0},
                    ensure_ascii=False,
                )
                + '\n'
            )
        print(f'pristine total {target}  {counts}', flush=True)
        chosen = [name.strip() for name in args.scramble_costs.split(',') if name.strip()]
        if chosen:
            scrambled_amounts, scrambled_dials, moved = scramble_costs(
                pristine_amounts,
                pristine_dials,
                chosen,
                args.scramble_sigma,
                random.Random(args.seed),
            )
        else:
            scrambled_amounts, scrambled_dials, moved = propose(
                pristine_amounts,
                pristine_dials,
                args.scramble_sigma,
                args.scramble,
                random.Random(args.seed),
                count=args.scramble,
                whole=not args.float_amounts,
            )
        amounts, dials = scrambled_amounts, scrambled_dials
        print(f'scrambled {moved}', flush=True)
    try:
        counts = score(amounts, dials)
    except RuntimeError as error:
        print(f'the starting vector does not score: {error}', file=sys.stderr)
        return 1
    incumbent = sum(counts.values())
    best_total = incumbent
    write_vector(best, amounts, 'best')
    write_dials(best_dials_path, dials)
    with log.open('a', encoding='utf-8') as handle:
        handle.write(
            json.dumps(
                {'iteration': 0, 'total': incumbent, 'works': counts, 'changed': {},
                 'dials': dials, 'sigma': None, 'accepted': True,
                 'cycle': 0, 'elapsed': 0.0},
                ensure_ascii=False,
            )
            + '\n'
        )
    print(f'iteration 0  total {incumbent}  {counts}', flush=True)


    cycles = max(1, args.cycles)
    if args.iterations:
        per_cycle = max(1, args.iterations // cycles)
        cycle_seconds = 0.0
    else:
        per_cycle = 0
        cycle_seconds = args.hours * 3600.0 / cycles
    chains = max(1, args.chains)
    states = [
        ChainState(dict(amounts), dict(dials), incumbent, incumbent, dict(amounts), dict(dials))
        for _ in range(chains)
    ]
    if chains > 1:
        print(f'{chains} chains, sharing their best states between the cycles', flush=True)
    iteration = 0
    for cycle in range(1, cycles + 1):
        rngs = [
            random.Random(args.seed * 10000 + cycle * 100 + chain)
            for chain in range(chains)
        ]
        cycle_start = time.monotonic()
        local = 0
        if cycle > 1:
            migrate(states, log, iteration, cycle, start)
        while True:
            if args.iterations:
                if local >= per_cycle:
                    break
            elif time.monotonic() - cycle_start >= cycle_seconds:
                break
            local += 1
            iteration += 1
            if args.iterations:
                fraction = (local - 1) / per_cycle
            else:
                fraction = min(1.0, (time.monotonic() - cycle_start) / cycle_seconds)
            sigma = args.sigma_end + (args.sigma_start - args.sigma_end) * (1.0 - fraction)
            temperature = args.temperature_end + (
                args.temperature_start - args.temperature_end
            ) * (1.0 - fraction)
            batch = max(1, args.batch)
            proposals = [
                [
                    propose(
                        state.amounts, state.dials, sigma, args.changes, rngs[chain],
                        whole=not args.float_amounts,
                    )
                    for _ in range(batch)
                ]
                for chain, state in enumerate(states)
            ]
            flat = [entry for group in proposals for entry in group]
            began = time.monotonic()
            try:
                flat_counts = evaluate_batch(
                    [entry[0] for entry in flat],
                    [entry[1] for entry in flat],
                    args.out / 'candidates',
                    args.limit,
                    kept,
                    args.timeout,
                    sequestered,
                    suffix,
                    unscannable,
                )
            except RuntimeError as error:
                print(f'cycle {cycle} iteration {local} failed: {error}', flush=True)
                with log.open('a', encoding='utf-8') as handle:
                    handle.write(
                        json.dumps(
                            {'iteration': iteration, 'cycle': cycle, 'local': local,
                             'error': str(error), 'changed': {}, 'dials': states[0].dials,
                             'sigma': sigma, 'accepted': False,
                             'elapsed': time.monotonic() - start},
                            ensure_ascii=False,
                        )
                        + '\n'
                    )
                continue
            for chain, state in enumerate(states):
                group = proposals[chain]
                batch_counts = flat_counts[chain * batch:(chain + 1) * batch]
                totals = [sum(candidate.values()) for candidate in batch_counts]
                pick = max(range(len(totals)), key=totals.__getitem__)
                proposal_amounts, proposal_dials, moved = group[pick]
                counts = batch_counts[pick]
                total = totals[pick]
                gain = total - state.current
                accepted = gain >= 0 or rngs[chain].random() < math.exp(
                    gain / max(temperature, 1e-9)
                )
                before = state.current
                if accepted:
                    state.amounts = proposal_amounts
                    state.dials = proposal_dials
                    state.current = total
                    if total > state.best:
                        state.best = total
                        state.best_amounts = dict(proposal_amounts)
                        state.best_dials = dict(proposal_dials)
                    if total > best_total:
                        best_total = total
                        write_vector(best, proposal_amounts, 'best')
                        write_dials(best_dials_path, proposal_dials)
                with log.open('a', encoding='utf-8') as handle:
                    handle.write(
                        json.dumps(
                            {'iteration': iteration, 'cycle': cycle, 'local': local,
                             'chain': chain, 'total': total, 'current': before,
                             'best': best_total, 'chain_best': state.best,
                             'works': counts, 'changed': moved,
                             'dials': proposal_dials, 'sigma': sigma,
                             'temperature': temperature, 'accepted': accepted,
                             'candidates': totals,
                             'elapsed': time.monotonic() - start,
                             'seconds': time.monotonic() - began},
                            ensure_ascii=False,
                        )
                        + '\n'
                    )
                mark = 'kept' if accepted else '     '
                label = f'chain {chain}  ' if chains > 1 else ''
                print(
                    f'{label}cycle {cycle}  iteration {local:4d}  sigma {sigma:.3f}  '
                    f'temp {temperature:.2f}  total {total}  {counts}  {mark}',
                    flush=True,
                )
            if args.sync and iteration % args.sync == 0:
                migrate(states, log, iteration, cycle, start)
    if target is not None:
        verdict = 'recovered' if best_total >= target else 'not recovered'
        print(f'validation: best {best_total} vs pristine {target}: {verdict}', flush=True)
    print(f'best total {best_total}; vector at {best} and {best_dials_path}', flush=True)
    ray.shutdown()
    return 0


def _interrupt(_signum: int, _frame: object) -> None:
    """Turn SIGTERM into the interruption Ctrl-C raises, so the best stays written.

    Args:
        _signum: The signal number, unused.
        _frame: The interrupted frame, unused.
    """
    raise KeyboardInterrupt


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print(
            'interrupted; best.toml and best.dials.json hold the best vector written',
            flush=True,
        )
        raise SystemExit(130) from None

