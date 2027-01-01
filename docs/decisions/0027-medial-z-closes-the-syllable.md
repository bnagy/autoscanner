# 0027 — Medial `z` closes the syllable before it

**Status:** accepted · **Date:** 2027-01-01 · **Decided by:** project lead

## Context

Allen (*Vox Latina*, pp. 45–46) states that Latin `z`, adopted for Greek ζ, has the value of a
voiced fricative [z], but that in intervocalic position it always makes position in Latin verse and
is therefore pronounced double; in initial position there is no reason it should make position. The
knowledge base had described `z` as two consonants `dz` and kept a medial `z`-onset division at cost
1 to match gold's division tool, which heads `z` in all 149 medial tokens even though the preceding
syllable is heavy in 148 of them. The quantities miner counted that written onset as one consonant,
recording false long vowels for forms such as `gaza`, `Mezentius`, `Cyzicus`, and `Amazon`.

## Ruling

Medial `z` is treated like `x` for orthographic division and position: it is placed in the leftmost
syllable and is never offered as a medial onset, while word-initial `z` remains a single onset from
the inventory and counts one consonant at a word break. A coda `z` counts two for position.
`knowledge/syllabify/latin.toml` drops the medial onset alternative and corrects the citation;
`mine_quantities.py` excludes syllables before internal `x` or medial `z` from clean length
evidence, while a word-initial `z` does not exclude the syllable before it across a word break.

## Consequences

- The re-mined quantities table drops 57 false `z` slots and restores two word-boundary entries
  lost to the earlier `x` miner across word breaks: 171,275 to 171,220 slots, 1,239,208 to
  1,239,077 clean tokens.
- The full 19-work rescan leaves agreement unchanged at 23,752 raw and 23,742 objective, with no
  losses and no weight changes; 27 words change to a medial-`z` coda division (`mez|en|ti|us`,
  `gaz|ae`, `a|maz|on`) and word-initial `Zacynthos` stays `za|cyn|thos`. The Aeneid lock digest
  updates; the Satires lock is unchanged.
- `tests/test_syllabify.py` holds `gaza`, `Mezentius`, and `Amazon` to medial-`z` coda divisions
  and keeps word-initial `Zacynthus` available; `tests/test_mine_quantities.py` excludes `ga|za`
  from length evidence while keeping `rosa` before `Zacynthus`; `tests/test_corpus_regression.py`
  holds Aeneid 7.648's `Mezentius` to `mez|en|ti|us`.
