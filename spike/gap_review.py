r"""Review a gap report in a local page, and mark lines for the reports to leave out.

The page serves the same per-line block the text report prints, one line at a time, and writes a
verdict to the marks sidecar beside the scan: `grammar-only` when the syntax supports the scan's
reading, `gold-error` when the oracle is wrong. A later gap report omits every marked line, and the
grammar-only lines come back only when that report runs with `--grammar`.

    /Users/ben/venv/py314/bin/python spike/gap_review.py --scan artefacts/epodes-scan.jsonl

The page is served on localhost; nothing leaves the machine. The hexameter report is read through
`spike/mismatches.py` and the iambic through `spike/iambic_gaps.py`, so the page and the text report
show one block from one place.
"""

from __future__ import annotations

import argparse
import json
import threading
import webbrowser
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import iambic_gaps
import mismatches
import scan_aeneid as sa
from gap_marks import Marks, marks_path

from autoscanner.model import Line
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile

#: What the corpus calls a work, and what a reader calls it. The Catullus file is titled `Poems`
#: and its poems are the `Carmina`; the other works are already named as they are cited.
WORK_TITLES: dict[str, str] = {'Poems': 'Carmina'}


@dataclass(frozen=True, slots=True)
class Gap:
    """One line of a gap report, as the page and the report show it."""

    key: str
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
            'title': self.title,
            'text': self.text,
            'kind': self.kind,
            'block': self.block,
            'mark': mark,
        }


def title_of(work: str, poem: str, line: str) -> str:
    """Return the citation a reader knows a line by.

    The corpus's work name is mapped to the title a reader cites, and the poem and line are
    appended in the order a classical citation uses.

    Args:
        work: The work's name in the corpus.
        poem: The poem's number within the work.
        line: The line's number within the poem.

    Returns:
        A title such as ``Carmina 64.15``.
    """
    return f'{WORK_TITLES.get(work, work)} {poem}.{line}'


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
        name = iambic_gaps.METRA_NAME[line.index % 2]
        block, kind = iambic_gaps.blocks(
            record, line, str(record['line']), f'{work} {poem}', name
        )
        if kind == 'agree':
            continue
        out.append(
            Gap(
                key=f'{work} {poem}.{record["line"]}',
                title=title_of(work, poem, record['line']),
                text=' '.join(word.text for word in line.words),
                kind=kind,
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
) -> list[Gap]:
    """Return the hexameter report's chosen lines, with pedecerto's evidence.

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
        The lines, with the block the text report prints.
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
    chosen: list[dict[str, object]] = []
    with scan.open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            key = (str(record['book']), str(record['line']))
            ours = ''.join(str(word['weights']) for word in record['words'])
            gold = str(record['gold']['marks'])
            second = ped_seq.get(key, '')
            gold_ok = sa.agree(ours, gold)
            ped_ok = bool(second) and sa.agree(ours, second)
            forgiven = (not gold_ok) and mismatches._forgiven(record)
            wanted = {
                'both': not (gold_ok and ped_ok),
                'gold': not gold_ok,
                'ped': not ped_ok,
                'neither': not (gold_ok or ped_ok) and not forgiven,
            }[kind]
            if wanted:
                chosen.append(record)
    wanted_keys = {(str(record['book']), str(record['line'])) for record in chosen}
    gold_lines: dict[tuple[str, str], Line] = {}
    titles: dict[tuple[str, str], str] = {}
    with (artefact / 'gold.jsonl').open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            poem = record['poem']
            if not sa.is_work(poem, author, work):
                continue
            key = (sa.book_of(poem), str(record['line']['number']))
            if key in wanted_keys:
                gold_lines[key] = Line.from_dict(record['line'])
                titles[key] = title_of(
                    str(poem.get('work')), str(poem.get('number')), key[1]
                )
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
            )
        )
        out.append(
            Gap(
                key=f'{key[0]}.{key[1]}',
                title=titles.get(key, f'{key[0]}.{key[1]}'),
                text=' '.join(str(word['text']) for word in record['words']),
                kind=str(record['status']),
                block='\n'.join(block),
            )
        )
    return out


class ReviewServer(ThreadingHTTPServer):
    """The local server, holding the lines the review is about and the marks it writes."""

    gaps: list[Gap]
    marks: Marks
    source: str
    page: bytes


class Handler(BaseHTTPRequestHandler):
    """Serve the page and its two endpoints."""

    server_version = 'GapReview/1.0'

    def do_GET(self) -> None:
        """Serve the page, or the lines as JSON."""
        if self.path in ('/', '/index.html'):
            self._send(200, 'text/html; charset=utf-8', self.server.page)
            return
        if self.path == '/api/gaps':
            self._send_json(
                200,
                {
                    'source': self.server.source,
                    'gaps': [
                        gap.as_dict(self.server.marks.get(gap.key))
                        for gap in self.server.gaps
                    ],
                },
            )
            return
        self.send_error(404)

    def do_POST(self) -> None:
        """Record one line's verdict."""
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
        self._send_json(200, {'key': key, 'mark': mark})

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        """Write one response."""
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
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


def serve(gaps: list[Gap], marks: Marks, source: str, port: int, open_page: bool) -> None:
    """Serve the review until interrupted.

    Args:
        gaps: The lines to show.
        marks: The marks the page reads and writes.
        source: What the lines were built from, for the page's header.
        port: The local port, or 0 to let the system choose one.
        open_page: Whether to open the browser at the page's address.
    """
    server = ReviewServer(('127.0.0.1', port), Handler)
    server.gaps = gaps
    server.marks = marks
    server.source = source
    server.page = page_bytes()
    url = f'http://127.0.0.1:{server.server_port}/'
    print(f'gap review: {url}')
    print(f'  {len(gaps)} lines, {len(marks.marks)} marked, marks at {marks.path}')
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
    parser.add_argument('--driver', choices=('iambic', 'hexameter'), default='iambic')
    parser.add_argument('--scan', type=Path, default=Path('artefacts/epodes-scan.jsonl'))
    parser.add_argument('--artefact', type=Path, default=Path('artefacts/gold'))
    parser.add_argument('--author', default='Horace')
    parser.add_argument('--work', default='Epodes')
    parser.add_argument('--meter', default='iambic_strophe')
    parser.add_argument('--pedecerto', type=Path, default=None)
    parser.add_argument(
        '--kind',
        choices=('both', 'gold', 'ped', 'neither'),
        default='neither',
        help='the hexameter report: which disagreements to review',
    )
    parser.add_argument('--counts', type=Path, default=None)
    parser.add_argument('--names', type=Path, default=None)
    parser.add_argument('--meta', type=Path, default=None)
    parser.add_argument('--marks', type=Path, default=None)
    parser.add_argument('--port', type=int, default=0)
    parser.add_argument('--open', action='store_true', help='open the page in the browser')
    args = parser.parse_args(argv)

    if args.driver == 'iambic':
        gaps = collect_iambic(args.scan, args.artefact, args.author, args.work, args.meter)
    else:
        if args.pedecerto is None:
            parser.error('--pedecerto is required for the hexameter report')
        gaps = collect_hexameter(
            args.scan,
            args.artefact,
            args.author,
            args.work,
            args.pedecerto,
            args.kind,
            args.counts,
            args.names,
            args.meta,
        )
    marks = Marks.load(args.marks if args.marks is not None else marks_path(args.scan))
    serve(gaps, marks, str(args.scan), args.port, args.open)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())


