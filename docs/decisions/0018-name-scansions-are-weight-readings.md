# 0018 — Name scansions are weight readings and only names are mined

**Status:** accepted · **Date:** 2026-12-30 · **Decided by:** project lead

## Context

The name-scansion artefact was mined from gold for every form of five syllables or more, whether or
not the form was a name. That rule admitted lowercase common words such as `heiulatio` and, because
`Scansion.readings` converted the corpus's syllable weights into vowel lengths, a light two-vowel
syllable such as gold's `he|ju|la|ti|o` became two short vowels in one joined nucleus. The reader
then weighed `iu` heavy by its two-vowel nucleus, turning gold's `SwSwS` into `SSSw`.

## Ruling

Name scansions are `WeightReading` records: each variant states the corpus's syllable weights and
its division cuts, leaves the last syllable unknown for the line to settle, and never states vowel
lengths. The miner records only forms the syntax cache identifies as names and that occur
capitalised in the text; length alone does not make a form a name. The reader applies a scansion to
a capitalised form only, and a host carrying an enclitic receives its scansion's weights for the
host with the clitic's syllables left open.

## Consequences

- `Scansion.readings` and `_NameScansion` are removed; `Scansion.weight_readings` feeds the same
  weight-reading path as Collatinus.
- `artefacts/names-aeneid` drops from 18,569 to 11,987 forms, and `heiulatio` is no longer in it.
- Epodes 10.17 now agrees with gold on `hejulatio` without a common word being given a name scansion.
