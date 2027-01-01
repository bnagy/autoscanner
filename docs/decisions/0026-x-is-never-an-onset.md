# 0026 — `x` is never a syllable onset

**Status:** accepted · **Date:** 2027-01-01 · **Decided by:** project lead

## Context

`x` stands for `/ks/`: its `k` closes the syllable before it and its `s` opens the next. The corpus
division tool instead heads `x` in 8,940 of 12,271 cases (`a|xis`, `U|li|xei`), although its
weights make the preceding syllable heavy in 8,822 of 8,851 cases before an internal `x`. The
scanner had kept that x-onset division as a cost-1 lattice alternative, `PositionRules.opening`
counted onset `x` as one consonant, `before = "x"` listed a vowel class as long, and
`spike/mine_quantities.py` counted the written onset `x` as one consonant. The miner therefore
recorded `axis` (ordinal 0, heavy 46) and `ulixei` (ordinal 1, heavy 6) as clean long vowels. That
charged Wiktionary's short `i` in `Ulixei` and short `a` in `axis` six points, letting Collatinus's
`Ū̆līxĕī` readings (initial `u` anceps) win by tie-break at Epodes 17.16.

## Ruling

`x` stands for `k` in the coda and `s` in the onset of the next syllable. The orthography places
`x` in the leftmost syllable and never offers it as an onset; a coda `x` counts two for position,
and an `x` in a following onset would also count two. A vowel before `x` is not a lengthening class.
`mine_quantities.py` treats a syllable before `x` as not clean length evidence, and the quantities
table is re-mined.

## Consequences

- The quantities table drops from 172,676 to 171,275 slots and from 1,247,820 to 1,239,208 clean
  tokens.
- The full 19-work rescan gains Aeneid 5.824 (`exercitus`), Epodes 17.16 (`Ulixei` `u|lix|e|i` `wSwS`,
  cost 0), and Odes 3.3.14 (`vexere` `vex|e|re`, a grammar-only-marked line), with no losses:
  23,752 raw and 23,742 objective, up from 23,749 and 23,740.
- `tests/test_syllabify.py` holds `axis` to the single division `ax|is`;
  `tests/test_mine_quantities.py` excludes `a|xis` and `U|li|xei` from length evidence;
  `tests/test_corpus_regression.py` holds Epodes 17.16 to `u|lix|e|i`/`wSwS` and records the
  Aeneid and Satires lock updates.
