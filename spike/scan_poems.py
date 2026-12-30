"""Scan a work's poems in the shapes its poem register chooses.

The line shapes come from `knowledge/meters/latin.toml`, the stanza structures from
`knowledge/meters/structures.toml`, and the poem-to-structure mapping from `knowledge/poems/*.toml`.
This is the only scanner driver: the register decides the shape of every line, and the JSONL
record names both the line shape and the poem structure actually used.
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path
from string import ascii_lowercase
from typing import Any, TextIO

import audit
import meter
import poem_shapes
import reader
import scan_common as sa
import scanner
import shapes
from grammar import Cases
from lattice import token_of
from quantities import CENTRE, CHARGE, GATE, STEEPNESS, Shape
from reader import Reader

from autoscanner import prices
from autoscanner.marks import marks_of
from autoscanner.model import Line
from autoscanner.oracles import PedecertoWord, agree, load_pedecerto
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile


def _duplicate_title(base: str, index: int) -> str:
    """Return a title with its duplicate suffix, the first unsuffixed and later ones b, c.

    Args:
        base: The canonical title before disambiguation.
        index: The zero-based duplicate index within the author and title.

    Returns:
        The title with no suffix for the first, then ``b``, ``c`` and so on.
    """
    if index == 0:
        return base
    suffix = ascii_lowercase[index] if index < len(ascii_lowercase) else str(index)
    return f'{base}{suffix}'


def read_poems(
    artefact: Path,
    author: str,
    work: str,
    poem_meter: str | None,
    selected: set[str] | None,
    limit: int,
) -> list[tuple[str, list[tuple[str, Line]]]]:
    """Read one work's poems, grouped by canonical title, filtering by poem meter or title.

    Args:
        artefact: The directory holding ``gold.jsonl``.
        author: The author the work is filed under.
        work: The work as the corpus names it.
        poem_meter: The poem-level meter filter, or None for every poem in the work.
        selected: Canonical poem titles to keep, or None for every selected poem.
        limit: The greatest number of lines to return, or 0 for all.

    Returns:
        Each poem's canonical title with its lines in corpus order. Repeated titles receive
        ``b``, ``c`` and later suffixes in the order the corpus gives them.
    """
    groups: dict[
        tuple[tuple[str, str], ...],
        tuple[dict[str, object], list[tuple[str, Line]]],
    ] = {}
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            poem = record['poem']
            if not sa.is_work(poem, author, work):
                continue
            identity = tuple(
                (str(key), '' if value is None else str(value))
                for key, value in sorted(poem.items())
            )
            group = groups.get(identity)
            if group is None:
                group = (poem, [])
                groups[identity] = group
            group[1].append((sa.book_of(poem), Line.from_dict(record['line'])))
    seen: Counter[str] = Counter()
    out: list[tuple[str, list[tuple[str, Line]]]] = []
    count = 0
    for poem, poem_lines in groups.values():
        base = sa.poem_title(poem)
        duplicate = seen[base]
        seen[base] += 1
        title = _duplicate_title(base, duplicate)
        if poem_meter is not None and str(poem.get('meter') or '') != poem_meter:
            continue
        if selected is not None and title not in selected:
            continue
        if limit:
            if count >= limit:
                break
            lines = poem_lines[: limit - count]
        else:
            lines = poem_lines
        count += len(lines)
        out.append((title, lines))
        if limit and count >= limit:
            break
    return out


def measure(
    poems: list[tuple[str, list[tuple[str, Line]]]],
    author: str,
    work: str,
    register: dict[tuple[str, str], poem_shapes.PoemShapes],
    settings: dict[str, object],
    scan_reader: Reader,
    out: Path,
    rerank: bool = False,
    pedecerto: dict[tuple[str, str], tuple[PedecertoWord, ...]] | None = None,
) -> Counter[str]:
    """Scan every line of each poem in the structure its register entry states.

    Args:
        poems: The selected poems, each canonical title with its book-labelled lines.
        author: The author the work is filed under.
        work: The work as the corpus names it.
        register: The loaded poem register.
        settings: The parsed shape settings.
        scan_reader: The reader that turns words into readings.
        out: The JSONL file to write one record per line to.
        rerank: Whether to re-rank the three cheapest parses after scanning.
        pedecerto: Optional second oracle keyed by book and line number.

    Returns:
        The counters the report is printed from.

    Raises:
        poem_shapes.RegisterError: If a poem has no register entry.
    """
    counts: Counter[str] = Counter()
    soft_shapes = poem_shapes.soft_shapes(settings)
    boundary = audit.boundary(scan_reader.roles) if not rerank else None
    handle = out.open('w', encoding='utf-8')
    try:
        for title, lines in poems:
            plan = poem_shapes.lookup(author, title, register)
            for index, (book, line) in enumerate(lines):
                counts['lines'] += 1
                shape = plan.shape_for(index)
                meter.build(name=shape)
                soft = prices.SOFT_POSITION_COST if shape in soft_shapes else 0
                if scan_reader.soft_position != soft:
                    scan_reader.soft_position = soft
                    scan_reader._cache.clear()
                tokens = [
                    token_of(sa.input_text(word.text), scan_reader.profiles)
                    for word in line.words
                ]
                if rerank:
                    scan = scanner.scan_line(tokens, scan_reader, alternatives=3)
                    if scan_reader.nuclei is not None:
                        scan = audit.rerank(scan, tokens, scan_reader.nuclei, scan_reader.roles)
                else:
                    scan = scanner.scan_line(tokens, scan_reader, alternatives=3, boundary=boundary)
                counts[f'shape:{shape}'] += 1
                counts[f'structure:{plan.structure}'] += 1
                counts[f'status:{scan.status}'] += 1
                ours = marks_of([weight for option in scan.options for weight in option.weights])
                theirs = sa.gold_marks(line)
                same = agree(ours, theirs, free=frozenset(scan.free))
                counts['sequence_agree'] += same
                counts[f'agree:{shape}'] += same
                counts['sequence_strict'] += agree(ours, theirs)
                counts['sequence_same_length'] += len(ours) == len(theirs)
                ped = pedecerto.get((book, line.number)) if pedecerto is not None else None
                record = sa._record(book, line, scan, tokens, ped)
                record['shape'] = shape
                record['structure'] = plan.structure
                print(json.dumps(record, ensure_ascii=False), file=handle)
    finally:
        handle.close()
    return counts


def report(counts: Counter[str], stream: TextIO) -> None:
    """Print the line, status and per-shape agreement totals.

    Args:
        counts: The counters :func:`measure` returned.
        stream: Where the report goes.
    """
    lines = counts['lines'] or 1
    print(f'lines {counts["lines"]}', file=stream)
    for name in sorted(key for key in counts if key.startswith('shape:')):
        print(f'  {name[6:]:<28} {counts[name]:6d}', file=stream)
    for name in sorted(key for key in counts if key.startswith('structure:')):
        print(f'  {name[10:]:<28} {counts[name]:6d}', file=stream)
    for status in ('ok', 'hypermetric', 'partial', 'unscannable'):
        found = counts[f'status:{status}']
        print(f'  {status:<12} {found:6d}  {found / lines:8.4%}', file=stream)
    for label, key in (
        ('line ~ gold', 'sequence_agree'),
        ('line = gold', 'sequence_strict'),
        ('line = gold length', 'sequence_same_length'),
    ):
        print(f'  {label:<22} {counts[key]:6d}  {counts[key] / lines:8.4%}', file=stream)
    for key in sorted(key for key in counts if key.startswith('agree:')):
        shape = key[6:]
        found = counts[f'shape:{shape}'] or 1
        print(f'  {shape} ~ gold {counts[key]:6d}  agree {counts[key] / found:8.4%}', file=stream)


def _meta(
    args: argparse.Namespace,
    settings: reader.ReaderSettings,
    chosen: dict[str, str],
) -> dict[str, Any]:
    """Return the sidecar metadata for a run.

    Args:
        args: The parsed command line.
        settings: The reader settings used.
        chosen: The register entries selected, by poem key.

    Returns:
        The metadata, ready to serialise.
    """
    return {
        'generator': 'spike/scan_poems.py',
        'schema': 3,
        'written': datetime.datetime.now(tz=datetime.UTC).isoformat(timespec='seconds'),
        'work': {
            'author': args.author,
            'work': args.work,
            'poem_meter': args.poem_meter,
            'poems': args.poem,
        },
        'prices': sa.price_table(),
        'profile': str(args.profile),
        'audit': 'none' if args.rerank else 'inline',
        'shapes': dict(chosen),
        'sources': {
            'artefact': str(args.artefact),
            'lexicon': str(settings.lexicon),
            'collatinus_lookup': (
                None if settings.collatinus_lookup is None else str(settings.collatinus_lookup)
            ),
            'counts': None if settings.counts is None else str(settings.counts),
            'names': None if settings.names is None else str(settings.names),
            'clusters': None if settings.clusters is None else str(settings.clusters),
            'nuclei': None if settings.nuclei is None else str(settings.nuclei),
            'roles': None if settings.roles is None else str(settings.roles),
            'finals': None if settings.finals is None else str(settings.finals),
            'lemmas': None if settings.lemmas is None else str(settings.lemmas),
            'quantities': None if settings.quantities is None else str(settings.quantities),
            'pedecerto': None if args.pedecerto is None else str(args.pedecerto),
        },
    }


def main(argv: list[str] | None = None) -> int:
    """Scan one work's poems with shapes selected by the poem register.

    Args:
        argv: The command line, or None to read ``sys.argv``.

    Returns:
        The process exit status.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artefact', type=Path, default=Path('artefacts/gold'))
    parser.add_argument('--lexicon', type=Path, default=Path('artefacts/lexicon'))
    parser.add_argument(
        '--collatinus-lookup',
        type=Path,
        default=None,
        help=(
            'external collatinus-lookup executable, adding live readings at cost 3; '
            'discovered by default when present, and left out with --without collatinus'
        ),
    )
    parser.add_argument('--counts', type=Path, default=None)
    parser.add_argument('--clusters', type=Path, default=None)
    parser.add_argument('--names', type=Path, default=None)
    parser.add_argument('--nuclei', type=Path, default=None)
    parser.add_argument('--roles', type=Path, default=None)
    parser.add_argument('--finals', type=Path, default=None)
    parser.add_argument('--lemmas', type=Path, default=None)
    parser.add_argument('--quantities', type=Path, default=None)
    parser.add_argument('--quantities-charge', type=float, default=CHARGE)
    parser.add_argument('--quantities-gate', type=float, default=GATE)
    parser.add_argument('--quantities-shape', type=Shape, choices=list(Shape), default=Shape.RAMP)
    parser.add_argument('--quantities-centre', type=float, default=CENTRE)
    parser.add_argument('--quantities-steepness', type=float, default=STEEPNESS)
    parser.add_argument('--quantities-shifted', action='store_true')
    parser.add_argument('--quantities-skip-final', action='store_true')
    parser.add_argument('--rerank', action='store_true')
    parser.add_argument('--nucleus-max', type=int, default=None)
    parser.add_argument('--nucleus-exponent', type=float, default=None)
    parser.add_argument('--macron-join', type=int, default=None)
    parser.add_argument('--case', type=Path, default=None)
    parser.add_argument('--case-charge', type=int, default=0)
    parser.add_argument('--lemma-charge', type=int, default=0)
    parser.add_argument('--lemma-final-charge', type=float, default=prices.LEMMA_FINAL_COST)
    parser.add_argument('--keep-macra', action='store_true')
    parser.add_argument('--author', default='Catullus')
    parser.add_argument('--work', default='Poems')
    parser.add_argument('--poem-meter', default=None)
    parser.add_argument(
        '--poem', default=None, help='comma-separated canonical poem titles'
    )
    parser.add_argument('--pedecerto', type=Path, default=None)
    parser.add_argument('--onset', action='append', default=[])
    parser.add_argument('--strict-onsets', action='store_true')
    parser.add_argument('--count-penalty', type=int, default=None)
    parser.add_argument('--division-penalty', type=int, default=None)
    parser.add_argument('--unsupported-long', type=int, default=None)
    parser.add_argument('--caesura-cost', type=int, default=None)
    parser.add_argument('--limit', type=int, default=0)
    parser.add_argument(
        '--accusative-is-cost',
        type=float,
        default=None,
        help='override the profile price for noun -is genitives as archaic -is accusative plurals',
    )
    parser.add_argument('--out', type=Path, default=Path('artefacts/catullus-scan.jsonl'))
    parser.add_argument(
        '--profile',
        type=Path,
        default=None,
        help='override the author profile named by the poem register',
    )
    parser.add_argument(
        '--without',
        default='',
        help='comma-separated artefacts to skip, including collatinus',
    )
    args = parser.parse_args(argv)

    skipped = {name.strip() for name in args.without.split(',') if name.strip()}
    if args.nucleus_max is not None:
        prices.NUCLEUS_MAX_COST = args.nucleus_max
    if args.nucleus_exponent is not None:
        prices.NUCLEUS_EXPONENT = args.nucleus_exponent
    if args.macron_join is not None:
        prices.MACRON_JOIN_COST = args.macron_join
    sa.STRIP_MACRA = not args.keep_macra
    register = poem_shapes.load_poems()
    if args.profile is None:
        args.profile = poem_shapes.author_profile(args.author) or shapes.PROFILE
    meter.build(args.profile)
    if args.count_penalty is not None:
        prices.COUNT_PENALTY = args.count_penalty
    if args.division_penalty is not None:
        prices.DIVISION_PENALTY = args.division_penalty
    if args.unsupported_long is not None:
        prices.UNSUPPORTED_LONG_COST = args.unsupported_long
    if args.caesura_cost is not None:
        prices.CAESURA_COST = args.caesura_cost
    cases = Cases.load(args.case) if args.case is not None else None
    settings = reader.settings_for(
        lexicon=args.lexicon,
        work=args.work,
        skipped=skipped,
        counts=args.counts,
        names=args.names,
        clusters=args.clusters,
        nuclei=args.nuclei,
        roles=args.roles,
        finals=args.finals,
        lemmas=args.lemmas,
        quantities=args.quantities,
        charge=args.quantities_charge,
        gate=args.quantities_gate,
        final=not args.quantities_skip_final,
        shape=args.quantities_shape,
        centre=args.quantities_centre,
        steepness=args.quantities_steepness,
        shifted=args.quantities_shifted,
        cases=cases,
        case_charge=args.case_charge,
        lemma_charge=args.lemma_charge,
        lemma_final_charge=args.lemma_final_charge,
        entails=not args.rerank,
        strict_onsets=args.strict_onsets,
        correption=True,
        accusative_is_charge=args.accusative_is_cost,
        collatinus_lookup=args.collatinus_lookup,
    )
    scan_reader, _ = reader.reader(settings)
    if args.onset:
        scan_reader.rules = replace(
            scan_reader.rules, onsets=scan_reader.rules.onsets | frozenset(args.onset)
        )
    selected = {piece.strip() for piece in args.poem.split(',')} if args.poem else None
    poems = read_poems(
        args.artefact, args.author, args.work, args.poem_meter, selected, args.limit
    )
    chosen = {
        f'{args.author}/{title}': poem_shapes.lookup(
            args.author, title, register
        ).structure
        for title, _ in poems
    }
    profiles = OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )
    pedecerto = (
        load_pedecerto(args.pedecerto, profiles) if args.pedecerto is not None else None
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    counts = measure(
        poems,
        args.author,
        args.work,
        register,
        poem_shapes.load_settings(),
        scan_reader,
        args.out,
        args.rerank,
        pedecerto,
    )
    meta = _meta(args, settings, chosen)
    meta['lines'] = counts['lines']
    args.out.with_suffix('.meta.json').write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + '\n', encoding='utf-8'
    )
    report(counts, sys.stdout)
    print(f'records: {args.out}  meta: {args.out.with_suffix(".meta.json")}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

