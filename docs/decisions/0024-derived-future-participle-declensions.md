# 0024 — Derive missing future-participle declensions in the lexicon builder

**Status:** accepted · **Date:** 2027-01-01 · **Decided by:** project lead

## Context

Sermones 1.4.44 scans `sonaturum` as `SwwS` at cost 20, while gold has the future participle
`sonātūrum` as `wSSS`. The Wiktionary index has `sonātūrus` (`sonaturus`, lemma `sono`, source
`conjugation`), but only that nominative form and its compound infinitive; its declined forms were
not present because Wiktionary has no page or declension table for them. Collatinus recognises
future participles generally but generates `sonitūrus` from the other supine stem, not the
`sonātūrus` form this line needs.

The gap is not unique to `sono`. The index has 5,302 active future-participle bases in `-urus`
under 5,134 lemmas; 991 bases (972 lemmas) lack a corresponding `-urum` key. Of the 153 lemmas with
more than one future-participle stem, 103 bases (84 lemmas) lack declined forms, and 79 of those
(73 lemmas, including `sono`) have a sibling stem such as `soniturus` with a full declension.

## Options considered

1. **Build a full inflection engine from principal parts.** Rejected. Wiktionary already supplies
   almost every paradigm, Collatinus's generator does not expose the alternative `sonātūrus` stem,
   and reproducing Latin conjugation and declension would add a large module for one regular gap.
2. **Add `sonaturum` by hand to the lexicon.** Rejected. It fixes one line without addressing the
   same missing-declension class that affects 991 bases.
3. **Derive only missing regular declension forms from attested active future participles.**
   Accepted. The attested `-ūrus` form supplies the stem and its vowel lengths, and the regular
   first/second-declension endings fill only keys absent from the index.

## Ruling

`build_lexicon` derives missing declined keys for rows with source `conjugation`, tags containing
`active+future+participle`, a normalized key ending `-urus`, and a matching marked form whose final
`-us` is short. The stem is the key without `-us`; the generated endings and vowel lengths follow
Wiktionary's `amātūrus` table, including the long ablative feminine `-ā`, short nominative feminine
`-a`, and the `-ae`, `-ārum`, `-ōrum`, `-īs` and `-ōs` endings. Existing keys are never replaced,
and a word merely ending in `-urus` is not treated as a participle. Derived readings carry source
`wiktionary` and evidence naming the attested participle they came from.

## Consequences

- The rebuilt lexicon has 1,074,864 keys and 1,283,838 readings, up from 1,063,084 and 1,274,570;
  `sonaturum` gets `sonaturus`/verb readings of `short, long, long, short` with the neuter and
  masculine accusative tags, and `sonatura` carries both the short and long feminine readings.
- The full 19-work rescan gains Sermones 1.4.44 (`sonaturum` `wSSS`, cost 0) and Catullus scazon
  22.19 (`aliqua` `wwS`), with no losses. Against the original pre-orthography baseline the corpus
  stands at 23,748 raw and 23,739 objective (from 23,749 and 23,740), with seven documented losses
  from ADR 0023.
- `tests/test_lexicon.py` checks a synthetic participle index and that a non-participle `-urus`
  noun is not derived; `tests/test_corpus_regression.py` holds `sonaturum` to `so|na|tu|rum`/`wSSS`.
