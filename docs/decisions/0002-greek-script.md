# 0002 — Greek script is read by transliteration

**Status:** accepted · **Date:** 2026-11-30 · **Decided by:** project lead

## Context

The corpus quotes Greek inside Latin poems: 132 words in 60 lines across 34 poems, mostly
Plautus and Martial, every one of them with a gold division. M1 as first written declined to
read them. They produced an empty lattice with the note `non_latin_script` and were excluded
from the coverage denominator, which was honest but incomplete: the corpus is not entirely
Latin, and a scanner that returns nothing for a Plautine line with a Greek quotation cannot
scan Plautus.

The obstacle is that the analyser's letters are Latin. Division needs the consonant and vowel
skeleton of a word, and Greek prints that skeleton in another alphabet, with breathings and
accents composed into the vowels. The question is what to do with the 132 words, not with Greek
as a language.

## Options considered

1. **Leave Greek unread.** Rejected. It is the status quo, and it reports a known gap as a
   stratum rather than closing it. The gap is small (0.011% of words) but it is systematic: it
   falls on one author and one genre, not at random.
2. **Require the corpus to supply transliterations.** Rejected. The source is fixed, is not
   ours to edit, and a transliteration supplied by us would be a second annotation with no
   gold to check it against.
3. **Treat Greek letters as unknown consonants.** Rejected. It yields a lattice with no
   nucleus, which is no better than the empty lattice and would misreport the reason.
4. **Transliterate to Latin letters and divide with the same rules.** Accepted.

## Ruling

Greek is transliterated letter for letter and divided with the rules the Latin material uses.
The transliteration is a spelling correspondence, not a phonetic transcription: α is written
`a`, η and ω are written `e` and `o` with their length unrecorded, υ is written `u`, θ φ χ are
written `th` `ph` `ch`. Accents and breathings are combining marks and are dropped by
decomposition; the combining iota is read as the second letter it stands for.

Two consequences follow, and both are in the knowledge base rather than in code:

- **Greek has its own orthographic profile.** Greek αι ει οι ου αυ ευ are one nucleus each,
  with the counts from the corpus behind them, and Latin's reading of the same letter pairs is
  different (`ei` and `eu` split by default in Latin). A word is read through the profile of the
  script it is printed in; a word containing any Greek letter is Greek.
- **A digraph consonant is one consonant.** `ph`, `th` and `ch` are the aspirated plosives of
  Greek, single sounds written with two letters (Allen, p. 40), so they are never divided
  through. The reading that closes the preceding syllable with the whole digraph is kept at
  cost 1, and the reading that splits the digraph is kept for the compound case gold records
  (`post|hāc`).

## Consequences

- Greek words enter the coverage denominator and are reported as their own stratum, beside the
  Latin one, so neither the headline nor the stratum can hide the other.
- Coverage of the Greek material is complete and top-1 is much lower (see
  [`docs/design/m1-orthography-syllabification.md`](../design/m1-orthography-syllabification.md) §14).
  The residual is gold's own practice: it closes Greek syllables morphologically
  (`πρόσ|ωπον`, `ἐξ|απατῶν`) and treats ζ as a single onset, where the Latin rules prefer an open
  syllable and read ζ as a double consonant.
- A Greek word whose text carries Latin letters is read in one pass, since the script is chosen
  for the word rather than for the line.
- One source defect is read as the letter it looks like: a Cyrillic omicron in `πρоπίνειν`. The
  normalisation is marked provisional and counted by the report.
- A script the analyser still cannot read — anything but Greek — keeps the `non_latin_script`
  note and its own stratum.
