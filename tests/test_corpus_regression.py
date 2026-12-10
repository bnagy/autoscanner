"""Regression lock on the scans the experiments have produced.

The scanner is pure, so a refactor either reproduces a scan byte for byte or it changed something.
These tests are that statement made checkable: they read the scans in `artefacts/` and assert their
digest, the counters the run reported, and the price table it was charged at.

Two things follow from keeping the lock here rather than in a script. The artefacts are built from
corpora that are not committed, so a machine without them skips these tests instead of failing
them, and the counters are asserted one at a time rather than behind the digest, so a failure says
what moved instead of only that the bytes differ. A deliberate change of behaviour updates the
digest, the counters and the prices in the same commit, which is what stops an accidental change
from passing as a deliberate one.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from autoscanner.evaluate import forgiven
from autoscanner.oracles import agree

#: Where the runs write, which is gitignored and so absent on a machine that has not scanned.
ARTEFACTS = Path('artefacts')

#: The prices every figure in the experiments was measured at. A price that moves nothing still
#: makes a run a different experiment, so the table is part of the lock.
PRICES: dict[str, int] = {
    'GEMINATE_COST': 10,
    'EE_SPLIT_COST': 6,
    'SPONDAIC_COST': 10,
    'ELISION_COST': 1,
    'PRODELISION_COST': 0,
    'HIATUS_COST': 3,
    'GLIDE_ONSET_COST': 0,
    'GLIDE_U_COST': 2,
    'GLIDE_I_COST': 2,
    'JOIN_COST': 1,
    'COUNT_PENALTY': 40,
    'DIVISION_PENALTY': 4,
    'UNSUPPORTED_LONG_COST': 4,
    'CAESURA_COST': 4,
    'COMPRESSION_COST': 40,
}


@dataclass(frozen=True, slots=True)
class Figures:
    """What one scan measured, as the lock states it."""

    digest: str
    lines: int
    status: dict[str, int]
    gold: int
    ped_lines: int
    ped_agree: int
    cells: dict[str, int]
    pedecerto: dict[str, int]


@dataclass(frozen=True, slots=True)
class Locked:
    """One scan, and the figures it is held to."""

    name: str
    figures: Figures


#: The scans the experiments have produced, with what each one measured. The gold figure counts
#: lines whose weight sequence matches the oracle with the line-final anceps free; pedecerto's are
#: the slot totals the run recorded line by line.
LOCKED: tuple[Locked, ...] = (
    Locked(
        'aeneid',
        Figures(
            digest='c43aa72fb8518710ba5f2f844b0ef4286b0ac21742df2db17191392895466387',
            lines=9896,
            status={'ok': 9823, 'hypermetric': 15, 'partial': 57, 'unscannable': 1},
            gold=9826,
            ped_lines=9840,
            ped_agree=9741,
            cells={
                'both': 9733,
                'gold': 126,
                'ped': 8,
                'error': 28,
                'quarrel': 1,
                'forgiven': 33,
            },
            pedecerto={
                'words': 63183,
                'agree': 143051,
                'disagree': 61,
                'count_mismatch': 451,
                'elision_both': 5162,
                'elision_ours_only': 113,
                'elision_ped_only': 121,
            },
        ),
    ),
    Locked(
        'satires',
        Figures(
            digest='04b2901b3a634e05b021359d31338d227a3d9365f4ec41e52dd402da04932b73',
            lines=3878,
            status={'ok': 3878},
            gold=3843,
            ped_lines=3833,
            ped_agree=3196,
            cells={
                'both': 3196,
                'gold': 668,
                'ped': 0,
                'error': 13,
                'quarrel': 1,
                'forgiven': 21,
            },
            pedecerto={
                'words': 20557,
                'agree': 46400,
                'disagree': 44,
                'count_mismatch': 226,
                'elision_both': 1036,
                'elision_ours_only': 88,
                'elision_ped_only': 91,
            },
        ),
    ),
)


def scan_of(name: str) -> Path:
    """Return where a run wrote its records.

    Args:
        name: The work's name, as the run named its file.

    Returns:
        The path under `artefacts/`, which may not exist.
    """
    return ARTEFACTS / f'{name}-scan.jsonl'


def figures_of(path: Path) -> Figures | None:
    """Return what a scan measured, or nothing when the scan is not there.

    Args:
        path: The scan's JSONL.

    Returns:
        Its figures, or None when the file is absent.
    """
    if not path.exists():
        return None
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    status: dict[str, int] = {}
    pedecerto: dict[str, int] = {}
    lines = 0
    gold = 0
    ped_lines = 0
    ped_agree = 0
    cells: dict[str, int] = dict.fromkeys(
        ('both', 'gold', 'ped', 'error', 'quarrel', 'forgiven'), 0
    )
    with path.open(encoding='utf-8') as handle:
        for raw in handle:
            record = json.loads(raw)
            lines += 1
            found = str(record['status'])
            status[found] = status.get(found, 0) + 1
            ours = ''.join(str(word['weights']) for word in record['words'])
            theirs = str((record.get('gold') or {}).get('marks') or '')
            gold += len(ours) == len(theirs) and ours[:-1] == theirs[:-1]
            other = str(((record.get('pedecerto') or {}).get('marks')) or '')
            ped_ok = bool(other) and agree(ours, other)
            if other:
                ped_lines += 1
                ped_agree += ped_ok
            gold_ok = len(ours) == len(theirs) and ours[:-1] == theirs[:-1]
            golded = gold_ok or (not gold_ok and forgiven(record))
            for name, counted in (
                ('both', golded and ped_ok),
                ('gold', golded and not ped_ok),
                ('ped', ped_ok and not golded),
                ('error', not golded and not ped_ok and agree(theirs, other)),
                ('quarrel', not golded and not ped_ok and not agree(theirs, other)),
                ('forgiven', not gold_ok and forgiven(record)),
            ):
                cells[name] += counted
            for key, value in (record.get('pedecerto') or {}).items():
                if isinstance(value, int):
                    pedecerto[key] = pedecerto.get(key, 0) + value
    return Figures(
        digest=digest,
        lines=lines,
        status=status,
        gold=gold,
        ped_lines=ped_lines,
        ped_agree=ped_agree,
        cells=cells,
        pedecerto=pedecerto,
    )


@pytest.mark.parametrize('locked', LOCKED, ids=[entry.name for entry in LOCKED])
def test_the_scan_is_the_one_the_experiments_produced(locked: Locked) -> None:
    """Hold a scan to its digest, its counters and its prices, or the change is not a refactor."""
    path = scan_of(locked.name)
    measured = figures_of(path)
    if measured is None:
        pytest.skip(f'no scan at {path}, so there is nothing to hold to the lock')
    assert measured.digest == locked.figures.digest, f'{path} is no longer the same records'
    assert measured.lines == locked.figures.lines
    assert measured.status == locked.figures.status
    assert measured.gold == locked.figures.gold
    assert measured.ped_lines == locked.figures.ped_lines
    assert measured.ped_agree == locked.figures.ped_agree
    assert measured.cells == locked.figures.cells
    assert measured.pedecerto == locked.figures.pedecerto


@pytest.mark.parametrize('locked', LOCKED, ids=[entry.name for entry in LOCKED])
def test_the_run_was_charged_the_prices_the_lock_states(locked: Locked) -> None:
    """A price is part of the experiment even when it moves no line, so the table is asserted."""
    meta = scan_of(locked.name).with_suffix('.meta.json')
    if not meta.exists():
        pytest.skip(f'no run metadata at {meta}, so the prices are unknown')
    recorded = json.loads(meta.read_text(encoding='utf-8'))
    assert recorded.get('prices') == PRICES


def test_a_scan_that_is_not_there_is_skipped_rather_than_read(tmp_path: Path) -> None:
    """The lock has to survive a machine that has not built the corpora."""
    assert figures_of(tmp_path / 'absent.jsonl') is None
