# 0001 — Optionality marks in the scansion features

**Status:** accepted · **Date:** 2026-11-29 · **Decided by:** project lead

## Context

The hypotactic scansion field carries 52 distinct tokens. Nearly all of them say why a syllable
has the weight it has. Three say something else. `orlong` occurs 8 times, `orshort` 5, and
`orHiatus` once, and in every instance the token names a weight the annotator did *not* use:

| token | recorded weight | instance |
|---|---|---|
| `orlong` | short (8 of 8) | `fiāmus` → `fi`, `homo culpam` → `mo`, `male mihi` → `le`, `parcet, eadem` → `cet,` |
| `orshort` | long (4 of 5) | `Philopolemus tuus` → `mus`, `dignus est` → `est`, `simul` → `mul`, `ēī` → `ē` |
| `orHiatus` | elided | `portū` → `tū` |

Every instance stands where the metre does not decide: at a `dihaeresis` (2), at a `locjac1` (1),
line-final (1), on a syllable closed by a consonant that a following boundary releases (2), or on
an elided syllable (1).

## Options considered

1. **Map to `SYSTOLE` and `DIASTOLE`.** Rejected. Those features assert that the weight departs
   from the expected, and the source asserts no such thing. It would also label ordinary closed
   syllables long by position — three of the five `orshort` instances — as anomalies, when they
   are the commonest pattern in the language.
2. **Read as evidence of lexical quantity for the M2 lexicon** (`orlong` ⇒ the vowel is long by
   nature). Rejected. The source spells that convention `orig_qant`, which occurs separately
   (once, on `īs.`), and doubt has its own markers (`longs?`, `bb?`, `bil?`, `oq?`), which these
   are not.
3. **Keep them in `raw_features` and reserve them for the metrics.** Accepted.

## Ruling

`orlong`, `orshort` and `orHiatus` record that the annotation is one of at least two legal
scansions. They are not modelled, not mapped onto `SYSTOLE` and `DIASTOLE`, and not fed to the
decoder. They stay in `raw_features`, and they are evidence for the equivalence and legality
metrics: at a flagged syllable a scansion differing from gold is licensed rather than wrong.

## Consequences

- No change to the six-member feature enum.
- The deferred equivalence metric (ruling D2) has a source-given seed: gold names the syllable
  and the alternative weight.
- Volume is negligible — thirteen syllables in 2,685,176 — so nothing in the evaluation changes
  materially; what matters is that a licence and an anomaly are not conflated.
