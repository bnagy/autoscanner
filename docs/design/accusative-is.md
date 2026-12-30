# Accusative `-īs`

## Purpose

The reader offers a noun `-is` genitive an alternative reading with its final vowel long, the
archaic accusative plural in `-īs`. The lexicon is not changed. The reading exists so that a form
whose dictionary entry lists only the genitive, such as `uocis` (`vox`), can still scan long where a
verse requires it, as at Odes 3.7.22. The gold scan of that line marks the final syllable `S`, and
the Wiktionary entry in `artefacts/lexicon` holds only the genitive reading.

## Interface

`spike/accusative_is.py` defines `AccusativeIsLexicon`, a priced lexicon view around another
lexicon. Its `readings` returns the inner readings and, for each noun reading whose tags name the
genitive singular while `key` ends in `is`, a copy with the final vowel long and the tag
`accusative+plural`. The copy keeps the inner source and pays the view's `charge` in addition to the
inner reading's cost. A form that already has a long-final reading of the same lemma and part of
speech is returned untouched. A negative charge disables the view.

The amount is `prices.ACCUSATIVE_IS_COST`, which `knowledge/profile/default.toml` sets to 1000 and
`knowledge/profile/horace.toml` lowers to 16. `spike/reader.py` passes the current price through
`ReaderSettings.accusative_is_charge` and always inserts the view after the corrections layer and
before the finals layer, so a profile moves the price without changing the lexicon.

## Invariants

- The lexicon's own readings and their order are preserved; the added reading is appended after
  them.
- No reading is added unless the form ends in `is`, the reading is a noun genitive, and its final
  length is not already long.
- The added reading costs the inner reading's cost plus the configured amount.
- The view never changes another part of speech or a reading that already supplies the long-final
  accusative plural.

## Algorithm and failure modes

The view inspects the inner readings for a key ending in `is`. For a qualifying reading it builds
the long-final lengths by replacing the last slot, tags the copy `accusative+plural`, marks it
provisional, and keeps the original evidence with a note naming the archaic ending. If the lexicon
has no reading, or the form is not a noun genitive ending in `is`, the inner tuple is returned
unchanged. The wrapper cannot supply a form absent from the lexicon, and its price is only a
preference: a high price leaves the added reading available to a parse whose other readings fail.

## Test plan

`tests/test_accusative_is.py` covers the charged counterpart for `uocis`, the refusal to duplicate
an existing long-final accusative plural, the restriction to noun genitives ending in `is`, and the
negative-charge switch. `tests/test_profiles.py` checks that the default profile and price constant
agree at 1000 and Horace's profile sets 16.

Measured 2026-12-28 over the 18 scan artefacts: 1,187 candidate lines carry a qualifying form; at
charges 0–8 the view fixes Odes 3.7.22 and breaks three `catullus-glycpher` lines; at 16, 32 and 64
it fixes Odes 3.7.22 with no loss. The corpus-wide profile therefore prices it out of use at 1000
and Horace's profile sets 16, which leaves Odes at 3,062 lines in agreement with gold.
