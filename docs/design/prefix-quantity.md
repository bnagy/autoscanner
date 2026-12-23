# Prefix quantity for unknown forms

## Purpose

Some inflected forms are missing from the lexicon although their prefix and their remaining stem are
both known. `dēsissem`, the poetic syncopated pluperfect subjunctive of `dēsinō` at Catullus 36.5,
is the case in point: after form-of entries are removed from the lexicon, `sissem` is still a
reading of `sinō`, and `dē-` is a known long prefix. A prefix rule recovers the form without
letting an arbitrary initial `de` make every unknown word long.

## Interface

`spike/prefixes.py` defines `Prefixes`, loaded from `knowledge/quantity/prefixes.toml`, and
`PrefixedLexicon`, a lexicon view around the ordinary lexicon. The table names each prefix's
letters, its vowel lengths, the parts of speech a remainder reading must have, and its source.
The view returns the inner lexicon's readings only; when a key has no direct reading it tries each
prefix and combines the prefix lengths with the readings of the remainder.

## Invariants

A prefix reading never replaces a direct lexicon reading. The remainder must be a reading of the
inner lexicon with one of the prefix's stated parts of speech. A prefix is never tried for the whole
word. The derived reading carries the remainder's lemma and tags, is marked provisional, and costs
`MORPHOLOGY_COST`, so it ranks below a direct dictionary reading. The ordinary phonotactic fallback
still handles every word the rule cannot decompose.

## Algorithm

For a key with no direct readings, prefixes are tried longest first. For each matching prefix, the
remainder is looked up in the inner lexicon. Every reading whose part of speech the prefix permits
produces one reading with the prefix lengths prepended to the remainder's lengths. The composed
reading has source `prefix` and evidence naming both halves.

The first table entry is `dē-` (`long`, verb remainder), supported by 168 heavy and 0 light first
syllables across the 20 attested forms of `dēsinō` in `artefacts/quantities-corpus`, measured
2026-12-20; the same form is the citation for `dēsissem` at Catullus 36.5. `re-` is entered as
short for verb remainders: Wiktionary's `refero`, `reicio` and `relinquo` all state a short first
vowel, and the corpus record is 4,988 light against 128 heavy across re-verb forms. Lexical
exceptions such as `rēfert` remain ordinary direct readings and are never replaced by the prefix
rule.

## Failure modes

A wrong prefix split could make an unrelated word scan as a known verb with a guessed prefix
quantity. The verb-remainder and direct-reading-wins conditions bound this, and the cost keeps the
reading below dictionaries. A missing or malformed table is a load error rather than a silent pass.

## Test plan

Tests cover loading and rejecting a malformed table, deriving `dēsissem` from `de` + `sissem`,
leaving a direct reading untouched, refusing a remainder that is not a verb, and the reader-level
enclitic split for `desissemque` once the prefix reading makes `desissem` a known host.
