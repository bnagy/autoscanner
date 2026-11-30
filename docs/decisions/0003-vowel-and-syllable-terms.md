# 0003 — Vowels are long or short; syllables are heavy or light

**Status:** accepted · **Date:** 2026-11-30 · **Decided by:** project lead

## Context

Allen keeps two properties apart throughout *Vox Latina*: a vowel is long or short by nature, and a
syllable is heavy or light. English usage often collapses them, speaking of a "long syllable" for a
closed one, and the corpus encourages the confusion, because its `weight` field names a syllable's
scansion and its macra are printed on syllables that scan heavy.

M1 needs both properties already: `Weight` records what a syllable scans as, and `Letter.long`
records that a printed vowel carried a macron. What M1 did not do was say which property a macron
denotes, and the measurement shows that the answer in this corpus is weight: of 716,518 macronised
syllables, 694,079 are long, 22,309 elided, 99 short and 31 unknown, and 47.04% of line-final
syllables carry a mark where the meter admits either quantity. A mark that follows the scansion
cannot be evidence of the vowel.

M2 is the milestone that must infer vowel length, so the distinction has to be settled before it
starts.

## Options considered

1. **Keep "long" and "short" for both properties**, distinguishing them by context. Rejected. The
   context is exactly where the errors occur: a vowel before `ns` is long, the syllable is heavy, and
   a sentence that says "long" for both cannot state the rule.
2. **Mark heavy syllables with macra**, so that output matches the source's practice. Rejected. It
   would launder the meter's judgements into the lexicon, and make the analyser unable to distinguish
   a vowel whose length is known from one whose syllable merely scanned heavy.
3. **Adopt the distinction and mark only vowels known to be long.** Accepted.

## Ruling

A vowel is **long** or **short**; its length is a property of the word. A syllable is **heavy** or
**light**; its weight follows from the vowel's length where that is known, and from position where
the letters close it. The project uses the two vocabularies for the two properties, in code,
docstrings, tests and prose.

M2 marks a vowel only when it is certain the vowel is long. A vowel whose length cannot be
established is recorded as unknown. A syllable that is heavy by position never produces a macron: in
`patris` the first syllable is heavy under `pat|ris` and light under `pa|tris`, and the `a` is short
either way, so no division of that word licenses a mark.

The corpus's macra are read as statements about weight, and are evidence about a vowel only where the
meter cannot be the explanation — an open syllable away from the line end, with no licence marked
(design note M2 §6).

## Consequences

- `quantity.Length` (long, short, unknown) is a distinct type from `model.Weight` (heavy, light,
  elided, unknown). The serialised artefact keeps the source's own strings, since it mirrors the
  source; the Python names and the prose take the ruled vocabulary.
- The end-to-end metric is syllable weight; the lexicon's metric is vowel length, reported only where
  the length is determinable.
- An output macron is a strict subset of what the evidence licenses, which is a testable property
  over a corpus sample.
- The gate thresholds in the M2 note are stated in these terms, and the plan's "nucleus-weight
  accuracy" is restated as vowel-length accuracy when M2's section of the plan is next revised.
