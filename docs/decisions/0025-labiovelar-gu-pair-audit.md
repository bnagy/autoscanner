# 0025 — Skip the labiovelar `ngu` in the vowel-pair audit

**Status:** accepted · **Date:** 2027-01-01 · **Decided by:** project lead · **Refines:** ADR 0013

## Context

ADR 0013 and `knowledge/quantity/position.toml` treat the `u` of `ngu` as the +round feature of a
single onset, not a vowel. Epistulae 1.1.57 (`est lingua fidesque`) still scanned `lingua` as
`lin|gua` with two heavy syllables at cost 14.5, while gold has the light final `a` of `lingua`:
`lingua`'s correct `Sw` reading was charged 19 by `audit.pair_cost` because the printed syllable
`gua` looked like the vowel pair `ua`. The same bug affected other words with a labiovelar `ngu`.

## Ruling

`audit.pair_cost` skips a printed `u` that is the second letter of a labiovelar `ngu` before a
vowel, as it already skips the `u` of `qu`; the pair audit does not charge a feature of the onset
as a vowel pair. The syllable weights and division rules are unchanged.

## Consequences

- Epistulae 1.1.57 now reads `lingua` as `lin|gua` with `Sw` and agrees with gold; the full 19-work
  rescan returns the corpus to the pre-orthography baseline totals: 23,749 raw and 23,740 objective.
- `tests/test_audit.py` checks that `lin|gua` pays nothing even when the `ua` pair is fully heavy;
  `tests/test_corpus_regression.py` holds Epistulae 1.1.57's `lingua` to `Sw`.
