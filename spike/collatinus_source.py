"""A live Collatinus weight-reading source.

Collatinus is an external GPL program, built and installed outside this repository. Its marked
forms state syllable quantities, including heavy syllables made by position and the lengthening
of a final vowel before an enclitic; they are not native vowel lengths. This module reaches the
tool through its command-line client, one process per reader, and converts the marked forms into
`WeightReading` patterns rather than into the length readings the bundled lexicon holds.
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
from autoscanner.model import Weight
from autoscanner.quantity import WeightReading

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

    mark: str
    letter: str
    position: int


def _form_slots(form: str) -> list[_Slot]:
    """Return one slot per vowel letter of a Collatinus-marked form.

    Collatinus writes a macron on a heavy syllable and a breve on a light one, both on a
    syllable it leaves undecided, and its Cyrillic short-u glyph for a short y. The `u` of `qu`
    and a consonantal `v` or `j` are not vowel slots, matching the project's vowel slots.

    Args:
        form: A form as Collatinus prints it, with its quantity marks.

    Returns:
        The slots, in spelling order.
    """
    text = unicodedata.normalize('NFD', form.lower())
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
        if char == 'ў':
            position = base
            base += 1
            slots.append(_Slot('short', 'y', position))
            previous = char
            continue
        if not char.isalpha():
            continue
        position = base
        base += 1
        if char == '\u0443':
            # The decomposed Cyrillic short-u glyph Collatinus uses for a short y.
            char = 'y'
        if char == 'u' and previous == 'q':
            previous = char
            continue
        if char in 'vj':
            previous = char
            continue
        if char in 'aeiouy':
            if MACRON in marks and BREVE in marks:
                mark = 'common'
            elif MACRON in marks:
                mark = 'long'
            elif BREVE in marks:
                mark = 'short'
            else:
                mark = 'none'
            slots.append(_Slot(mark, char, position))
        previous = char
    return slots


def form_weight_options(form: str) -> tuple[tuple[Weight, ...], ...]:
    """Return every syllable-weight tuple a Collatinus-marked form licenses.

    Collatinus marks syllable quantity, not native vowel length: a macron on the first vowel of
    a closed syllable says the syllable is heavy, whether or not the vowel is long by nature. A
    diphthong carries one macron on its first vowel and no mark on its second; it is one heavy
    syllable. A vowel marked with both a macron and a breve licenses either weight. A form with
    an unmarked single vowel states no weight for it and yields no pattern.

    Args:
        form: A form as Collatinus prints it, with its quantity marks.

    Returns:
        The distinct weight tuples, the common syllables short first.
    """
    slots = _form_slots(form)
    marks: list[str] = []
    index = 0
    while index < len(slots):
        slot = slots[index]
        if (
            slot.mark in ('long', 'common')
            and index + 1 < len(slots)
            and slots[index + 1].mark == 'none'
            and slots[index + 1].position == slot.position + 1
            and slot.letter + slots[index + 1].letter in DIPHTHONGS
        ):
            marks.append(slot.mark)
            index += 2
            continue
        marks.append(slot.mark)
        index += 1
    if not marks or 'none' in marks:
        return ()
    choices: list[tuple[Weight, ...]] = []
    for mark in marks:
        if mark == 'common':
            choices.append((Weight.SHORT, Weight.LONG))
        elif mark == 'long':
            choices.append((Weight.LONG,))
        elif mark == 'short':
            choices.append((Weight.SHORT,))
        else:
            return ()
    out: list[tuple[Weight, ...]] = []
    seen: set[tuple[Weight, ...]] = set()
    for combination in product(*choices):
        if combination not in seen:
            seen.add(combination)
            out.append(combination)
    return tuple(out)


def _form_tags(raw: Mapping[str, object]) -> tuple[str, ...]:
    """Return the morphology tags a Collatinus analysis states for a tiebreak.

    Collatinus prints its morphology in French. The nominative singular is the unmarked form and
    breaks an equal-cost final-weight tie in its favour, so it is recorded in the same tag shape
    the bundled lexicon uses.

    Args:
        raw: One analysis object from a lookup record.

    Returns:
        The tags this analysis contributes.
    """
    morpho = str(raw.get('morpho', '')).strip().lower()
    if morpho.startswith('nominatif') and 'singulier' in morpho:
        return ('nominative+singular',)
    return ()


def _reading_key(
    reading: WeightReading,
) -> tuple[str, str, tuple[str, ...], tuple[str, ...]]:
    """Return the canonical order key for a live weight reading.

    The external lookup's analysis order varies from process to process, so readings are sorted by
    their own identity rather than by the order the process happened to print them in. The weight
    values sort heavy before light, which keeps the order stable without needing a runtime tie.

    Args:
        reading: The weight reading to sort.

    Returns:
        The key: lemma, part of speech, weight values and tags.
    """
    return (
        reading.lemma,
        reading.pos,
        tuple(weight.value for weight in reading.weights),
        reading.tags,
    )


def readings_from_lookup(record: Mapping[str, object]) -> tuple[WeightReading, ...]:
    """Convert one Collatinus lookup record into weight readings.

    Analyses that share a lemma, part of speech and weight pattern collapse to one reading, because
    this project's lexicon records readings rather than inflectional tags; the tags a collapsed
    reading needs for ties are merged. A record with no analyses is a miss and yields no readings.

    Args:
        record: One JSON object emitted by `collatinus-lookup`.

    Returns:
        The weight readings, in the order their keys first appear.
    """
    analyses = record.get('analyses')
    if not isinstance(analyses, list):
        return ()
    grouped: dict[tuple[str, str, tuple[Weight, ...]], list[str]] = {}
    for raw in analyses:
        if not isinstance(raw, Mapping):
            continue
        form = str(raw.get('form', ''))
        weights_options = form_weight_options(form)
        if not weights_options:
            continue
        lemma = key_of(str(raw.get('lemma_key') or raw.get('lemma') or ''))
        if not lemma:
            continue
        code = str(raw.get('pos', ''))
        pos = POS_NAMES.get(code, code)
        tags = _form_tags(raw)
        for weights in weights_options:
            key = (lemma, pos, weights)
            known = grouped.setdefault(key, [])
            for tag in tags:
                if tag not in known:
                    known.append(tag)
    out = [
        WeightReading(
            lemma=lemma,
            pos=pos,
            tags=tuple(sorted(tags)),
            weights=weights,
            source='collatinus',
            evidence='Collatinus lookup',
        )
        for (lemma, pos, weights), tags in grouped.items()
    ]
    return tuple(sorted(out, key=_reading_key))


class CollatinusLexicon:
    """A live source of syllable-weight readings from `collatinus-lookup`.

    The subprocess is started on the first lookup and kept for the object's lifetime. Its entries
    mapping is empty because the live source is not enumerable.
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
        self._cache: dict[str, tuple[WeightReading, ...]] = {}

    @property
    def entries(self) -> Mapping[str, tuple[WeightReading, ...]]:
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

    def readings(self, key: str) -> tuple[WeightReading, ...]:
        """Return the weight readings the live lookup states for *key*.

        Args:
            key: The canonical key of a word.

        Returns:
            The converted weight readings, cached for the life of the process.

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
