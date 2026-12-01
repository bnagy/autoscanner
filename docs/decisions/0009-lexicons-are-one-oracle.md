# 0009 — The lexicons are one oracle, and a trace need not name the source

**Status:** accepted · **Date:** 2026-12-01 · **Decided by:** project lead · **Refines:** ADR 0005

## Context

A reading's tag names its lemma and part of speech but not whether it came from the Wiktionary index or
from Lewis & Short, and the attribution audit recorded that as an imprecision: a trace cannot say which
dictionary decided a vowel. 9,820 keys carry readings from both sources, so the ambiguity is not rare.
The ranking between them is settled and is what the cost ladder encodes.

## Options considered

1. **Add the source to the tag.** Rejected. It would name an internal ranking in the product's output,
   and the ranking is a decision of this project rather than a fact about the language.
2. **Treat the two lexicons as one oracle, with the ranking internal.** Accepted. The trace says the
   lemma and the part of speech, which is what a reader can check against a dictionary.

## Ruling

The lexicons are one oracle. A third source, such as a medieval dictionary, joins the same oracle at a
rank of its own, and no consumer learns which one spoke. `Reading.source` stays in the artefact,
because the ranking that settles a disagreement is computed from it.

## Consequences

- `Weighting.rules` carries `lemma:pos` and nothing about the source, and the M2 note's first
  remaining imprecision is closed by this ruling rather than by a change.
- The rank in `quantity.rank_of` remains the only place the order is expressed.
- Adding a source is adding a rank and a builder, not a change to any consumer.
