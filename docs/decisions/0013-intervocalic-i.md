# 0013 — The intervocalic `i` is an option whose consonantal reading doubles

**Status:** proposed · **Date:** 2026-12-14 · **Decided by:** working session, pending the project
lead's sign-off

## Context

A single consonantal `i` written between vowels stands for a double consonant, so the syllable
before it is heavy: `aio`, `maior`, `peior` and `Troia` stand for `aiio`, `maiior`, `peior` and
`Troiia` (Allen, *Vox Latina*, 2nd edn, 2004, pp. 38-39). The spelling keeps one `i`, so the
syllabifier must derive the weight without rewriting the word. Allen also states the exceptions:
the compounds of *iugum* (`biiugus`, `quadriiugus`) have a single consonantal `i` and a light
syllable before it; the compounds of *iaciō* (`conicio`, `inicio`, `adicio`, `abicio`, `subicio`,
`obicio`, `disicio`, and `eicio` and `reicio` in the same formation) have a heavy first syllable
written with one `i` that stands for consonantal `i` plus vocalic `i` (p. 40); and the `i` of
`Gaius`, `Deianira`, `Achaia` and the working note's `Troius` and `Darius` is a vowel (p. 39
n. 1).

A first implementation forced the written `i` to the consonantal reading in `roles` and added
general exception patterns. It regressed the Aeneid from the 9,819 `line ~ gold` and 80 gold-gap
baseline to 9,363 and 541, and its weight layer still counted a coda `i` as one consonant. The
general patterns also caught words such as `iudicium`, which have the same `ici` spelling as the
*iaciō* compounds and became unscannable. The corpus's own divisions show both readings for some
words, `Troia` being two syllables in 90% of the Aeneid's 134 tokens and three at 1.119, so a
forced choice cannot reproduce both. The `u` of the labiovelar `ngu` is a consonant of the onset,
not a vowel nucleus; the first implementation left it in the nucleus, which made the `i` of
`pinguia` appear to be the intervocalic double and turned a light syllable heavy.

## Options considered

1. **Force every written intervocalic `i` to the consonantal reading.** Rejected. It measured
   9,363 `line ~ gold` and 541 gold gaps against the 9,819 and 80 baseline, lost lines where the
   meter needs the vocalic `i`, and the broad exception patterns made ordinary `ici` words
   unscannable.
2. **State the reading for each word from an exception list.** Rejected. A word list cannot give
   both readings where the corpus and the meter take each in different lines, as `Troia` does, and
   the list would grow with every inflection and name. A stated word fixes only the exceptions
   where the choice is settled, not the general rule.
3. **Keep the written `i` ambiguous and let the lattice offer both readings, with the
   consonantal branch doubled by the cluster and position tables.** Accepted. The lattice already
   prices the choice in `knowledge/syllabify/latin.toml` (`consonantal_cost = 0`,
   `vocalic_cost = 1`, measured 4,096 consonant to 2,181 vowel, 2026-11-29), and the existing
   cluster `i` and a `i_counts_as = 2` position entry make the consonantal branch close the
   syllable before it. The meter chooses between the two readings line by line.

## Ruling

The written `i` between vowels stays `ambiguous` in `roles`. The consonantal resolution is the
cheaper branch, and the syllabifier's `[[cluster]] letters = "i"` entry places the written letter
in the coda at cost 0, while `knowledge/quantity/position.toml` states `i_counts_as = 2` so that a
coda `i` counts as the two consonants of the double and weighs the syllable heavy. The vowel
resolution keeps the established division at cost 1. No new numeric price is introduced: the
exception has no separate amount because a stated word fixes its role, while the *iaciō* closed
prefix stays an option beside the open prefix at cost 1 for the open reading.

The exceptions are stated on the word rather than by general spelling pattern. `biiug-` and
`quadriiug-` take the single consonantal `i`; the *iaciō* stems take the closed prefix, whose
weightings count the unwritten consonantal `i` in the prefix coda (one consonant after a consonant
prefix, two after a vowel prefix); `Gaius`, `Deianira`, `Achaia`, `Troius` and `Darius` take the
vocalic `i`, which joins neither neighbour. The final `i` of `-ēī`, `-āī` and `-iī` is already a
vowel by its word-final position and needs no special role. The `u` of `qu` and of the labiovelar
`ngu` before a vowel is a consonant of the onset, so the `i` of `pinguia` is its own syllable's
vowel and the syllable is light.

The `aurea` synizesis recorded in the handoff as Aeneid 1.698 is a separate phenomenon and is not
part of this ruling. Its two-syllable `au-reā` reading is a grammar quantity together with a join
of the two vowels, not a quantity flip, and the intervocalic-`i` rule neither offers nor prices
it. The corpus's own count for `aurea` is three syllables in 97% of 178 tokens, so the reading
remains rare and is left for the meter's own licence.

Measured on 2026-12-14 with the default price vector over the 9,896 Aeneid lines, the
implementation gives `line ~ gold` 9,839 (99.42%) and 56 gold gaps, against the 9,819 and 80
baseline before the rule. Aeneid 1.733 reads `hujus` as `huj|us` with weights `S S`, matching
gold.

## Consequences

- `knowledge/quantity/position.toml` adds `i_counts_as = 2`, alongside `x_counts_as` and
  `z_counts_as`; `quantity.PositionRules.closing` reads it through the `doubles` table.
- The syllabifier's `single` and `vocalic` roles now reach the weight layer, which treats
  `vocalic` as a vowel and counts the *iaciō* closed boundary's unwritten consonant in the coda.
- The `u` of `ngu` before a vowel is a consonant of the onset, and `_spelt` keeps it as `u`
  (`pin|gui|a`, not `pin|gvi|a`) as it does for `qu`. The consonantal-`u` test and the
  record-spelling test state the `ngu` case.
- The Aeneid corpus lock is not updated here. The two lock entries await a deliberate relock:
  the 1.629 `voluit`/`volvit` is a lemma difference the project lead will mark, and the mark
  sidecar remains the lead's and is empty.
- The scan artefacts and the gap report are regenerated from this run; the review page serves
  the new scan.
