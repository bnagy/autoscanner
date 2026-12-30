"""Persistent marks a gap review writes beside a scan.

A line marked `grammar-only` is one whose correct reading a syntax oracle would recover: with
syntax the scanner would score it right. The mark is a fix-later task, not a claim that the current
scan is right, and the report leaves it out unless it is run with the grammar check. A line
marked `gold-error` is one whose gold is wrong, and every report leaves it out. A line marked
`unscannable` is one whose text has no legal scansion in its meter; every report leaves it out, and
the benchmark counts it correct only when the scanner reports `unscannable`. A line marked
`WONTFIX` is a residual scanner gap the review accepts rather than leaving out of the reports. The
marks are keyed by the scan record's book and line, which is the key the reports use, and live in
a JSON sidecar beside the scan so a review survives a rerun of the scan or the report. A mark is
always the reviewer's decision, made through the review page, and is never written by an agent.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

#: The verdicts a reviewer may give a line: the gold is wrong, a syntax oracle would make the scan
#: right, the gap is accepted as WONTFIX, or the text has no legal scansion in its meter.
GRAMMAR = 'grammar-only'
GOLD = 'gold-error'
WONTFIX = 'WONTFIX'
UNSCANNABLE = 'unscannable'

#: Every mark the file may hold.
VALID = frozenset({GRAMMAR, GOLD, WONTFIX, UNSCANNABLE})

#: The sidecar's layout version, raised whenever the record shape changes.
SCHEMA = 1

#: The one store every review reads, so a line stays marked across scans of different ranges.
MARKS = Path('artefacts/gap-marks.json')

#: What the corpus calls a work, and what a reader calls it. The Catullus file is titled `Poems`
#: and its poems are the `Carmina`; the other works are already named as they are cited.
WORK_TITLES: dict[str, str] = {'Poems': 'Carmina'}


def title_of(work: str, poem: str, line: str) -> str:
    """Return the citation a reader knows a line by.

    Args:
        work: The work's name in the corpus.
        poem: The poem's number within the work.
        line: The line's number within the poem.

    Returns:
        A title such as ``Carmina 64.15``.
    """
    return f'{WORK_TITLES.get(work, work)} {poem}.{line}'


def line_key(author: str, work: str, poem: str, line: str) -> str:
    """Return the key a line is marked by, whatever scan it appears in.

    Args:
        author: The author, as the corpus names them.
        work: The work's name in the corpus.
        poem: The poem's number within the work.
        line: The line's number within the poem.

    Returns:
        The author and the canonical title, such as ``Catullus/Carmina 64.15``.
    """
    return f'{author}/{title_of(work, poem, line)}'


def add_marks_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the shared review-mark options to a gap-report parser.

    Args:
        parser: The parser to extend with the marks path and grammar-check flag.
    """
    parser.add_argument(
        '--marks',
        type=Path,
        default=None,
        help='the review marks beside the scan, `artefacts/<scan>.marks.json` by default',
    )
    parser.add_argument(
        '--grammar',
        action='store_true',
        help='read the grammar-only lines again, leaving only the gold errors out',
    )


@dataclass
class Marks:
    """The verdicts a review has given, and the file they are read from and written to."""

    path: Path
    marks: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> Marks:
        """Read the marks beside a scan.

        Args:
            path: The marks file, which may not exist yet.

        Returns:
            The marks, empty when the file is absent.

        Raises:
            ValueError: If the file names a mark the review does not know.
        """
        if not path.exists():
            return cls(path=path)
        data = json.loads(path.read_text(encoding='utf-8'))
        marks = {str(key): str(value) for key, value in (data.get('marks') or {}).items()}
        unknown = sorted({mark for mark in marks.values() if mark not in VALID})
        if unknown:
            raise ValueError(f'{path} holds an unknown mark: {unknown[0]}')
        return cls(path=path, marks=marks)

    @classmethod
    def open(cls, path: Path | None = None) -> Marks:
        """Read the review's marks.

        Args:
            path: The marks file, or None for the one store every review shares.

        Returns:
            The marks, empty when the file is absent.
        """
        return cls.load(path if path is not None else MARKS)

    def save(self) -> None:
        """Write the marks back, creating the directory if it is not there."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps({'schema': SCHEMA, 'marks': self.marks}, indent=2, sort_keys=True) + '\n',
            encoding='utf-8',
        )

    def get(self, key: str) -> str | None:
        """Return the mark a line carries, or None.

        Args:
            key: The line's key, as :func:`line_key` gives it.

        Returns:
            The mark, or None when the line is unmarked.
        """
        return self.marks.get(key)

    def set(self, key: str, mark: str | None) -> None:
        """Record a line's mark and write the file.

        Args:
            key: The line's key.
            mark: The mark, or None to clear it.

        Raises:
            ValueError: If the mark is not one the review knows.
        """
        if mark is None:
            self.marks.pop(key, None)
        elif mark in VALID:
            self.marks[key] = mark
        else:
            raise ValueError(f'unknown mark {mark!r}')
        self.save()

    def clear(self, keys: Iterable[str]) -> None:
        """Remove every mark the given keys carry, writing the file once.

        Args:
            keys: The lines to unmark.
        """
        before = len(self.marks)
        for key in keys:
            self.marks.pop(str(key), None)
        if len(self.marks) != before:
            self.save()

    def clear_fixed(self, keys: Iterable[str]) -> None:
        """Clear fix-later marks on lines that now match.

        A line that matches is no longer a gap, so a `grammar-only` or `WONTFIX` mark on it is
        stale. `unscannable` and `gold-error` marks are not cleared by this.

        Args:
            keys: The mark keys of the lines that now match.
        """
        before = len(self.marks)
        for key in keys:
            if self.marks.get(str(key)) in (GRAMMAR, WONTFIX):
                self.marks.pop(str(key), None)
        if len(self.marks) != before:
            self.save()

    def excluded(self, key: str, grammar: bool = False) -> bool:
        """Return whether a report should leave a line out.

        Args:
            key: The line's key.
            grammar: Whether the report is the grammar-checking run, which reads the grammar-only
                lines again.

        Returns:
            True for a gold error and an unscannable line, always, and for a grammar-only line
            unless *grammar* is set. A WONTFIX line is never left out.
        """
        mark = self.marks.get(key)
        return mark in (GOLD, UNSCANNABLE) or (mark == GRAMMAR and not grammar)
