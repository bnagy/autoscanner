# Poem shape register, and one scanner

**Status:** draft, 2026-12-21.

## 1. Purpose

The scanner needs one place to decide which shape each line of a poem is scanned in.
`knowledge/meters/latin.toml` defines shapes, and `spike/meter.py` expands them, but the choice
of a shape currently lives in the driver that calls them: `scan_elegiacs.py` carries a meter-label
map and a poem override for Catullus 52, `scan_iambics.py` carries a line-parity table for the
Horatian strophe, and `scan_aeneid.py` hard-codes hexameter as its default. The names of those
files describe their original experiments, not the work they now do; `scan_elegiacs.py` scans most
of the Catullus corpus, including iambic and Aeolic meters.

This note proposes a poem shape register and one poem-driven scanner. The register maps a poem to
the shape plan for its lines. The scanner reads a poem, asks the register for each line's shape,
and scans it. The named scanner modules are removed unless a meter has a requirement that cannot
be expressed as a shape plan or a shared scanning option.

## 2. What is actually unique

There is no meter-specific algorithm in the three named scanners. They share token preparation,
the lattice, the decoder, the record writer and the agreement measure. The differences are data or
options:

* the Catullus meters are a lookup from poem and line to a shape, including the fixed shapes for
  Catullus 4, 29 and 52 and the couplet shapes `hexameter` and `pentameter`;
* the Horatian iambic strophe is a line-index plan (`ia3` then `ia2`), with the epode alternative
  selecting `epode_ia3` and `epode_ia2`;
* `scan_aeneid.py` adds an optional second oracle (pedecerto), onset settings, macron stripping
  and the evidence printed beside a record. These are shared scanning and reporting options, not a
  hexameter rule. The file also holds utilities imported by the other drivers (`read_lines`,
  `token_of`, `_record`, `price_table`, `book_of`, `is_work`); those move to a shared module before
  the file is removed.

One meter-specific branch is in the wrong layer today: `scan_elegiacs.py` sets
`SOFT_POSITION_COST` only for the pentameter, priapean and galliambic shapes. Eligibility for that
licence belongs with the shape or its register plan, not in a driver's list of shape names.

## 3. Register and structure data

The register is human-editable TOML data, not a Python dictionary. `spike/poem_shapes.py` loads
and validates it; it does not contain any highest-level descriptor names. There are three
separate namespaces, each in data.

The line shapes remain in `knowledge/meters/latin.toml` under `[shape]`, and the existing `elegy`
entry moves to the `elegiac_couplets` structure rather than restating the couplet. A stanza is a
sequence of line-shape names in `knowledge/meters/structures.toml` under `[structure]`, with `;`
separating the lines of one stanza:

```toml
[structure]
elegiac_couplets = "hexameter ; pentameter"
iambic_strophe = "ia3 ; ia2"
epode_iambic_strophe = "epode_ia3 ; epode_ia2"
pure_iambic_trimeter = "pure_ia3"
iambic_trimeter = "senarius"
glyconic_pherecratean = "glycpher"
sapphic_adonic_stanza = "sapphic_hendecasyllable ; sapphic_hendecasyllable ; sapphic_hendecasyllable ; adonic"
```

A one-line structure names a single line shape, so `glyconic_pherecratean = "glycpher"` is the
poem-level descriptor for a poem whose every line has the line shape `glycpher`. The names on the
right are line shapes; the names on the left are poem-level descriptors.

The poem register is `knowledge/poems/catullus.toml` (one file per author). It maps the canonical
poem title to structures, keyed together with the author. The title follows the syntax-danger
paper's `canonical_title` generator (`/Users/ben/code/syntax/hypotactic.py`): the work name, the
optional book number, and the poem number, with a repeated number disambiguated by a trailing `b`,
`c`, and so on. Thus `Odes 1.1`, `Poems 64` and `Epodes 16b` are titles, and `(Horace, "Odes 1.1")`
is the register key that separates the first poem of each book:

```toml
[author]
name = "Catullus"

[[poem]]
titles = ["Poems 4", "Poems 29"]
structure = "pure_iambic_trimeter"

[[poem]]
titles = ["Poems 52"]
structure = "iambic_trimeter"

[[poem]]
titles = ["Poems 65", "Poems 66"]
structure = "elegiac_couplets"

[[poem]]
titles = ["Poems 11", "Poems 51"]
structure = "sapphic_adonic_stanza"
```

A poem is read as repetitions of its structure: `iambic_strophe` gives `ia3, ia2, ia3, ia2, ...`;
`sapadon` gives three Sapphic lines and an Adonic, repeated; `elegiac_couplets` gives a hexameter
and a pentameter; a one-line structure repeats its line shape. The loader reads each author's
`titles` list, checks that every structure references defined line shapes and that no
`(author, title)` pair is listed twice, and rejects malformed entries before scanning.

Corpus line labels are a third namespace, mapped to line shapes in data, for example
`glycpher -> glycpher`; a gold label is evidence of what the corpus says, not a Python identifier.
Report templates and shape-specific settings such as soft-position eligibility are also data
keyed by shape, not `if shape == ...` branches in the scanner or report.

Renaming a highest-level descriptor is therefore a data edit only. Changing the
`glyconic_pherecratean` structure descriptor to `glyconic_and_pherecratean` in `structures.toml`
and the poem entries that name it leaves every Python module untouched; the scan records and
metadata carry the new name.
If the line shape `glycpher` itself is renamed, only the `[shape]` entry and the label mapping in
data change. The loader performs the lookup by name at run time and never consults a list of known
descriptors.

## 4. Scanner interface

A new module, `spike/scan_poems.py`, is the only scanner driver. It takes an author, a work and an
optional poem or meter selection, reads the poems from the gold artefact, and scans each line in
the shape returned by the register. It owns the shared CLI options now spread across the named
drivers: artefact and lexicon paths, profiles, limits, pedecerto, quantities, grammar hints and
the optional rerank mode. A selected poem with no register entry is an error, not a silent default.

Each JSONL record gains a `shape` field naming the shape actually used, and the sidecar records
the register entries and the scanner settings. The gap report and `mismatches.render` read the
record's shape instead of `mismatches.SHAPE_OF[line.meter]`; the shape-pattern table stays keyed by
shape name. The record schema version is incremented for the added field.

The extraction order is: move the shared helpers out of `scan_aeneid.py`; add the register and its
tests; implement `scan_poems.py` and make it reproduce the existing scans; repoint
`anneal_prices.WORK_ARGV` and `gap_review`; delete `scan_elegiacs.py`, `scan_iambics.py` and
`scan_aeneid.py`. No compatibility wrapper is kept beyond the migration, because a wrapper that
still chooses shapes would recreate the second source of truth this note removes.

## 5. Invariants

* A shape name comes from `knowledge/meters/latin.toml`; the register never constructs weights.
* The register is the only selector of a shape; the scanner never chooses by meter name or poem
  number directly.
* Every scanned record names the shape it used, and metadata names the register version or
  entries.
* Shape-specific licence eligibility lives with the shape or register entry, not in the scanner.
* No Python module names a highest-level structure descriptor or branches on one; descriptor names
  are read from data and passed through unchanged.
* A missing poem plan, an unknown line label, an impossible line index and an unknown shape are
  reported as errors rather than resolved by a nearest match.
* The named scanner modules have no scanning code left; reports continue to read the shared
  records.

## 6. Failure modes

A missing register entry is an error naming the poem and line. A plan that is asked for a line
index it does not cover is an error, as is a line whose meter is not among a meter-keyed plan's
keys. A shape that cannot be expanded fails when `meter.build` loads the shape. A malformed shape
plan is rejected when the register is loaded, before any file is read. A scan with no matching
poem writes an empty result and exits successfully, while a requested poem that does not exist in
the work is an error.

## 7. Test plan

Tests cover the register by lookup: `Poems 4` and `Poems 29` resolve to `pure_ia3`, `Poems 52` to
`senarius`, an elegiac poem resolves its hexameter and pentameter lines differently, and the
Horatian strophe alternates `ia3` and `ia2`. Odes titles with books resolve separately, and a
repeated Epodes number resolves to its suffix. A missing key and an out-of-range line index both
raise. A rename test copies the
structure and poem files to a temporary directory, changes the `glycpher` descriptor to
`glyconic_pherecratean` in both, and verifies that loading, scanning and record output use the new
name without touching Python; a static test checks that no Python source names a structure
descriptor other than through data.

Integration tests run `scan_poems.py` over Catullus `ia6g` and require 55 of 55 lines to agree with
gold; they repeat the existing elegy, glycpher, hendecasyllable, priapean, scazon, galliambic,
Horatian epode and Aeneid scans at their recorded totals. They assert that each record carries its
shape, that the gap report uses that shape, and that the metadata records the register.

