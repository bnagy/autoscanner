# Architecture, as it stands after the scanning experiments

**Status:** draft for review, 2026-12-10. This note is a picture rather than a specification: the specification is [`../plan.md`](../plan.md) §2 and §3, and the per-module design notes under this directory. What it adds is a single view of a system that has grown a scanning half, with the question a reader actually has: where each thing lives, which §2 sets out, and what is real, which §4 does.

## 1. The picture

![One line through the scanner](architecture-pipeline.png)

The figure is one line's journey. The text is normalised, divided and weighted, read into a lattice of candidate readings, and placed in the meter by the decoder, which produces the record of the line. The records are then set against the two oracles, hypotactic gold and pedecerto, to produce the gap report. The bands above and below the chain say what each stage reads: the knowledge base is committed and edited by hand, and the artefacts are built locally from corpora and are gitignored. The figure's source is `architecture-pipeline.dot`, and `dot -Tpng -Gdpi=130` regenerates the PNG.

## 2. What each stage does, and where it lives

| stage | what happens | lives in | state |
|---|---|---|---|
| text | normalises each word, keeps a span back to the source, and picks the orthography profile that reads it | `src/autoscanner/text.py`, `orthography.py` | on `main` |
| syllabify | lists the divisions a word admits, and prices a cut of a consonant run in proportion to how rarely the corpus uses it | `src/autoscanner/syllabify.py` | on `main` |
| quantity | turns vowel lengths and the classes Allen states into syllable weights | `src/autoscanner/quantity.py` | on `main` |
| lattice | reads each word into the divisions and weightings it admits, consulting the corpus's counts, nuclei and clusters and pricing what it cannot settle; it knows nothing of the meter | `spike/lattice.py`, `spike/reader.py` | branch, stays a spike |
| decoder | folds those options against the meter's template, cheapest first, and names the status the line reaches: `ok`, `hypermetric`, `partial` or `unscannable` | `spike/decoder.py`, `spike/scanner.py`, `spike/meter.py`, `src/autoscanner/prices.py`, `profiles.py` | spike, with `prices` and `profiles` moving from the branch |
| record | writes one JSONL row per line: status, note, cost, marks, feet, the reading taken for each word, hypotactic gold's marks beside them, and pedecerto's words | `spike/scan_poems.py`, `spike/scan_common.py` | branch, stays a spike |
| report | sets each record beside the gold line and pedecerto's, names what each disagreement is, and writes the gap report | `spike/mismatches.py`, `spike/iambic_gaps.py`, `src/autoscanner/oracles.py`, `evaluate.py` | spike, with `oracles` and `evaluate` moving from the branch |

Three tables the lattice consults are not stages. `counts.jsonl` is mined from the gold corpus by `autoscanner mine-scan-counts`, `nuclei.jsonl` by `spike/mine_nuclei.py`, and `clusters.jsonl` by `spike/mine_clusters.py`, all into the artefacts directory, so a run reads them rather than working them out. That is why the figure shows them in the artefacts band and not in the chain.

### 2.1 The language layer and the meter layer

General Latin linguistic knowledge and its processing are one layer for every meter: the divisions, vowel lengths, position rules and phonotactics, and the tables that state them, are read by `spike/lattice.py` and `spike/reader.py` before a driver chooses a template. The meter is the other layer: `spike/meter.py` states the template and `spike/scanner.py` composes the reader's options with it, while the drivers choose the shape and write the record. A change that makes one meter read the language differently belongs in the meter layer and states why; it is never a new general rule.

## 3. Where the meter comes from

![Where the meter comes from](architecture-meters.png)

A shape in `knowledge/meters/latin.toml` is an expression, and `shapes.readings` expands it into the concrete weight sequences it admits, each with its cost and the offset at which its components end. The amounts a shape names, `spondaic`, `loose_close` and `third_foot_caesura`, resolve to constants in `src/autoscanner/prices.py` when the expansion runs, and a run's profile has already set those constants from `knowledge/profile/default.toml`; that is why `meter.build` applies a profile before it expands, and what comes back is the template the decoder folds a line against.

A shape is data rather than code: nothing is generated, and the file is read each time a template is built. The figure's source is `architecture-meters.dot`.

## 4. What the picture does not show

Three things exist only on paper, and are worth not mistaking for implementation. The shape language states more than the expander reads: `#` and `~` are read, as a word end the meter wants or refuses at that offset, and the decoder charges a parse that gets one wrong, but no shape names `@third_foot_caesura` yet, and the `[[convention]]` table and selectors of [`m3-meters.md`](m3-meters.md) §3.2 are described and not read. The pentameter and the couplet are read by `spike/scan_elegiacs.py`, which chooses a line's shape from the corpus's line meter and scans the two lines of a couplet in alternation; the `;` separator itself is still not read, so the couplet is driven rather than scanned as one expression.

The third is where the scanning half lives. The lattice and reader, the decoder and scanner, the meter and the two drivers are a proof of concept on `scanning-experiments`: they are not in `src`, and `mypy` does not see them. The rest, from counts and nuclei through prices and profiles to the oracles and `evaluate`, has moved into `src`, and the plan counts only what has moved there with tests, which is why the merge lands in stages rather than as one change.
