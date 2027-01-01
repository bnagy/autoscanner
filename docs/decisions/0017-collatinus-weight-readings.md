# 0017 — Collatinus readings are syllable weights, not vowel lengths

**Status:** accepted · **Date:** 2026-12-30 · **Decided by:** project lead · **Refines:** ADR 0015

## Context

ADR 0015 added Collatinus as a live lexical source by converting its marked forms into `Reading`
records with vowel lengths. That conversion misread the source: Collatinus prints syllable
quantities after its own prosodic rules, so it writes `tērra` for `terra`, `mōllis` for `mollis`,
`īlle` for `ille` and `ēsse` for `esse`, where the vowel is short by nature and the syllable is
heavy only by position. It also lengthens a final vowel before an enclitic. Feeding those marks
into the native-length lexicon created phantom length alternatives and let Collatinus's differing
readings switch off `LemmaFinalLexicon`'s short-final preference; `tonantis` at Epodes 2.29 was the
visible symptom.

## Options considered

1. **Strip positional marks from Collatinus forms and keep length readings.** Rejected. Collatinus
   does not expose a separate native-quantity layer, and a closed-syllable macron cannot be told
   apart from a long vowel without guessing.
2. **Keep Collatinus out of the reader and use it only in gap reports.** Rejected as the whole
   answer. Its prosodic evidence still has value as an alternative weight reading for the line.
3. **Represent Collatinus as `WeightReading` records offered beside the reader's own
   weightings.** Accepted. Its marked forms remain post-prosodic syllable weights, distinct from
   the vowel-length readings the bundled lexicon holds.

## Ruling

Collatinus supplies `WeightReading` patterns at rank 3 and never enters the length lexicon. A
weight pattern matches a division with the same syllable count; its non-final syllable weights are
kept, its vowel lengths stay unknown, and its final weight is used only where the line's position
rules allow both weights. The bundled Wiktionary and Lewis & Short length readings are untouched,
so the scan without Collatinus is byte-for-byte the baseline scan.

## Consequences

- `WithCollatinus` and the length conversion are removed; `Reader` takes the Collatinus source as
a separate `weight_source`, and `quantity.WeightReading` names the evidence type.
- Collatinus no longer affects `LemmaFinalLexicon` or any other length-reading wrapper, and the
  per-source workaround for that interaction is withdrawn.
- The iambic-strophe scan with Collatinus agrees with gold on 352 of 366 lines; the scan without
  it reproduces the previous baseline exactly.
