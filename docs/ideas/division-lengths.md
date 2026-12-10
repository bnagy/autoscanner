# The corpus's divisions state vowel lengths in their macra, and only the boundaries are read

**Observed:** 2026-12-03, from `artefacts/counts-aeneid/counts.jsonl` and `_recorded_cuts` in
`spike/hexameter.py`.

## The problem

Each entry in the counts and names artefacts keeps the division the corpus uses a form with, and that
division is written with macra: `media` is `me|di|ā`, not `me|di|a`. `_recorded_cuts` folds the
division to its letters and returns the offsets at which the syllables begin, so the boundaries are
evidence and the lengths are thrown away. Two readings that share a division therefore look identical
to the scanner even where the corpus said which vowel was long, and `mediāque` (4.76) is the case that
shows the cost: the corpus holds it at four syllables with the division `me|di|ā|que`, our scan reads
`media` as the proper name *Media*, with long `ē` and `ī` and a short `a`, and so comes out `S S w`
where gold and pedecerto have `w w S`. Both readings divide the same way, so the division price cannot
separate them, and the counts price is satisfied by both at four syllables.

## The evidence

Of the 34,527 rows in `artefacts/counts-aeneid/counts.jsonl`, 23,211 (67.2%) carry a macron
somewhere in the division, so the corpus states a length for two thirds of the forms the artefact
holds. Where a marked length can be compared with the lexicon it usually agrees, and where it does not
the corpus is often the one to trust: `suo` is `su|ō` (202 tokens, share 1.0) against a lexicon that
states the `o` short, which is the ablative of `suus` and long.

A price on two adjacent heavy open short-vowel syllables was measured first and does not reach the
case. Taking every pair of adjacent syllables inside a word with an open first syllable, one plain
consonant between, a single vowel for each nucleus and both vowels stated short, gold has none in the
Aeneid's 8,503 tokens and 68 in the 140,155 of the rest of the corpus, one in two thousand; but priced
at 1, 2, 4, 8, 16, 20 and 40 it moves no line of the Aeneid at all, because no reading in the work has
that shape. The `S S` of 4.76 is a pair of *stated long* vowels, `Mē|dī|a`, and a shape the corpus
uses freely: 19.86% of all open pairs in the corpus and 22.03% in the Aeneid are `SS`. So the pair
price priced the wrong thing, and the difference is a question about which reading the form has, not
about how it divides.

## Options

1. **Read the macra as lengths, at a price, beside the lexicon.** A marked vowel is evidence of the
   length it is marked with, ranked as the corpus's own scansion is ranked elsewhere, so that where
   the lexicon and the division disagree the reading the division states costs less. This would settle
   4.76 directly: `me|di|ā|que` says the third vowel is long, and the name reading, which makes the
   third vowel short, would pay for contradicting it.
2. **Read the macra only where the lexicon is silent.** The narrower change: the division adds nothing
   where the lexicon already speaks, and fills the silence where it does not. It cannot settle 4.76,
   where both readings are in the lexicon, but it needs no price and no ladder.
3. **Read the division as a shape rather than a set of cuts.** The division states both where the
   syllables begin and which nuclei are long; a reading that agrees with it in both is the corpus's
   own, and a reading that agrees only in the cuts is a guess of the same rank as the lexicon's. This
   is the general form of the first option and would want a share per form, as the nuclei and clusters
   tables have.

## What would settle it

A run of the Aeneid with the macra consumed as length evidence at one price, compared against the run
without: the lines that move tell whether the corpus's marked lengths beat the lexicon where the two
disagree, and `suo` at 202 tokens is the largest disagreement to test it on. 4.76 should move from
`S S w` to `w w S`; any line that moves the other way names a form where the lexicon is right and the
division's macron is an artefact of how the corpus was syllabified.

## What done would look like

`_recorded_cuts` gives back lengths as well as cuts, the scanner prices a contradiction of them, 4.76
scans `w w S` as gold and pedecerto do, and the record of that line names the evidence it followed:
`division:mediaque`.
