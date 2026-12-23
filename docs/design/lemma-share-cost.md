# A cost for overwhelmingly rare lemma readings

## Purpose

A reading can be lexically attested but overwhelmingly unlikely in the corpus. `mei` as `SS`
comes only from the plant noun `meum`, which has no corpus tokens, while `meus` has thousands.
A small cost keeps such readings available but makes the scanner prefer a supported homograph
when one exists, and raises the whole parse's cost where a fragment is competing.

## Interface

`lemma_shares.LemmaShares.overwhelmingly_rare` compares a reading's lemma against the lemmas of
the same form using whole-corpus lemma totals. The ratio is `RATIO = 100`; a reading whose lemma
has zero tokens or at most one hundredth of the most common competing lemma counts. Four-letter
root totals (`ROOT = 4`) tolerate parse-cache misspellings such as `eripio`/`erieo` and
`absumptus`/`absumpo`; a lemma equal to the form itself is not charged as a competing root.
`lemma_final.LemmaSupportLexicon` adds `LEMMA_SHARE_COST = 3` per such reading, one point below the
four-point unknown-vowel charge.

## Algorithm

For each reading, compute the corpus total of its lemma and of the competing lemmas attested for
the same form, using the first four letters when the exact lemma is not present. Charge the reading
when the best competing root is at least 100 times its total, including the zero-support case. The
charge is added once per reading.

## Measurement

Rescanned all 16 works against the pre-cost baseline: 187 records change cost or final-anceps
marks, with 0 agreement gains, 0 agreement losses and 0 status changes; 95b.1 keeps its fragment
cost 37 while the bad whole parse becomes three points dearer, widening its margin from 19.5 to
22.5.
