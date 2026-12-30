# 0019 — Weight-reading ties prefer the unmarked nominative

**Status:** accepted · **Date:** 2026-12-30 · **Decided by:** project lead

## Context

Collatinus returns both the nominative/vocative and the ablative marked form of `Diana`
(`Dĭānă` and `Dĭānā`) as equal-cost weight readings. Its analysis order is not stable, so an
equal-cost final-weight tie could be resolved either way: Epodes 5.51 selected the heavy ablative
final `wSS` where gold has the short nominative/vocative final `wSw`.

## Ruling

A Collatinus analysis whose morphology is the nominative singular carries the tag
`nominative+singular`; the reader turns that into `form:nominative-singular` on the weight
reading. The existing nominative preference then moves that reading before an equal-cost reading
that differs only in the final syllable's measure. The unmarked nominative is the tiebreak; no
syntactic case filter is added.

## Consequences

- Epodes 5.51 resolves as `wSw` for `Diana` rather than the equal-cost `wSS`.
- The tiebreak no longer depends on the order in which Collatinus prints its analyses.
