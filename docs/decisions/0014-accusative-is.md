# 0014 — The archaic accusative plural is a priced reading, not a lexicon change

**Status:** accepted · **Date:** 2026-12-28 · **Decided by:** project lead

## Context

The gold scan of Odes 3.7.22 marks `uocis` long, but the Wiktionary entry in the lexicon holds only
the genitive singular reading of `vox`. The ending is the archaic accusative plural `-īs`. The
lexicon is not edited for this case: a lexicon entry would make every `uocis` occurrence long, and
the corpus contains genuine genitives.

## Options considered

1. **Change the lexicon.** Rejected. A form entry would replace the genitive reading for all
   occurrences rather than offering an alternative.
2. **Add an exception reading.** Rejected for the same reason at the record level; `exceptions.toml`
   replaces the form's readings rather than adding beside them.
3. **Offer an alternative reading at a price, set by profile.** Accepted. The reader adds a
   long-final counterpart to a noun `-is` genitive and charges `ACCUSATIVE_IS_COST`; the default
   profile prices it out of use at 1000 and Horace's profile sets 16.

## Ruling

`spike/accusative_is.py` inserts a priced lexicon view between the corrections and finals layers.
It leaves the lexicon untouched and appends a long-final `accusative+plural` reading only where the
lexicon has a noun genitive ending in `is` and no matching long-final reading.

The default price is 1000 and Horace's profile lowers it to 16. Measured 2026-12-28 over the 18
current scans, 1,187 candidate lines: charges 0–8 fix Odes 3.7.22 and break three Catullus
glycpher lines; charges 16, 32 and 64 fix Odes 3.7.22 with no loss. The Horace profile therefore
uses 16, and the corpus-wide vector leaves the reading effectively unavailable to other authors
until a profile says otherwise.
