# 0006 — Quantity belongs to the nucleus, and a syllable is a type

**Status:** accepted · **Date:** 2026-12-01 · **Decided by:** project lead · **Refines:** ADR 0003, and
the `Length` placement in M2 note §4

## Context

Length is currently a property of a letter. `Reading.lengths` holds one value per vowel letter,
`Letter.long` records that the printed character carried a macron, and the analyser reconstructs
per-syllable quantity from those by three special cases: `_reading_lengths` forces `LONG` on a
diphthong, `measure_quantity` excludes diphthong nuclei from its denominator, and the weight options
tag a diphthong nucleus `long-vowel` because the only thing they can see is a length. A fourth
convention decides what counts as a diphthong at all: a hardcoded eight-pair set in `quantity`, which
agrees with neither the profile that prices a grouping nor the division that chose one. A diphthong is
a nucleus of two letters that is long as a unit; neither of its letters is long, and the project's own
rule that a vowel is long or short has no subject in `ae`.

Nothing in the architecture holds a syllable's structure either. `syllabify.Division` is a tuple of cut
indices, `syllables()` turns it into strings, and onset and coda are computed on demand by
`quantity._coda_and_onset` and, separately and differently, by `mine._onset`. The rhyme calculation
planned for a later milestone needs formal properties of a syllable — its nucleus, that nucleus's kind
and length, its coda — and those helpers cannot supply them.

## Options considered

1. **Keep length on letters and add the syllable type alone.** Rejected. The three special cases
   survive, and the type would have to ask a letter for a quantity the letter does not own.
2. **Move length to nuclei and store per-nucleus lengths in the artefact.** Rejected. A reading cannot
   know the division, and the nucleus structure depends on it: `sae|uae` has one nucleus and
   `sa|e|uae` has three, on the same letters.
3. **Move length to nuclei in the analysis, keep per-letter lengths in the artefact, and group them in
   the analyser where the division is known.** Accepted.

## Ruling

Quantity belongs to the nucleus. A syllable is a type with a nullable onset, a nucleus that carries its
kind and its length, and a nullable coda, and a syllable's weight is derived from those in one place.
The artefact continues to state one length per vowel letter, because that is the most a reading can
know; the grouping into nuclei is the analyser's, and it happens where the division is known.

## Consequences

- `quantity` gains `Nucleus` and `Syllable`, and `Length` moves from the reading's letters to the
  nucleus.
- The three special cases disappear: a diphthong becomes a nucleus kind rather than a forced length,
  the measurement reads the nucleus, and a weight tag can name the diphthong.
- `Letter.long` stays, as evidence about the printed character rather than a conclusion about a vowel.
- `evaluate.measure_quantity` maps gold syllables to nuclei rather than to vowel positions, which is
  the fiddliest part of the change.
- The clitic splitter, the morphology and the decoder all consume these types, so the change lands
  before M3 rather than after it.
- `mine._onset` and `quantity._coda_and_onset` are replaced by the type.
- The rhyme calculation gets nucleus identity, nucleus length, onset and coda without recomputing any
  of them.
