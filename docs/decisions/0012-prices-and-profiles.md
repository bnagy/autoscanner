# 0012 — Prices have names, profiles give them amounts, and a line is graded

**Status:** accepted · **Date:** 2026-12-08 · **Decided by:** project lead

## Context

The decoder charges for readings it would rather not see, and every amount was found by a ladder run
one at a time against the Aeneid. The amounts lived as constants in three modules, which made them
hard to compare and impossible to vary as a set. Three facts forced a structure on them.

A poet's practice is not the corpus's: 97.47% of Ovid's pentameters end in a disyllable against
92.82% of the corpus's, so a price fitted on one work is a claim about that poet. Some properties are
common enough that charging them would be wrong: 7.09% of Aeneid hexameters have no dactyl in their
first four feet, and a price there would make the decoder invent dactyls to avoid a construction the
poet chose. And a line can be a structure rather than a failure: 57 lines of the Aeneid are fragments,
and calling them unscannable loses the only thing they say.

## Options considered

1. **State each preference as a rule.** Rejected. Eight gold pentameters close their second half with
   a spondee and eleven lack the hemistich break; a rule would report those as unscannable rather
   than as choices the poet made.
2. **Price every property alike.** Rejected. A spondaic line is ordinary, and a price on it would
   distort the analysis of every seventh line.
3. **Name the price, give the amounts to a profile, mark what should never be charged, and grade a
   line on a ladder.** Accepted.

## Ruling

Every amount the decoder charges lives in `src/autoscanner/prices.py` and is **named** where a shape
or a convention uses it (`spondaic`, `loose_close`, `final_word`). A **profile** supplies the amounts:
`knowledge/profile/default.toml` is the corpus-wide vector and the figure every comparable number is
taken at, and an author profile names only the amounts it changes and records which statement of the
defaults it was written against. The run records the profile it used beside the prices it charged.

A convention is one of four kinds: a priced one, a **marker** that is recorded and never charged, one
with a `requires` condition that licenses something the shape cannot state, or one that names the
**rung** it produces. And a line is reported at the highest rung it reaches — `whole`,
`whole:alternative`, `beyond:runs-on`, `fragment`, `beyond:closed`, `nothing` — of which only the last
is a failure.

## Consequences

- The price table is the code's record of what was fitted; the profile is the same numbers as data.
  A name the price table does not hold is a load error, so a typo cannot be an amount that never
  applies.
- Because the consumers read `prices.COUNT_PENALTY` at the point of use, applying a profile reaches
  the decoder, and because the meter is built after the profile is applied, it reaches the template
  too.
- Gate figures are quoted at the default profile. An author profile is reported beside it and never
  becomes the number a gate is measured on, because a work scored at prices fitted on itself cannot be
  compared with any other work.
- A marker is how a spondaic line avoids being charged, and the ladder is how a fragment avoids being
  called a failure. Neither changes what is legal, which stays the shape's business.
