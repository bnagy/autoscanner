r"""Review a gap report in a local page, and mark lines for the reports to leave out.

The page serves the same per-line block the text report prints, one line at a time, and writes a
verdict to the marks sidecar beside the scan: `grammar-only` when a syntax oracle would recover the
scan's reading and make it right, `gold-error` when the gold oracle is wrong, `unscannable` when the
text has no legal scansion in its meter, and `WONTFIX` when the review accepts the residual gap.
Grammar-only is a fix-later mark, not a claim that the current scan is right. A later gap report
leaves out gold errors and unscannable lines, and leaves out grammar-only lines unless it runs with
`--grammar`; a `WONTFIX` line stays in every report. The marks are written by the reviewer in the
page and never by an agent.

    /Users/ben/venv/py314/bin/python spike/gap_review.py --scan artefacts/epodes-scan.jsonl

The page is served on localhost; nothing leaves the machine. The hexameter and elegiac reports are
read through `spike/mismatches.py` and the iambic through `spike/iambic_gaps.py`, so the page and
the text report show one block from one place.
"""

from __future__ import annotations

import argparse
import json
import threading
import webbrowser
from collections import Counter
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import iambic_gaps
import mismatches
import scan_common as sa
from gap_marks import WORK_TITLES, Marks, line_key, title_of

from autoscanner.model import Line
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile


@dataclass(frozen=True, slots=True)
class Gap:
    """One line of a gap report, as the page and the report show it."""

    key: str
    mark_key: str
    title: str
    text: str
    kind: str
    block: str

    def as_dict(self, mark: str | None) -> dict[str, object]:
        """Return the page's view of the line.

        Args:
            mark: The verdict the review has given it, or None.

        Returns:
            The line as the page's JSON holds it.
        """
        return {
            'key': self.key,
            'mark_key': self.mark_key,
            'title': self.title,
            'text': self.text,
            'kind': self.kind,
            'block': self.block,
            'mark': mark,
        }


@dataclass(frozen=True, slots=True)
class Summary:
    """A report's counters, and the provenance its summary prints."""

    counters: Counter[str]
    sources: list[str]
    work: str

    def lines(self, marked: int) -> list[str]:
        """Return the summary with the review's live count of marked-off lines.

        Args:
            marked: How many of the scan's lines the review has marked off so far.

        Returns:
            The summary lines :func:`mismatches.summary` prints.
        """
        counters = Counter(self.counters)
        counters['marked'] = marked
        return mismatches.summary(counters, self.sources, self.work)


@dataclass(frozen=True, slots=True)
class Collected:
    """One scan as the page reads it: its gap lines and its report's summary."""

    gaps: list[Gap]
    summary: Summary | None = None


#: The directory the page lists scans from, and the suffix a scan's records carry.
SCAN_DIR = Path('artefacts')
SCAN_SUFFIX = '-scan.jsonl'


def scan_names(directory: Path = SCAN_DIR) -> list[str]:
    """Return the scans the page may open, by file name.

    Args:
        directory: The directory the scans live in.

    Returns:
        The names of the scan files, sorted; empty when the directory is absent.
    """
    return sorted(path.name for path in directory.glob(f'*{SCAN_SUFFIX}'))


def _meta_of(scan: Path) -> dict[str, object]:
    """Return the metadata written beside a scan, or nothing when the sidecar is absent.

    Args:
        scan: The scan's JSONL.

    Returns:
        The sidecar's contents, or an empty mapping.
    """
    path = scan.with_suffix('.meta.json')
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding='utf-8'))
    return data if isinstance(data, dict) else {}


#: Poem-level structures the iambic report reads as stanzas of ia3 and ia2.
IAMBIC_POEM_METERS = frozenset({'iambic_strophe', 'epode_iambic_strophe'})


def _driver_of(meta: dict[str, object], fallback: str) -> str:
    """Return the driver a scan was produced by, as its metadata names it.

    Args:
        meta: The scan's metadata.
        fallback: The driver to use when the metadata does not name one.

    Returns:
        The driver's name, which is one of the review's own choices.
    """
    generator = str(meta.get('generator') or '')
    if generator.endswith('scan_poems.py'):
        work = meta.get('work')
        if isinstance(work, dict) and (
            work.get('meter') or str(work.get('poem_meter') or '') in IAMBIC_POEM_METERS
        ):
            return 'iambic'
        sources = meta.get('sources')
        if isinstance(sources, dict) and sources.get('pedecerto'):
            return 'hexameter'
        return 'elegiac'
    return fallback


@dataclass(frozen=True, slots=True)
class Run:
    """The settings a page reads scans with, and the fallbacks for a scan that says nothing."""

    driver: str
    artefact: Path
    author: str
    work: str
    meter: str = 'iambic_strophe'
    poem_meter: str = 'elegy'
    pedecerto: Path | None = None
    kind: str = 'gold'
    counts: Path | None = None
    names: Path | None = None
    meta: Path | None = None

    def reconcile(self, scan: Path, collected: Collected, marks: Marks) -> None:
        """Clear stale fix-later marks for lines in *scan* that now match.

        Args:
            scan: The scan's JSONL.
            collected: The gaps and summary collected from *scan*.
            marks: The review's marks, updated in memory and on disk.
        """
        meta = _meta_of(scan)
        work = meta.get('work')
        work = work if isinstance(work, dict) else {}
        author = str(work.get('author') or self.author)
        title = str(work.get('work') or self.work)
        gap_keys = {gap.mark_key for gap in collected.gaps}
        matched: set[str] = set()
        with scan.open(encoding='utf-8') as handle:
            for raw in handle:
                record = json.loads(raw)
                matched.add(
                    line_key(
                        author,
                        title,
                        str(record['book']),
                        str(record['line']),
                    )
                )
        marks.clear_fixed(matched - gap_keys)

    def collect(self, scan: Path) -> Collected:
        """Return one scan's gaps and summary, taking its work and driver from its metadata.

        A scan's sidecar records the work it scanned and the driver that wrote it, so a page can
        switch between scans of different works and meters without being restarted. The command
        line's settings stand in when the sidecar is absent, as it is for a scan written before the
        sidecars existed.

        Args:
            scan: The scan's JSONL.

        Returns:
            The lines the report separates, and the summary where the driver's report has one.

        Raises:
            ValueError: If a hexameter scan has no pedecerto file to read its evidence from.
        """
        meta = _meta_of(scan)
        work = meta.get('work')
        work = work if isinstance(work, dict) else {}
        driver = _driver_of(meta, self.driver)
        author = str(work.get('author') or self.author)
        title = str(work.get('work') or self.work)
        if driver == 'iambic':
            meter = str(work.get('meter') or work.get('poem_meter') or self.meter)
            return Collected(collect_iambic(scan, self.artefact, author, title, meter))
        if driver == 'elegiac':
            poem_meter = str(work.get('poem_meter') or self.poem_meter)
            return Collected(collect_elegiac(scan, self.artefact, author, title, poem_meter))
        pedecerto = self._pedecerto_of(meta)
        if pedecerto is None:
            raise ValueError(f'{scan} is a hexameter scan and no pedecerto file is named')
        return collect_hexameter(
            scan,
            self.artefact,
            author,
            title,
            pedecerto,
            self.kind,
            self.counts,
            self.names,
            self.meta,
        )

    def _pedecerto_of(self, meta: dict[str, object]) -> Path | None:
        """Return the second oracle a scan names, or the one the command line gave.

        Args:
            meta: The scan's metadata.

        Returns:
            The pedecerto file, or None when neither the scan nor the page names one.
        """
        sources = meta.get('sources')
        if isinstance(sources, dict) and sources.get('pedecerto'):
            return Path(str(sources['pedecerto']))
        return self.pedecerto



def collect_iambic(
    scan: Path, artefact: Path, author: str, work: str, meter: str
) -> list[Gap]:
    """Return the iambic report's disagreeing lines.

    Args:
        scan: The scan's JSONL.
        artefact: The directory holding ``gold.jsonl``.
        author: The author the gold artefact files the work under.
        work: The work, as the corpus names it.
        meter: The corpus label the run scanned.

    Returns:
        The lines the report separates, with the block the text report prints.

    Raises:
        ValueError: If the scan and the corpus hold different numbers of lines.
    """
    records = iambic_gaps.read_scan(scan)
    gold = [
        (book, line)
        for book, line in sa.read_lines(artefact, 0, None, author, work)
        if line.meter == meter
    ]
    numbers = iambic_gaps.poems(artefact, author, work, meter)
    if len(records) != len(gold):
        raise ValueError(f'{scan} holds {len(records)} records and the corpus {len(gold)} lines')
    out: list[Gap] = []
    for record, poem, (_book, line) in zip(records, numbers, gold, strict=True):
        name = str(record.get('shape') or iambic_gaps.METRA_NAME[line.index % 2])
        block, kind = iambic_gaps.blocks(
            record, line, str(record['line']), f'{work} {poem}', name
        )
        if kind == 'agree':
            continue
        out.append(
            Gap(
                key=f'{work} {poem}.{record["line"]}',
                mark_key=line_key(author, work, poem, record['line']),
                title=title_of(work, poem, record['line']),
                text=' '.join(word.text for word in line.words),
                kind=kind,
                block='\n'.join(block),
            )
        )
    return out


def _poem_label(poem: dict[str, object]) -> str:
    """Return the poem's number within its work, with the book when the corpus has one.

    Args:
        poem: The gold record's ``poem`` field.

    Returns:
        The number, or ``book.number`` where the poem sits in a book.
    """
    number = str(poem.get('number') or '')
    if str(poem.get('subwork') or '').strip():
        return f'{sa.book_of(poem)}.{number}'
    return number


def collect_elegiac(
    scan: Path,
    artefact: Path,
    author: str,
    work: str,
    poem_meter: str = 'elegy',
) -> list[Gap]:
    """Return the elegiac report's disagreeing lines.

    Records are paired positionally with the gold lines the run scanned, in corpus order: the
    corpus restarts line numbers in every poem, and an Odes book numbers its poems within the book,
    so neither key alone identifies a line. The requested poem meter then selects the pairs to
    review. A line gold agrees with, and a line the record marks as forgiven, is left out.

    Args:
        scan: The scan's JSONL.
        artefact: The directory holding ``gold.jsonl``.
        author: The author the gold artefact files the work under.
        work: The work, as the corpus names it.
        poem_meter: The poem-level meter the run selected.

    Returns:
        The lines the report separates, with the block the text report prints.

    Raises:
        ValueError: If the scan and the gold lines it was run over do not have the same count.
    """
    profiles = OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )
    meta_data = _meta_of(scan)
    run_sources = meta_data.get('sources') or {}
    assert isinstance(run_sources, dict)
    meta_work = meta_data.get('work')
    meta_work = meta_work if isinstance(meta_work, dict) else {}
    scan_meter = str(meta_work.get('poem_meter') or '')
    selected = meta_work.get('poems')
    wanted_titles = (
        {piece.strip() for piece in str(selected).split(',')} if selected else None
    )
    counts_table = mismatches._load_counts(mismatches._as_path(run_sources.get('counts')))
    names_table = mismatches._load_counts(mismatches._as_path(run_sources.get('names')))
    gold_entries: list[tuple[dict[str, object], Line]] = []
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            poem = record['poem']
            if not sa.is_work(poem, author, work):
                continue
            if scan_meter and str(poem.get('meter') or '') != scan_meter:
                continue
            if wanted_titles is not None and sa.poem_title(poem) not in wanted_titles:
                continue
            gold_entries.append((poem, Line.from_dict(record['line'])))
    with scan.open(encoding='utf-8') as handle:
        records = [json.loads(raw) for raw in handle]
    if len(records) != len(gold_entries):
        raise ValueError(
            f'{scan} holds {len(records)} records and the corpus {len(gold_entries)} lines'
        )
    out: list[Gap] = []
    for record, (poem, line) in zip(records, gold_entries, strict=True):
        if str(poem.get('meter') or '') != poem_meter:
            continue
        poem_work = str(poem.get('work') or work)
        poem_label = _poem_label(poem)
        line_number = str(record['line'])
        title = title_of(poem_work, poem_label, line_number)
        mark_key = line_key(author, poem_work, poem_label, line_number)
        ours = mismatches.ours_cells(record)
        gold_cells = mismatches.gold_cells(line)
        shape = str(record.get('shape') or mismatches.shape_of(line.meter))
        weights = ''.join(
            cell.mark for cell in ours if not cell.removed and cell.mark in ('S', 'w')
        )
        free = mismatches.free_positions(shape, weights)
        if mismatches.agrees(ours, gold_cells, free) or mismatches._forgiven(record):
            continue
        block = mismatches.render(
            mismatches.Record(
                book=f'{WORK_TITLES.get(poem_work, poem_work)} {poem_label}',
                number=line_number,
                text=' '.join(str(word['text']) for word in record['words']),
                status=str(record['status']),
                marks=str(record['marks']),
                ours=ours,
                gold=gold_cells,
                licences=tuple(record.get('licences') or ()),
                evidence=mismatches.evidence_of(
                    record, profiles, counts_table, names_table
                ),
                meter=mismatches.meter_of(record, line.meter),
                shape=shape,
            )
        )
        alternatives = record.get('alternatives') or []
        if alternatives:
            extra = [f'   1. cost {int(record["cost"]):3d}  {record["marks"]}']
            extra.extend(
                f'   {rank}. cost {int(option["cost"]):3d}  {option["marks"]}'
                for rank, option in enumerate(alternatives, start=2)
            )
            block = [*block, 'our parses:', *extra]
        out.append(
            Gap(
                key=f'{poem_label}.{line_number}',
                mark_key=mark_key,
                title=title,
                text=' '.join(str(word['text']) for word in record['words']),
                kind=str(record['status']),
                block='\n'.join(block),
            )
        )
    return out



def collect_hexameter(
    scan: Path,
    artefact: Path,
    author: str,
    work: str,
    pedecerto: Path,
    kind: str = 'neither',
    counts: Path | None = None,
    names: Path | None = None,
    meta: Path | None = None,
) -> Collected:
    """Return the hexameter report's chosen lines and the summary of the whole scan.

    Args:
        scan: The scan's JSONL.
        artefact: The directory holding ``gold.jsonl``.
        author: The author the gold artefact files the work under.
        work: The work, as the corpus names it.
        pedecerto: The second oracle's XML.
        kind: Which disagreements to show: both, gold, ped or neither.
        counts: The counts artefact directory, or None to read the one the run named.
        names: The names artefact directory, or None to read the one the run named.
        meta: The run metadata beside the scan, or None for the default name.

    Returns:
        The lines, with the block the text report prints, and the report's summary.
    """
    meta_path = meta if meta is not None else scan.with_suffix('.meta.json')
    meta_data: dict[str, object] = (
        json.loads(meta_path.read_text(encoding='utf-8')) if meta_path.exists() else {}
    )
    run_sources = meta_data.get('sources') or {}
    assert isinstance(run_sources, dict)
    counts_dir = counts or mismatches._as_path(run_sources.get('counts'))
    names_dir = names or mismatches._as_path(run_sources.get('names'))
    counts_table = mismatches._load_counts(counts_dir)
    names_table = mismatches._load_counts(names_dir)
    profiles = OrthographyProfiles(
        latin=load_profile(KB_ROOT / 'orthography' / 'classical.toml'),
        greek=load_profile(KB_ROOT / 'orthography' / 'greek.toml'),
    )
    ped = sa.load_pedecerto(pedecerto, profiles)
    ped_seq = {key: ''.join(word.marks for word in words) for key, words in ped.items()}
    gold_lines: dict[tuple[str, str], Line] = {}
    titles: dict[tuple[str, str], str] = {}
    mark_keys: dict[tuple[str, str], str] = {}
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            poem = record['poem']
            if not sa.is_work(poem, author, work):
                continue
            key = (sa.book_of(poem), str(record['line']['number']))
            gold_lines[key] = Line.from_dict(record['line'])
            titles[key] = title_of(str(poem.get('work')), str(poem.get('number')), key[1])
            mark_keys[key] = line_key(
                author, str(poem.get('work')), str(poem.get('number')), key[1]
            )
    counters: Counter[str] = Counter()
    chosen: list[dict[str, object]] = []
    with scan.open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            key = (str(record['book']), str(record['line']))
            second = ped_seq.get(key, '')
            line = gold_lines.get(key)
            counters['lines'] += 1
            verdict = mismatches.tally(
                counters, record, line, second, profiles, counts_table, names_table
            )
            wanted = {
                'both': not (verdict.gold_ok and verdict.ped_ok),
                'gold': not verdict.gold_ok,
                'ped': not verdict.ped_ok,
                'neither': not (verdict.gold_ok or verdict.ped_ok) and not verdict.forgiven,
            }[kind]
            if wanted:
                chosen.append(record)
    out: list[Gap] = []
    for record in chosen:
        key = (str(record['book']), str(record['line']))
        ped_here, ped_removed = mismatches.ped_cells(ped.get(key, ()))
        block = mismatches.render(
            mismatches.Record(
                book=key[0],
                number=key[1],
                text=' '.join(str(word['text']) for word in record['words']),
                status=str(record['status']),
                marks=str(record['marks']),
                ours=mismatches.ours_cells(record),
                gold=mismatches.gold_cells(gold_lines[key]),
                ped=ped_here if key in ped else None,
                ped_removed=ped_removed,
                licences=tuple(record.get('licences') or ()),
                evidence=mismatches.evidence_of(record, profiles, counts_table, names_table),
                meter=mismatches.meter_of(record, gold_lines[key].meter),
                shape=str(record.get('shape') or mismatches.shape_of(gold_lines[key].meter)),
            )
        )
        out.append(
            Gap(
                key=f'{key[0]}.{key[1]}',
                mark_key=mark_keys.get(key, f'{key[0]}.{key[1]}'),
                title=titles.get(key, f'{key[0]}.{key[1]}'),
                text=' '.join(str(word['text']) for word in record['words']),
                kind=str(record['status']),
                block='\n'.join(block),
            )
        )
    sources = [
        f'  scan      {scan}  (written {mismatches._when(scan)})',
        f'  artefact  {artefact / "gold.jsonl"}',
        f'  pedecerto {pedecerto}',
        f'  counts    {counts_dir if counts_dir is not None else "not read"}',
        f'  names     {names_dir if names_dir is not None else "not read"}',
        *mismatches._price_lines(meta_data, meta_path),
    ]
    return Collected(
        gaps=out,
        summary=Summary(counters=counters, sources=sources, work=work),
    )


class ReviewServer(ThreadingHTTPServer):
    """The local server, holding the lines the review is about and the marks it writes."""

    gaps: list[Gap]
    summary: Summary | None
    marks: Marks
    source: str
    page: bytes
    run: Run
    cache: dict[str, tuple[float, Collected]]


def _stamp(path: Path) -> float:
    """Return when a scan and its metadata were last written.

    Args:
        path: The scan's JSONL.

    Returns:
        The later of the two modification times, or the scan's alone when it has no sidecar.
    """
    meta = path.with_suffix('.meta.json')
    return max(path.stat().st_mtime, meta.stat().st_mtime if meta.exists() else 0.0)


def _summary_lines(server: ReviewServer) -> list[str]:
    """Return the report's summary with the review's live count of marked-off lines.

    Args:
        server: The server, with its summary, gaps and marks.

    Returns:
        The summary lines, or nothing when the scan's driver has no report summary.
    """
    if server.summary is None:
        return []
    # A WONTFIX line is not a line marked off; the report always shows it, so the summary counts
    # only the marks a report would leave out.
    marked = sum(1 for gap in server.gaps if server.marks.excluded(gap.mark_key))
    return server.summary.lines(marked)


def _payload(server: ReviewServer) -> dict[str, object]:
    """Return the page's view of the lines the server holds.

    Args:
        server: The server, with its gaps and marks.

    Returns:
        The source, the report's summary and every line, each with its mark.
    """
    return {
        'source': server.source,
        'summary': _summary_lines(server),
        'gaps': [gap.as_dict(server.marks.get(gap.mark_key)) for gap in server.gaps],
    }


class Handler(BaseHTTPRequestHandler):
    """Serve the page and its four endpoints."""

    server_version = 'GapReview/1.0'

    def do_GET(self) -> None:
        """Serve the page, the lines as JSON, or the scans the page may open."""
        if self.path in ('/', '/index.html'):
            self._send(200, 'text/html; charset=utf-8', self.server.page)
            return
        if self.path == '/api/gaps':
            self._send_json(200, _payload(self.server))
            return
        if self.path == '/api/scans':
            self._send_json(
                200,
                {
                    'directory': f'{SCAN_DIR}/',
                    'scans': scan_names(),
                    'current': Path(self.server.source).name,
                },
            )
            return
        self.send_error(404)

    def do_POST(self) -> None:
        """Record one line's verdict, clear the marks, or open another scan."""
        if self.path == '/api/scan':
            self._open_scan()
            return
        if self.path == '/api/unmark':
            self._unmark()
            return
        if self.path != '/api/mark':
            self.send_error(404)
            return
        length = int(self.headers.get('Content-Length') or 0)
        try:
            body = json.loads(self.rfile.read(length))
            key = str(body['key'])
            given = body.get('mark')
            mark = None if given is None else str(given)
            self.server.marks.set(key, mark)
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            self._send_json(400, {'error': str(error)})
            return
        self._send_json(
            200, {'key': key, 'mark': mark, 'summary': _summary_lines(self.server)}
        )

    def _unmark(self) -> None:
        """Clear the marks on the lines the page is showing."""
        length = int(self.headers.get('Content-Length') or 0)
        try:
            body = json.loads(self.rfile.read(length))
            keys = body['keys']
            if not isinstance(keys, list):
                raise TypeError('keys must be a list')
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            self._send_json(400, {'error': str(error)})
            return
        self.server.marks.clear(str(key) for key in keys)
        self._send_json(200, _payload(self.server))

    def _open_scan(self) -> None:
        """Read another scan from the artefacts directory and serve its lines.

        The lines a scan yields are cached against the scan's and its sidecar's modification
        times, so switching back to a scan the page has already read is instant; a scan written
        again is read again.
        """
        length = int(self.headers.get('Content-Length') or 0)
        try:
            body = json.loads(self.rfile.read(length))
            given = str(body['scan'])
            name = Path(given).name
            if not name or name != given:
                raise ValueError(f'{given!r} is not a scan name in {SCAN_DIR}')
            path = SCAN_DIR / name
            if not path.exists():
                raise ValueError(f'{path} is not there')
            stamp = _stamp(path)
            known = self.server.cache.get(name)
            if known is not None and known[0] == stamp:
                collected = known[1]
            else:
                collected = self.server.run.collect(path)
                self.server.cache[name] = (stamp, collected)
            self.server.run.reconcile(path, collected, self.server.marks)
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            self._send_json(400, {'error': str(error)})
            return
        self.server.gaps = collected.gaps
        self.server.summary = collected.summary
        self.server.source = str(path)
        self._send_json(200, _payload(self.server))

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        """Write one response, which is never cached, so a reload sees the latest page and data."""
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, payload: dict[str, object]) -> None:
        """Write one JSON response."""
        self._send(status, 'application/json; charset=utf-8', json.dumps(payload).encode('utf-8'))

    def log_message(self, format: str, *args: object) -> None:
        """Keep the page's requests out of the terminal."""


def page_bytes() -> bytes:
    """Return the page the server serves.

    Returns:
        The HTML, read from the file beside this module.
    """
    return Path(__file__).with_name('gap_review.html').read_bytes()


def _warm(server: ReviewServer) -> None:
    """Read every scan the page lists into the cache, so a later switch is instant.

    Args:
        server: The server whose run and cache the scans are read with and into.
    """
    for name in scan_names():
        path = SCAN_DIR / name
        if name in server.cache or not path.exists():
            continue
        try:
            collected = server.run.collect(path)
        except ValueError:
            continue
        server.cache[name] = (_stamp(path), collected)


def serve(
    collected: Collected, marks: Marks, run: Run, source: str, port: int, open_page: bool
) -> None:
    """Serve the review until interrupted.

    Args:
        collected: The lines to show and the summary to print above them.
        marks: The marks the page reads and writes.
        run: The settings a page reads scans with, for switching between them.
        source: What the lines were built from, for the page's header.
        port: The local port, or 0 to let the system choose one.
        open_page: Whether to open the browser at the page's address.
    """
    server = ReviewServer(('127.0.0.1', port), Handler)
    server.gaps = collected.gaps
    server.summary = collected.summary
    server.marks = marks
    server.run = run
    server.source = source
    server.page = page_bytes()
    server.cache = {}
    initial = Path(source)
    if initial.exists():
        server.cache[initial.name] = (_stamp(initial), collected)
    url = f'http://127.0.0.1:{server.server_port}/'
    print(f'gap review: {url}')
    print(f'  {len(collected.gaps)} lines, {len(marks.marks)} marked, marks at {marks.path}')
    print(f'  scans listed from {SCAN_DIR}/, {len(scan_names())} of them')
    threading.Thread(target=_warm, args=(server,), daemon=True).start()
    if open_page:
        threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main(argv: list[str] | None = None) -> int:
    """Build the review and serve it.

    Args:
        argv: The command line, or None to read ``sys.argv``.

    Returns:
        The process exit status.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--driver', choices=('iambic', 'hexameter', 'elegiac'), default='iambic'
    )
    parser.add_argument('--scan', type=Path, default=Path('artefacts/epodes-scan.jsonl'))
    parser.add_argument('--artefact', type=Path, default=Path('artefacts/gold'))
    parser.add_argument('--author', default='Horace')
    parser.add_argument('--work', default='Epodes')
    parser.add_argument('--meter', default='iambic_strophe')
    parser.add_argument(
        '--poem-meter',
        default='elegy',
        help='the elegiac report: the poem-level meter the run selected',
    )
    parser.add_argument('--pedecerto', type=Path, default=None)
    parser.add_argument(
        '--kind',
        choices=('both', 'gold', 'ped', 'neither'),
        default='gold',
        help='the hexameter report: which disagreements to review, gold by default',
    )
    parser.add_argument('--counts', type=Path, default=None)
    parser.add_argument('--names', type=Path, default=None)
    parser.add_argument('--meta', type=Path, default=None)
    parser.add_argument('--marks', type=Path, default=None)
    parser.add_argument(
        '--port',
        type=int,
        default=8765,
        help='the local port, fixed so the page can be refreshed; 0 asks the system for one',
    )
    parser.add_argument('--open', action='store_true', help='open the page in the browser')
    args = parser.parse_args(argv)

    run = Run(
        driver=args.driver,
        artefact=args.artefact,
        author=args.author,
        work=args.work,
        meter=args.meter,
        poem_meter=args.poem_meter,
        pedecerto=args.pedecerto,
        kind=args.kind,
        counts=args.counts,
        names=args.names,
        meta=args.meta,
    )
    if args.driver == 'hexameter' and args.pedecerto is None:
        parser.error('--pedecerto is required for the hexameter report')
    collected = run.collect(args.scan)
    marks = Marks.open(args.marks)
    run.reconcile(args.scan, collected, marks)
    serve(collected, marks, run, str(args.scan), args.port, args.open)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())


