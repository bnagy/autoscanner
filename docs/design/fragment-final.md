# Fragment final syllables and unsupported weights

## Purpose

A fragment is a line that stops before the meter template is filled. The old fragment path tried a
line placed whole and an open-ended placement that trimmed the last syllable, leaving it outside
the template. That trim let an ordinary full line become cheap by discarding an inconvenient final
syllable. The replacement keeps every fragment a proper prefix of a template: a final syllable is
placed as heavy when it could be heavy by position or when another lexical reading of the word
states a heavy final.

## Interface

`decoder._heavy_final_options` adds a heavy-final variant to the last word's options; a coda
consonant licenses the positional reading, and a non-unknown reading with a heavy final licenses
the lexical reading. `decoder._fragment` solves only those proper-prefix placements.
`prices.FRAGMENT_COST` is charged when a fragment replaces a whole verse that chose a completely
unsupported internal weight, as `decoder._unsupported` identifies it.

## Invariants

A fragment must not put a final syllable outside the template. A final syllable made heavy by
position must have a coda consonant; a lexical heavy reading must come from a reading other than a
generic unknown fallback. A whole verse is challenged only when a chosen generic unknown reading
changes an internal syllable where a lexical reading of the same word exists; a final-syllable
difference alone does not trigger the check. The fragment charge is 19, measured against the 16
current works so that Catullus 95b.1 and Aeneid 9.721 are recovered without agreement loss.

## Algorithm

For each complete word option, copy it with its final weight made heavy when the option has a coda
or another non-unknown option for that word has a heavy final. Solve the augmented options against
the template's proper-prefix cost. When a whole verse is found, keep the existing stretched-verse
comparison and add the unsupported-weight comparison: a fragment is taken only when its cost plus
`FRAGMENT_COST` is strictly less than the whole verse's cost.

## Failure modes

A final syllable that cannot be heavy and has no lexical heavy reading cannot make a fragment. A
line that was previously rescued only by trimming may become unscannable; the current corpus's
only such case is Satires 4.59, which was already a gold disagreement. The unsupported trigger is
deliberately narrow so a final-only unknown reading, as in `tetigit`, does not trigger it.

## Test plan

Unit tests cover coda promotion (`audierit!`), lexical heavy-final promotion (`Troja`), rejection of
an unknown-only heavy option, the internal unsupported-weight trigger, and the final-only
non-trigger. The full rescan of all 16 works checks the fragment set, the two recovered lines and
the absence of gold agreement regressions.
