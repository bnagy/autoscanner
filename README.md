# autoscanner

Automatic metrical scansion of Latin verse.

Takes plain Latin text, one verse per line, with or without macra, with or without
`u`/`v` and `i`/`j` normalisation, and returns a metrical analysis: syllables and their
weights, feet, meter, elisions, and the reasons for each decision.

## Status

Design phase. No scansion code exists yet. The plan, scope boundaries and milestone gates
are in [`docs/plan.md`](docs/plan.md); the working list of open decisions is in
[`questions.md`](questions.md); per-module design notes will appear in `docs/design/`.

## Documentation

- [`AGENTS.md`](AGENTS.md) — conventions for working in this repository, including document style
- [`docs/plan.md`](docs/plan.md) — scope, architecture, evaluation, milestones
- [`docs/data.md`](docs/data.md) — corpora: provenance, hashes, inventory, licences
- [`docs/reference/meter-labels.md`](docs/reference/meter-labels.md) — corpus meter labels
- [`docs/reference/prior-work.md`](docs/reference/prior-work.md) — Anceps, Nolden (LSTM/CRF), what we take
- [`questions.md`](questions.md) — decision log
- [`docs/decisions/`](docs/decisions) — ADRs, one per settled choice

## Install

```bash
python -m pip install -e ".[dev]"
```

Python 3.11 or newer.

## Data

No corpus data is included. The scanner reads a local copy of the hypotactic JSON export;
derived artefacts are built locally and are never committed. See `docs/plan.md` §4.

## Licence

Code: MIT ([`LICENSE`](LICENSE)). Documentation: CC-BY-4.0. Input corpora carry their own
terms; see `docs/plan.md` §4.
