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
    'CAESURA_COST': 4,
    'COMPRESSION_COST': 1,
    'CONSONANTAL_I_COST': 1,
    'CONSONANTAL_ONSET_COST': 1,
    'CONSONANTAL_U_COST': 1,
    'CORREPTION_COST': 1,
    'COUNT_PENALTY': 40,
    'DIVISION_PENALTY': 4,
    'ELISION_COST': 1,
    'FRAGMENT_COST': 19,
    'HIATUS_COST': 8,
    'HYPERMETRIC_COST': 1,
    'HYPERMETRIC_OTHER_COST': 30,
    'IONIC_MINORE_COST': 1000,
    'JOIN_COST': 1,
    'LEMMA_SHARE_COST': 3,
    'NONIDENTICAL_H_SYNIZESIS_COST': 4,
    'SAPPHIC_LIGHT_FOURTH_COST': 0,
    'SOFT_POSITION_COST': 0,
    'SPONDAIC_COST': 10,
    'SYNCOPATED_COST': 1000,
    'SYNIZESIS_COST': 40,
    'THIRD_FOOT_CAESURA': 6,
    'UNSUPPORTED_LONG_COST': 4,
    'VHV_SYNIZESIS_COST': 1000,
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
            digest='496ce7fb6259baa852aadd3ede4b7dc57e1b5d0c97eeb8abf1a5df6b63830538',
            lines=9896,
            status={'ok': 9814, 'hypermetric': 24, 'partial': 58},
            gold=9868,
            ped_lines=9840,
            ped_agree=9775,
            cells={
                'both': 9771,
                'gold': 109,
                'ped': 4,
                'error': 11,
                'quarrel': 1,
                'forgiven': 12,
            },
            pedecerto={
                'words': 63183,
                'agree': 143400,
                'disagree': 24,
                'count_mismatch': 218,
                'elision_both': 5275,
                'elision_ours_only': 12,
                'elision_ped_only': 8,
            },
        ),
    ),
    Locked(
        'satires',
        Figures(
            digest='7cba3695a7277f3b61f79579990e209bfcd014ee424c2e9dd4b7b108754142a2',
            lines=3878,
            status={'ok': 3876, 'unscannable': 1, 'partial': 1},
            gold=3867,
            ped_lines=3833,
            ped_agree=3216,
            cells={
                'both': 3215,
                'gold': 657,
                'ped': 1,
                'error': 3,
                'quarrel': 2,
                'forgiven': 5,
            },
            pedecerto={
                'words': 20557,
                'agree': 46688,
                'disagree': 18,
                'count_mismatch': 41,
                'elision_both': 1125,
                'elision_ours_only': 3,
                'elision_ped_only': 2,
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
            free = frozenset({len(ours) - 1}) if ours else frozenset()
            gold += len(ours) == len(theirs) and agree(ours, theirs, free=free)
            other = str(((record.get('pedecerto') or {}).get('marks')) or '')
            ped_ok = bool(other) and agree(ours, other, free=free)
            if other:
                ped_lines += 1
                ped_agree += ped_ok
            gold_ok = len(ours) == len(theirs) and agree(ours, theirs, free=free)
            golded = gold_ok or (not gold_ok and forgiven(record))
            other_free = frozenset({len(other) - 1}) if other else frozenset()
            for name, counted in (
                ('both', golded and ped_ok),
                ('gold', golded and not ped_ok),
                ('ped', ped_ok and not golded),
                ('error', not golded and not ped_ok and agree(theirs, other, free=other_free)),
                (
                    'quarrel',
                    not golded and not ped_ok and not agree(theirs, other, free=other_free),
                ),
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


def test_the_two_epodes_lines_keep_the_cheaper_reading() -> None:
    """A one-parse search is exact: these lines keep the cheaper reading.

    Epodes 5.29 and 10.17 were the two lines where a scan from before the spelling-neutral
    reading alignment was read beside the current one, and the earlier run's three-syllable
    `Veja` and six-syllable `hejulatio` looked like a one-parse search missing a cheaper line.
    The memo key carries the boundary state and the word ends, so one continuation reaches the
    same future as any other and the cheaper reading is the one chosen; the two lines hold that
    in the scan.
    """
    path = scan_of('epodes')
    if not path.exists():
        pytest.skip(f'no scan at {path}, so there is nothing to hold to the lock')
    readings = {
        word['text']: (record['cost'], word['weights'])
        for record in (json.loads(raw) for raw in path.open(encoding='utf-8'))
        for word in record['words']
        if word['text'] in ('Veja', 'hejulatio')
    }
    assert readings['Veja'] == (3, 'Sw')
    assert readings['hejulatio'] == (13, 'SwSwS')


def test_ierit_keeps_its_trisyllable_reading() -> None:
    """The common word `ierit` is read `i|e|rit`, not forced to consonant-initial `je|rit`."""
    path = scan_of('aeneid')
    if not path.exists():
        pytest.skip(f'no scan at {path}, so there is nothing to hold to the lock')
    for raw in path.open(encoding='utf-8'):
        record = json.loads(raw)
        if str(record.get('book')) == '7' and str(record.get('line')) == '223':
            word = next(word for word in record['words'] if word['text'] == 'ierit')
            assert word['syllables'] == 'i|e|rit'
            assert word['weights'] == 'wwS'
            return
    pytest.fail('Aeneid 7.223 is missing from the scan')


def test_sonaturum_uses_its_derived_future_participle_lengths() -> None:
    """Sermones 1.4.44 reads `sonaturum` as `wSSS` from the attested `sonātūrus` stem."""
    path = scan_of('sermones')
    if not path.exists():
        pytest.skip(f'no scan at {path}, so there is nothing to hold to the lock')
    for raw in path.open(encoding='utf-8'):
        record = json.loads(raw)
        for word in record['words']:
            if word['text'].rstrip(',') == 'sonaturum':
                assert word['syllables'] == 'so|na|tu|rum'
                assert word['weights'] == 'wSSS'
                return
    pytest.fail('sonaturum is missing from the Sermones scan')


def test_lingua_uses_the_labovelar_gu_onset() -> None:
    """Epistulae 1.1.57 reads `lingua` as `lin|gua` with a light final `a`, not a `ua` pair."""
    path = scan_of('epistulae')
    if not path.exists():
        pytest.skip(f'no scan at {path}, so there is nothing to hold to the lock')
    for raw in path.open(encoding='utf-8'):
        record = json.loads(raw)
        if str(record.get('book')) != '1' or str(record.get('line')) != '57':
            continue
        word = next(word for word in record['words'] if word['text'].rstrip(',') == 'lingua')
        assert word['syllables'] == 'lin|gua'
        assert word['weights'] == 'Sw'
        return
    pytest.fail('Epistulae 1.1.57 is missing from the scan')


def test_ulixei_reads_x_as_a_coda() -> None:
    """Epodes 17.16 reads `Ulixei` as `u|lix|e|i` with a short initial `u` and `x` closing `lix`."""
    path = scan_of('epodes')
    if not path.exists():
        pytest.skip(f'no scan at {path}, so there is nothing to hold to the lock')
    for raw in path.open(encoding='utf-8'):
        record = json.loads(raw)
        if str(record.get('book')) != '17' or str(record.get('line')) != '16':
            continue
        word = next(word for word in record['words'] if word['text'] == 'Ulixei')
        assert word['syllables'] == 'u|lix|e|i'
        assert word['weights'] == 'wSwS'
        assert record['cost'] == 0
        return
    pytest.fail('Epodes 17.16 is missing from the scan')


def test_medial_z_closes_the_syllable() -> None:
    """Aeneid 7.648 reads `Mezentius` as `mez|en|ti|us`, with medial `z` in the coda."""
    path = scan_of('aeneid')
    if not path.exists():
        pytest.skip(f'no scan at {path}, so there is nothing to hold to the lock')
    for raw in path.open(encoding='utf-8'):
        record = json.loads(raw)
        if str(record.get('book')) != '7' or str(record.get('line')) != '648':
            continue
        word = next(word for word in record['words'] if word['text'] == 'Mezentius')
        assert word['syllables'] == 'mez|en|ti|us'
        assert word['weights'] == 'SSww'
        return
    pytest.fail('Aeneid 7.648 is missing from the scan')


def test_no_scan_prints_a_consonant_before_a_consonantal_u() -> None:
    """A consonantal `u` heads its onset or is the `u` of `qu`, never the second of a cluster."""
    paths = [scan_of(name) for name in ('epodes', 'aeneid', 'satires')]
    present = [path for path in paths if path.exists()]
    if not present:
        pytest.skip('no scans under artefacts, so there is nothing to read')
    for path in present:
        with path.open(encoding='utf-8') as handle:
            for raw in handle:
                record = json.loads(raw)
                words = list(record['words'])
                for other in record.get('alternatives', ()):
                    words.extend(other['words'])
                for word in words:
                    for syllable in word['syllables'].split('|'):
                        for index, char in enumerate(syllable):
                            if char == 'v' and index and syllable[index - 1] not in 'aeiouy':
                                raise AssertionError(f'{path} prints {syllable}')


def test_a_scan_that_is_not_there_is_skipped_rather_than_read(tmp_path: Path) -> None:
    """The lock has to survive a machine that has not built the corpora."""
    assert figures_of(tmp_path / 'absent.jsonl') is None
