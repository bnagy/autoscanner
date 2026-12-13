# Inferring a line shape from a corpus's own weights

**Status:** draft for sign-off · **Date:** 2026-12-12

## 1. What it is for

A meter can be stated from a handbook, and this project states the hexameter and the iambic strophe
that way. It can also be inferred from what a corpus actually scanned, which is the check on the
handbook and the only way to describe a meter nobody has written down yet. This module infers a
shape from a set of scanned lines and reports where the lines depart from it, so that a meter is a
claim about a corpus with its exceptions counted rather than an assertion.

It knows no meter. Nothing here names the hexameter, the iambic strophe or their symbols beyond the
four a description of a position needs.

## 2. Interface

The input is a sequence of `model.Line`, which is what the gold reader returns, so a caller selects
the lines it cares about — a work, a meter label, one line of a strophe — and hands them over.

- `weights_of(line) -> tuple[str, ...] | None` reads a line as one `S` or `w` per syllable, dropping
  elided syllables, and returns None when a syllable has no recorded weight, since an unknown weight
  cannot be placed.
- `word_ends(line) -> tuple[int, ...]` gives the syllable offsets at which the line's words end, the
  line's own end excluded.
- `study(lines) -> Shape | None` infers the shape: the number of positions, the symbol at each, the
  grouping of every line, and the loss.
- `Shape` carries what a renderer needs: `pattern`, `groupings`, `ends`, `loss`, `trials`, and the
  methods `shares`, `realisations`, `heavy_share`, `resolution_share`, `caesurae`, `customary`.
- The pieces are public too, for a caller that wants its own search: `groupings`, `misfits`,
  `best_grouping`, `symbol_for`, `pattern_for`, `infer`.

## 3. The symbols and what they accept

Four symbols, one per position:

| symbol | accepts |
|---|---|
| `S` | one heavy syllable |
| `w` | one light syllable |
| `R` | one heavy syllable, or two light ones filling the position |
| `x` | one heavy or one light syllable, never two |

A position is filled by one syllable or by two adjacent light ones, and nothing else; a heavy
syllable is never half of a resolved position. That is the only assumption the inference makes about
the language, and it is the definition of a resolution rather than a claim about a meter.

## 4. Algorithm

The number of positions is inferred, not assumed. No line has fewer syllables than positions, so the
shortest line is the largest candidate, and smaller numbers are tried with it. A candidate is
rejected when some line cannot be grouped into that many positions.

For a given number of positions the inference alternates. Every line is grouped in each way the
definition above allows; the grouping that fits the current pattern best is taken; the pattern is
re-chosen from the groupings, each position taking the symbol with the fewest misfits and the
narrowest symbol among those that tie; and the pair of steps repeats until the pattern stops moving.
The first pattern is inferred from the lines with no excess syllable, which have exactly one
grouping, so nothing about the verse's alternation enters. The candidate with the least loss wins and
the larger number of positions wins a tie.

A caesura is not part of the pattern. It is counted afterwards, over the group placed on the
positions: a word end that falls exactly on a position boundary is a break there, and one that falls
inside a resolved position is not. `CUSTOMARY` is the share above which a break is called customary.

## 5. Invariants

- The inference is pure: the same lines in the same order give the same shape.
- Every loss is countable: it is the number of line-positions whose realisation the pattern's symbol
  does not accept.
- The narrowest tie-break makes the pattern canonical: a position the lines never vary cannot come
  out as an anceps.
- A line that cannot fill the candidate number of positions rejects that candidate rather than being
  dropped.

## 6. Failure modes

A shape with no lines, or none whose weights are known, returns None rather than an empty pattern. A
line whose syllables include an unknown weight is left out of the inference, and `Shape.lines` says
how many were used. A caesura share is over the lines used, not over every line handed over.

## 7. Test plan

- the four symbols accept and refuse what the table says, and a tie goes to the narrowest;
- `groupings` finds every way to fill a position count and refuses impossible ones;
- `study` recovers a planted pattern from synthetic lines, with the planted exceptions counted;
- the number of positions is chosen by loss, and a candidate a line cannot fill is skipped;
- a caesura is counted only where a word end falls on a position boundary;
- `weights_of` drops elided syllables and refuses a line with an unknown weight;
- the inference is pure.
