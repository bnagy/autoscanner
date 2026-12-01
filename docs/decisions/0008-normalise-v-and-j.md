# 0008 — `v` and `j` are normalised at every source

**Status:** accepted · **Date:** 2026-12-01 · **Decided by:** project lead · **Supersedes:** the
printed-letter alignment of M2 note §6

## Context

The index keys on a normalised form in which `v` is `u` and `j` is `i`, while dictionaries print
either spelling, and texts do the same. The artefact therefore aligned a reading's lengths to whatever
spelling the dictionary used, which meant a reading built from `vulgus` carried two lengths for a key
that has three vowel letters, and every vowel of 8,530 keys was scored silent. The alternative was to
keep aligning to the printed letter and to teach every consumer which spelling each reading came from.

## Options considered

1. **Keep the printed alignment and record each reading's spelling.** Rejected. It adds a field to the
   artefact for every reading, and every consumer has to reconcile two spellings of one word.
2. **Normalise `v` and `j` at every source.** Accepted. The key, the reading's slots and the analysis
   then agree by construction, and nothing downstream can see the input's spelling convention.

## Ruling

Every source is normalised: the builder counts vowel slots on the normalised form, the analyser counts
them the same way, and the measurement does too. A slot that came from a printed `v` or `j` carries
`unknown`, because the source said nothing about a vowel there; which slots are nuclei is the
division's decision, not the spelling's.

## Consequences

- `form_lengths` and `lewis_short_lengths` emit a slot for a printed `v` or `j`, marked `unk`.
- `evaluate.count_vowels` and `_vowels_in` fold `v` and `j` before counting, and the measurement's
  ordinal arithmetic follows the normalised form.
- `quantity` no longer consults `Letter.source`: the division's `roles` say which letters are nuclei.
- The held-out denominator grew by 715 vowels when the v/j slots were counted, and the accuracy fell
  from 98.2630% to 97.8468% as glide-and-vowel syllables stopped being excluded as diphthongs.
- No lattice changes: the syllabifier already enumerated over the normalised string, and 58,505
  sampled words gave identical lattices under both spellings.
