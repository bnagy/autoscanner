# Licensed poetic scansions

**Status:** implemented for the `collatinus-test` branch, 2026-12-30

## 1. Purpose

Some words have a poetic scansion that the ordinary lexicon and rules do not derive, and that
occurs in a verse whose evidence is clear. The project needs a small, human-readable way to state
those readings without replacing the word's ordinary readings and without putting lexical
knowledge into the reader. A `[[licence]]` entry in `knowledge/exceptions.toml` states the form's
licensed syllables and weights, a profile price and the supporting verse or count.

## 2. Interface

`lattice.load_licences(path)` returns the entries from the exceptions file, keyed by the word's
normalised letters. Each `Licence` carries its `syllables`, its `weights` and the lower-case name
of the price key. The loader requires `letters`, `syllables`, `weights`, `price` and `source`,
checks the weights against the syllable count, and rejects unknown price names with `LicenceError`.

`Reader.options` offers each matching licence as an `Option` with `rules=('licence',)` and a cost
read from `prices` at the profile in force. It is offered beside the ordinary readings, not only
when nothing else scans the line, so the search can price the exception against a wrong but
plausible reading. `decoder._licences` names it in the line's `licences` field.

The first entry is `io`, with syllables `["jo"]` and weight `"S"` at `synizesis_cost`. The Catullus
61 refrain has 22 initial `Io` tokens that scan as one heavy syllable before `Hymen`, while the
ordinary interjection `io` is `i|o` `wS` in Aeneid 7.400, Epodes 9.21 and 9.23, Odes 4.49 and
4.50, Sermones 1.7 and Ars Poetica 460.

## 3. Invariants

- Ordinary readings remain available; a licence adds an alternative and never replaces them.
- A licence names a price from the existing price table, so profiles can price the same poetic
  usage differently for different authors.
- The actual preference is decided by the existing decoder cost, not by a special case in code.
- Every entry names its evidence.

## 4. Failure modes

A missing field, an unknown weight, a syllable count that does not match the weights, an unknown
price name or an empty source is a load error. A licence for a form that never occurs is inert.

## 5. Test plan

`tests/test_licences.py` checks that the exceptions file loads the `io` entry, that `Reader`
offers it at the profile price with the correct shape, and that a malformed entry is refused.
The Catullus 61 scan is checked against the gold word weights after the entry was added.
