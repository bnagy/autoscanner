# 0021 — Price the light Sapphic fourth in Horace's profile

**Status:** accepted · **Date:** 2026-12-30 · **Decided by:** project lead

## Context

Gold has S in every position four of Horace's 615 Sapphic hendecasyllables, while Catullus 11
and 51 have three light fourths in thirty. The shared Sapphic shape left the position `x`, so
our Odes scan chose a light fourth in 14 lines, all disagreements with gold.

## Options considered

1. **A separate Horatian Sapphic shape and stanza structure.** It would duplicate the shape and
   force the poem register to split Horace's Sapphic stanzas from Catullus's. Rejected because the
   difference is one position's weight, not a different stanza.
2. **A Horatian price on the light fourth.** Accepted. The shape offers both fourth positions, with
   the light alternative carrying `sapphic_light_fourth_cost`; the default leaves it free for
   Catullus, and `horace.toml` prices it at 20. The light reading remains available when nothing
   else scans, rather than being structurally forbidden.

## Consequences

- `sapphic_hendecasyllable` has two variants; `horace.toml` charges 20 for the light fourth.
- Re-scanning Odes gives S at position four in 615 of 615 lines and removes all 14 Sapphic
  disagreements, taking the Odes from 40 to 26 unmarked gaps.
- The price and its measurement are recorded in `knowledge/profile/horace.toml` and
  `knowledge/meters/latin.toml`.
