# 0023 — Orthography-neutral reading alignment and scansion cuts

**Status:** accepted · **Date:** 2027-01-01 · **Decided by:** project lead · **Refines:** ADRs 0008
and 0013

## Context

The orthography layer folds `v` to `u` and `j` to `i` and says the analysis never reads the
printed character (ADR 0008, design M1 §12). The reader broke that invariant in two places:
`_written_consonant` let a printed `j` or `v` release a reading slot to a consonant role, and
`_spelt_consonant` let a printed `j` or `v` settle a word's initial onset. `Pactumejus` and
`Pactumeius` therefore produced different readings and costs.

Mined name scansions had the same problem. Gold's `Pac|tu|me|jus` folds to `pac|tu|me|ius`, and
using those raw cuts treated `ius` as a null-onset diphthong. That gave the wrong division the
scansion waiver while the phonotactic geminate division `pac|tu|mej|us` paid the boundary price;
Epodes 17.50 consequently chose `SwSS` rather than the gold `SwSw`.

## Options considered

1. **Keep the printed j/v carve-outs and fix only the scansion entry.** Rejected: it preserves the
   spelling dependence that the oldest orthography invariant forbids, and a future spelling variant
   would reintroduce the same divergence.
2. **Ignore all stated vowel lengths on consonant roles.** Rejected by the first full rescan: it
   let readings such as `tenuis` take `ten|vis`, losing 109 lines across the corpus.
3. **Keep stated lengths as constraints, with the initial glide exception, and map scansion
   cuts onto the phonotactic lattice.** Accepted. A reading that states one length per vowel
   keeps those lengths, so a stated short vowel rejects a consonantal division identically for
   both spellings. A word-initial `i` or `u` before a vowel remains a glide because that role is
   phonotactic. The reader maps a mined scansion's `i`+vowel syllable to the lattice division
   whose intervocalic `i` is the geminate coda, preserving the scansion's weight evidence on the
   consonant reading.

## Consequences

- The full 19-work rescan changes raw agreement from 23,749 to 23,746 and the annealer objective
  from 23,740 to 23,737. Epodes 17.50 gains `SwSw` (`pac|tu|mej|us`), and Ars Poetica 1.124,
  Odes 1.27 and Sermones 2.70 gain through the initial `i`/`u` readings (`Ixion`/`Io`, `Iapeti`,
  `uvescit`). Seven lines lost their old parse because it depended on the printed spelling: five
  `volvit`/`volvere`/`volvi` lines where `volo` had been read against a consonantal `v`, and two
  Aeneid `Troia` lines where the three-syllable minority reading lost to the consonant division.
- `_option_sets` keeps options with the same weights but opposite `requires` for a following
  `i`/`u`; dropping one of them had forced `tempestas ierit` to consonant-initial `je|rit`
  instead of the known trisyllabic `i|e|rit`, and the same mechanism now lets the trisyllabic
  option win.
- `tests/test_orthography_invariance.py` checks that `j`/`i` and `v`/`u` spellings produce the
  same readings and tokens, that stated lengths reject contradictory consonant roles, that
  mined `ius` cuts map to `mej|us`, and that tied weights keep both next-word requirements.
- `tests/test_scansions.py` checks the lattice-cut override; `tests/test_corpus_regression.py`
  holds Aeneid 7.223 to `i|e|rit`/`wwS` and records the rescan in the Aeneid and Satires lock
  digests and counters.
