# Catullus branch handoff

**Status.** The `catullus` branch is cut from the merged `main` at `2d530b5` (PR 8). The Catullus 64 hexameter scan and the gap review page are working; the complete-works benchmark is not built, and the nine non-hexameter labels are not scanned.

## Working

- The Catullus 64 scan is `artefacts/catullus64-scan.jsonl` (409 lines), built from the hypotactic `catullus.json` through `spike/scan_aeneid.py` with `--work Poems`.
- The gap review page is `spike/gap_review.py` and `spike/gap_review.html`, served at `http://127.0.0.1:8765/` (the port is fixed). It lists the gap report's per-line blocks in one scrolling page; the line titles are citations such as `Carmina 64.15`.
- The marks are one store, `artefacts/gap-marks.json`, keyed by the citation (`Catullus/Carmina 64.49`), so they survive any scan range. The page's default filter is `unmarked`; the `gold-error` and `grammar-only` filters show the marked lines for clearing. The report tools (`spike/iambic_gaps.py`, `spike/mismatches.py`) read the same store, and their `--grammar` flag re-includes the grammar-only lines.
- The special cases are one file, `knowledge/exceptions.toml`, with `[[reading]]`, `[[division]]` and `[[compression]]` sections. It holds the former `corrections.toml`, `divisions.toml` and `compressions.toml` entries (the `o`, `uis`, `ieiunae`, `canidia`, `tacuit`, `ionius` and `dehinc` cases) and the `thesei` reading and `The|sei` division. The old files are deleted; `spike/reader.py` reads the one file.
- The five gates pass and the coverage is 99.78%. The latest commit is `e88ab33`. The tests for the review are `tests/test_gap_marks.py` and `tests/test_gap_review.py`.

## Open

- The page reports three gaps (`Carmina 64.15`, `64.49`, `64.78`) under the default `--kind gold`. `Carmina 64.121` is absent even though the scan still differs from gold: the `Thesei` now scans `the|sei` as `SS`, but the line's sequence is `Sww.S.SS.SS.SSww.Sw.` against gold's `SwwSSSSSSSwwSS` and the status is hypermetric. The cause of the omission is not yet found; the `collect_hexameter` classification (`gold_ok`, the `forgiven` concession and `sa.agree`) needs tracing. The requirement is that the page show every line not excluded by a mark.
- The complete-works benchmark is not written. The corpus is the hypotactic `catullus.json`, 2,301 lines: hexameter 800, pentameter 325, hendecasyllables 552, glycpher 259, scazon 126, galliamb 93, ia6g 55, sapadon 40, priapean 26, iamtetcata 13 and asc5 12. Only the hexameter 64 scan exists; the other meter shapes and the driver are still to come.
- The lead waived the design note for this experimental branch. The `docs/handoff.md` and `docs/design/spike-report.md` point at `knowledge/exceptions.toml`.
