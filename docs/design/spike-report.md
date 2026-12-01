# Spike — where hexameter scanning loses its lines

**Status:** in progress, first measurement 2026-12-01. The harness is `spike/oracle_budget.py`; the
numbers below are from the 2,000 hexameter lines of Ovid's *Metamorphoses* and Vergil's *Aeneid* that
come first in the artefact's order and are in the headline sample.

## What was measured

Each line's weight sequence was built with progressively less oracle, and matched against the
hexameter definition of [`m3-meters.md`](m3-meters.md) (`Sww` or `SS` five times, then `S` and
anceps). Elided syllables are dropped in the gold row and, because nothing yet infers an elision, the
478 lines carrying one are excluded from the other two rows.

| weight sequence built from | lines legal | share |
|---|---|---|
| gold's own divisions, weights and elisions | 2,000 | 100.0000% |
| gold's divisions, the quantity code's weights | 100 | 6.5703% of 1,522 |
| the cheapest division and weighting the lattice offers | 95 | 6.2418% of 1,522 |

## What it says

The template is right: every line in the slice is legal when the analysis is handed gold's own
answer.

The word-level analysis, taken at its cheapest, produces a legal hexameter for one line in fifteen.
The cause is visible in a single word: `nova` is cheapest as `no|ua`, because M1's lattice admits the
`u` as a vowel and M2 then reads `ua` as a diphthong, which is heavy. Gold scans `no|wa`, two lights.
Nothing at the word level prefers one, and the meter is the only thing that can: `no|ua` makes the
line unmetrical and `no|wa` makes it scan.

So the error is not in the lexicon or the syllabifier taken alone; it is that the choice of division
and the choice of length are being made without the line. This is the claim M2's note §7 makes and
this measurement prices: a decoder that searches divisions and weights together is not an
optimisation, it is the thing that makes the analysis usable at all.

## What the harness had to work around

M2 states no weighting for a word's last syllable, because its weight depends on the first consonant of
the following word. The spike therefore stitches the line by hand: it takes each word's cheapest
syllables and recomputes the final one with the next word's onset. That is the boundary the decoder
inherits, and the interface between the lattice and the decoder has to make it explicit rather than
leave each consumer to rediscover it.

## Next

1. The decoder proper: search {division, weighting} per word against the template, with the word-final
   syllable's weight resolved by the following onset. That is the row that matters, and the one that
   says whether the word-level lattice is good enough to scan with.
2. Elision, which this measurement sidesteps and which 31.4% of these lines need.
3. The comparison of §7 of the plan — per-word analyses against a character-level automaton — once
   there is a decoder to compare.
