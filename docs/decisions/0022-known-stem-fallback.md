# 0022 — Preserve known stems in unknown-vowel fallbacks

**Status:** accepted · **Date:** 2027-01-01 · **Decided by:** project lead

## Context

A lexical reading that cannot fill a line can fall back to an all-unknown weighting. This discarded
the whole word's vowel evidence to change one ending syllable. `Nereium` at Epodes 17.8 is the
clearest case: the reading `Nērēĭŭm` ends short, the senarius needs a heavy close, and the fallback
chose `wSwS` at the anceps rather than the `SSwS` the inflection table supports. `Hymenaee` in
Catullus 61, `Nereides` at Catullus 64.15 and `Jule` at Epistulae 1.3.1 showed the same loss of stem
evidence.

## Options considered

1. **Keep the all-unknown fallback.** Rejected: it throws away known stem quantities and chooses
   `wSwS` for `Nereium` when the lookup and gold agree on `SSwS`.
2. **Prefer fallbacks that match a global standard scan.** Rejected as the primary rule: without a
   named source for “standard”, it can smuggle an arbitrary preference into an anceps.
3. **Preserve a known stem in the fallback.** Accepted. The Wiktionary inflection table in
   `artefacts/lexicon` supplies the stem as the longest common prefix of a lemma and part of
   speech's forms, excluding alternative-only spellings; a one-vowel prefix is not accepted. A
   stem-preserving fallback keeps the reading's stated stem lengths and leaves the ending to the
   rules, while the all-unknown fallback remains available.

## Ruling

The shared scanner builds the stem table from the Wiktionary forms once per reader and passes it to
the weighting ladder. The fallback emits `stem:<lemma>:<pos>` rules and is available in every scan
by default; no command-line switch is needed. Collatinus remains a live weight source; its lookup
does not expose the form table the stem rule uses.

## Consequences

- Across the 18 scans, raw agreement rises from 23,731 to 23,749 and the annealer objective from
  23,722 to 23,740, with no losses: `Nereium` at Epodes 17.8, 15 `Hymenaee` lines in Catullus 61,
  `Nereides` at Catullus 64.15 and `Jule` at Epistulae 1.3.1.
- Requiring two stem vowels removes degenerate prefixes such as `rus -> ru`, which otherwise caused
  one regression at Sermones 1.6.102.
- `tests/test_quantity.py` covers the weighting fallback and `tests/test_stems.py` covers stem
  extraction; the Aeneid and Satires lock digests record the additional alternatives.
