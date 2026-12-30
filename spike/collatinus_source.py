"""A live Collatinus source for the reader's lexicon.

Collatinus is an external GPL program, built and installed outside this repository. This
module reaches it only through its command-line tool, one lookup process per reader, and
converts the marked forms into this project's `Reading` records. Nothing from Collatinus is
copied or cached on disk; the bundled lexicon stays in place and Collatinus joins it as a
priced supplementary source.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from itertools import product
from pathlib import Path

from autoscanner.corpus.lexicon import key_of
from autoscanner.quantity import Length, Lexicon, Reading

#: The pairs this project's classical orthography reads as a diphthong.
DIPHTHONGS = frozenset({'ae', 'au', 'oe', 'eu', 'ei'})

#: Collatinus's part-of-speech codes, named as the bundled readings name them.
POS_NAMES = {
    'a': 'adj',
    'd': 'adv',
    'i': 'intj',
    'n': 'noun',
    'p': 'pron',
    'r': 'prep',
    'v': 'verb',
}

MACRON = '\u0304'
BREVE = '\u0306'


def default_lookup() -> Path | None:
    """Return the Collatinus lookup executable a scan uses when none was named.

    The ``COLLATINUS_LOOKUP`` environment variable takes precedence, then an executable named
    `collatinus-lookup` on PATH, then the sibling checkout of the external fork next to this
    repository. A candidate counts only when it is an executable file. When none is found the
    default scan runs with the bundled lexicon alone.

    Returns:
        The executable path, or None when no lookup is available.
    """
    candidates: list[Path] = []
    configured = os.environ.get('COLLATINUS_LOOKUP', '').strip()
    if configured:
        candidates.append(Path(configured))
    on_path = shutil.which('collatinus-lookup')
    if on_path:
        candidates.append(Path(on_path))
    workspace = Path(__file__).resolve().parents[2]
    candidates.extend(
        (
            workspace / 'collatinus-bnagy' / 'bin' / 'collatinus-lookup',
            workspace / 'collatinus' / 'bin' / 'collatinus-lookup',
        )
    )
    for candidate in candidates:
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate.resolve()
    return None


@dataclass(slots=True)
class _Slot:
    """One vowel slot of a marked Collatinus form."""

    length: Length
    mark: str
    letter: str
    position: int


def _form_slots(form: str) -> list[_Slot]:
    """Return one slot per vowel letter of a Collatinus-marked form.

    Collatinus writes a macron on a long vowel, a breve on a short one, both on a vowel it
    leaves undecided, and `ў` for consonantal `y`. A diphthong carries the macron on its first
    letter and no mark on its second; this project stores both slots as short because the
    diphthong's weight is supplied by the pair, not by either vowel's length. The `u` of `qu`
    is not a vowel slot, matching `autoscanner.corpus.lexicon.form_lengths`.

    Args:
        form: A form as Collatinus prints it, with its quantity marks.

    Returns:
        The slots, in spelling order, with common vowels marked but not yet expanded.
    """
    text = unicodedata.normalize('NFD', form.lower().replace('ў', 'y'))
    slots: list[_Slot] = []
    previous = ''
    base = 0
    index = 0
    while index < len(text):
        char = text[index]
        index += 1
        marks: list[str] = []
        while index < len(text) and unicodedata.combining(text[index]):
            marks.append(text[index])
            index += 1
        if not char.isalpha():
            continue
        position = base
        base += 1
        if char == 'u' and previous == 'q':
            previous = char
            continue
        if char in 'vj':
            slots.append(_Slot(Length.UNKNOWN, 'vj', char, position))
        elif char in 'aeiouy':
            if MACRON in marks and BREVE in marks:
                slots.append(_Slot(Length.UNKNOWN, 'common', char, position))
            elif MACRON in marks:
                slots.append(_Slot(Length.LONG, 'long', char, position))
            elif BREVE in marks:
                slots.append(_Slot(Length.SHORT, 'short', char, position))
            else:
                slots.append(_Slot(Length.SHORT, 'none', char, position))
        previous = char
    for position, slot in enumerate(slots):
        if slot.mark != 'long' or position + 1 >= len(slots):
            continue
        after = slots[position + 1]
        if after.mark != 'none' or after.position != slot.position + 1:
            continue
        if slot.letter + after.letter not in DIPHTHONGS:
            continue
        slot.length = Length.SHORT
        after.length = Length.SHORT
    return slots


def form_length_options(form: str) -> tuple[tuple[Length, ...], ...]:
    """Return every length tuple a Collatinus-marked form licenses.

    A vowel carrying both a macron and a breve is common: Collatinus licenses either length,
    so the form yields one reading for each combination of the common vowels' short and long
    values. Consonantal `v` or `j` slots stay unknown, because the division decides whether
    they are nuclei at all.

    Args:
        form: A form as Collatinus prints it, with its quantity marks.

    Returns:
        The distinct length tuples, short value first for each common vowel.
    """
    choices: list[tuple[Length, ...]] = []
    for slot in _form_slots(form):
        if slot.mark == 'common':
            choices.append((Length.SHORT, Length.LONG))
        else:
            choices.append((slot.length,))
    out: list[tuple[Length, ...]] = []
    seen: set[tuple[Length, ...]] = set()
    for combination in product(*choices):
        if combination not in seen:
            seen.add(combination)
            out.append(combination)
    return tuple(out)


def readings_from_lookup(record: Mapping[str, object]) -> tuple[Reading, ...]:
    """Convert one Collatinus lookup record into lexicon readings.

    Analyses that share a lemma, part of speech and length pattern collapse to one reading,
    because this project's lexicon records readings rather than inflectional tags. A vowel
    whose mark is stacked as common yields one reading for each licensed length, so the scan
    chooses the weight under this project's own division. A record with no analyses is a miss
    and yields no readings.

    Args:
        record: One JSON object emitted by `collatinus-lookup`.

    Returns:
        The readings, in the order their keys first appear.
    """
    analyses = record.get('analyses')
    if not isinstance(analyses, list):
        return ()
    grouped: dict[tuple[str, str, tuple[Length, ...]], Reading] = {}
    for raw in analyses:
        if not isinstance(raw, Mapping):
            continue
        form = str(raw.get('form', ''))
        lengths_options = form_length_options(form)
        if not lengths_options:
            continue
        lemma = key_of(str(raw.get('lemma_key') or raw.get('lemma') or ''))
        if not lemma:
            continue
        code = str(raw.get('pos', ''))
        pos = POS_NAMES.get(code, code)
        for lengths in lengths_options:
            grouped.setdefault(
                (lemma, pos, lengths),
                Reading(
                    lemma=lemma,
                    pos=pos,
                    tags=(),
                    lengths=lengths,
                    source='collatinus',
                    evidence='Collatinus lookup',
                ),
            )
    return tuple(grouped.values())


class CollatinusLexicon:
    """A lexicon that asks a live `collatinus-lookup` process for each form.

    The subprocess is started on the first lookup and kept for the object's lifetime. Its
    entries mapping is empty because the live source is not enumerable; the reader's clitic
    index falls back to calling `readings`, so it still sees the forms as they are asked for.
    """

    def __init__(
        self,
        executable: Path,
        *,
        data: Path | None = None,
    ) -> None:
        """Store the lookup tool and its data directory.

        Args:
            executable: Path to the external `collatinus-lookup` program.
            data: The Collatinus data directory, or None for the tool's default.
        """
        self.executable = executable
        self.data = data
        self._process: subprocess.Popen[str] | None = None
        self._cache: dict[str, tuple[Reading, ...]] = {}

    @property
    def entries(self) -> Mapping[str, tuple[Reading, ...]]:
        """Return an empty mapping, since the live source cannot be enumerated.

        Returns:
            An empty mapping.
        """
        return {}

    def _start(self) -> subprocess.Popen[str]:
        """Start the streaming lookup process.

        Returns:
            The running process.

        Raises:
            RuntimeError: If the executable cannot be started.
        """
        command = [str(self.executable), '--stream']
        if self.data is not None:
            command.extend(['--data', str(self.data)])
        try:
            self._process = subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding='utf-8',
                bufsize=1,
            )
        except OSError as error:
            raise RuntimeError(f'cannot start {self.executable}: {error}') from error
        return self._process

    def readings(self, key: str) -> tuple[Reading, ...]:
        """Return the readings the live lookup states for *key*.

        Args:
            key: The canonical key of a word.

        Returns:
            The converted readings, cached for the life of the process.

        Raises:
            RuntimeError: If the lookup process exits without answering.
        """
        if not key:
            return ()
        if key in self._cache:
            return self._cache[key]
        process = self._process if self._process is not None else self._start()
        if process.stdin is None or process.stdout is None:
            raise RuntimeError('the lookup process has no pipes')
        try:
            process.stdin.write(key + '\n')
            process.stdin.flush()
            line = process.stdout.readline()
        except (BrokenPipeError, OSError) as error:
            raise RuntimeError('the lookup process stopped unexpectedly') from error
        if not line:
            raise RuntimeError(f'the lookup process exited while reading {key!r}')
        record = json.loads(line)
        readings = readings_from_lookup(record)
        self._cache[key] = readings
        return readings

    def close(self) -> None:
        """Stop the lookup process, if one was started.

        Returns:
            Nothing.
        """
        process = self._process
        self._process = None
        if process is None:
            return
        if process.stdin is not None:
            with contextlib.suppress(OSError):
                process.stdin.close()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


class WithCollatinus:
    """A lexicon that adds live Collatinus readings beside the bundled lexicon."""

    def __init__(self, inner: Lexicon, collatinus: CollatinusLexicon) -> None:
        """Store the bundled lexicon and the live Collatinus source.

        Args:
            inner: The bundled lexicon.
            collatinus: The live source whose readings are added beside the bundled readings.
        """
        self.inner = inner
        self.collatinus = collatinus

    @property
    def entries(self) -> Mapping[str, tuple[Reading, ...]]:
        """Return the bundled lexicon's entries, for the reader's form index.

        Returns:
            The inner entries, unchanged.
        """
        return self.inner.entries

    def readings(self, key: str) -> tuple[Reading, ...]:
        """Return the bundled readings followed by the live Collatinus readings.

        Args:
            key: The canonical key of a word.

        Returns:
            All readings for the word; the source rank on each reading decides its cost.
        """
        return (*self.inner.readings(key), *self.collatinus.readings(key))
