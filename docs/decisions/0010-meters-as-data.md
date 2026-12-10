# 0010 — A meter is data, written as a shape over positions

**Status:** accepted · **Date:** 2026-12-08 · **Decided by:** project lead, on the evidence of the
scanning experiments

## Context

The first working scanner held its meter as a list of the 64 weight sequences a hexameter admits,
written in Python. That was the right thing to build first, because it made the claim testable, but
it does not scale: a pentameter, an Alcaic stanza and Seneca's stricter senarius would each have
meant another list, and every preference a meter expresses — this foot is usually a dactyl, this
ending is rare — would have become a constant in a module rather than a statement in a file.

Anceps showed that a meter can be one line of Python, which is the same idea taken seriously. The
corpus asks for more than four meters: 274 labels, of which the meters note defines the hexameter,
the pentameter and their couplet, and leaves the rest to M5. A human has to be able to add one
without writing a scanner, and a designer has to be able to ask what a definition claims.

## Options considered

1. **Keep meters in Python.** Rejected. A new meter would be code, and a preference would be a
   constant whose justification lives in a comment that nothing checks.
2. **A type per level, with feet inside metra inside colons inside lines.** Rejected. The corpus
   distinguishes `ia6` from `ia6g` because Seneca's metron is stricter than Plautus's, so a level is
   a naming convention rather than a type, and a type per level would force a choice about which
   authors share a level.
3. **One expression language over positions and names, with a closed vocabulary for what a shape
   cannot say.** Accepted.

## Ruling

A meter is a **shape**: an expression whose tokens are component names, weight literals `S`, `w` and
`x`, a repeat `name*n`, an alternative marker `|`, a required word end `#`, a forbidden one `~`, and a
line end `;`. A shape may name another shape, so feet, half-lines, lines and stanzas are the same
machinery at different scales.

Anything the shape cannot say is a **convention**, selected by a name and an occurrence — `foot[3]`,
`syllable[last]`, `word[last]`, `line`, `break[after:half_open]` — with a fixed attribute set and
fixed values. A convention is priced, marked, or licensed by a condition, and the vocabulary is
closed, so a writer composes rather than invents.

A price is named where it is used and given its amount by a profile (ADR 0012), never written into a
shape. Every statement in the file carries `source`, and it is the only prose field.

## Consequences

- The meter is `knowledge/meters/latin.toml`; the loader is `spike/shapes.py`, and the note's §3 is
  the specification, including the checks the loader does not yet make.
- Expansion produces the concrete readings and the offset at which each component ends. Reading the
  bounds from the shape rather than recovering them from the weights fixed a defect: 391 Aeneid lines
  whose final syllable is light had been labelled with a sixth foot that does not exist.
- A name that resolves to nothing, a cycle, an unknown price and a selector naming a component the
  shape does not have are all load errors, so a typo cannot survive as a silent no-op.
- The conventions and selectors are specified and not read. Until they are, a shape states only what
  is legal, and the prices it names are the only part of the design that a run is charged.
