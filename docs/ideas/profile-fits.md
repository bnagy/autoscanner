# A price vector is a named profile, knowingly fitted on one work, and the difference between two is the object

**Observed:** 2026-12-02. This is a branch project, not a milestone: the whole point is that the
profile is fitted on the work it describes, so it is not a claim about Latin and not a measurement
against held-out lines.

## The problem

The thirteen prices in `spike/hexameter.py` were chosen one at a time, by hand, each ladder run ad hoc
and its result pasted into a docstring. Nothing records the procedure with the number, so a price
cannot be compared with another run's price, and a price found by a one-at-a-time ladder is not
comparable with one found by a joint search even when both are named.

## The proposal

Fit a price vector per work and name it. `knowledge/profile/aeneid.toml` holds the thirteen prices the
Aeneid was fitted at, the sweep that found each, and the grid that was searched; the Ovid profile
holds the same fields. The difference between the two vectors is then the object of study, and it is a
statement about poetic style rather than about the language: the buttons that move are the ones with a
literary story, and the ones that do not move are evidence that they are mechanics rather than style.

Two conditions make the difference readable.

The evidence has to be the same for every work, so both profiles are fitted against the counts and
names artefacts as they stand, mined excluding the Aeneid. An Ovid profile fitted against artefacts
that included the Aeneid would differ partly because of the evidence.

The search space has to be the same, so the grid is part of the profile's definition. A difference
between two vectors found by different procedures is not attributable to the poetry.

## Method

| parameter | interacts with | why |
|---|---|---|
| `CONSONANTAL_U_COST` | `JOIN_COST` | a `u` before a vowel is a consonant or a joined nucleus, and the two prices decide one question |
| `COUNT_PENALTY` | `DIVISION_PENALTY` | both price corpus evidence, and the count plateau moved from forty to twenty when the division price arrived |
| `ELISION_COST` | `HIATUS_COST`, `PRODELISION_COST` | one boundary decision priced three ways |
| `CONSONANTAL_ONSET_COST` | `CONSONANTAL_U_COST` | position against identity |
| `COMPRESSION_COST` | `COUNT_PENALTY` | both are last-resort charges |
| `GEMINATE_COST` | `EE_SPLIT_COST` | both are about doubled vowels |

Search each interactive pair jointly and bisect for the left edge of each plateau rather than for a
peak, because the curves are step functions: the count price gives the same figure at twenty, forty
and eighty. Rank the objective lexicographically on gold — lines agreeing, then word count
differences, then boundary differences — because line agreement is an integer that ties across a
plateau and cannot choose within one. Keep pedecerto in the report as a second opinion and never in
the objective.

The cost is the reason for pairwise rather than a full grid. Thirteen prices at four values is 4^13,
about 67 million runs at 35 seconds each; 78 pairs at four values is about 1,250 runs, an hour on
fourteen cores. The effects being measured are three to eight lines out of 9,896, so the evaluation
set cannot be shrunk to buy speed: a 2,000-line sample moves by 0.05% a line, which is the size of the
signal.

## What an unattended run needs

The run has to survive a night without supervision and be readable in the morning. That means one
process per price point, a directory per work, one record and one manifest per point, and a summary at
the end listing which pairs finished, which did not, and what each plateau's left edge was. A run that
dies at hour six should say so and leave the points it finished usable.

## What done looks like

`knowledge/profile/aeneid.toml` and `knowledge/profile/ovid-metamorphoses.toml`, each carrying its
thirteen prices, the ladder or sweep behind each, and the grid; `spike/scan_aeneid.py --profile` and
the same flag on the Ovid scan; a report that prints the two vectors side by side with the pairs that
moved; and a note under `docs/design/` arguing what the difference means, because a differing price is
only interesting once it is named as a fact about a poet.