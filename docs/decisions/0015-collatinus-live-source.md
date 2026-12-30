# 0015 — Collatinus joins the oracle as a live source at cost 3

**Status:** accepted · **Date:** 2026-12-30 · **Decided by:** project lead

## Context

Collatinus is a GPLv3 Latin lemmatizer and scansion engine whose lexicon generates inflected forms
from lemmas and models. Its lookup of marked forms covers many forms that the Wiktionary extract
does not index, and its vowel accuracy on the determinable gold vowels was higher than the bundled
lexicon's, but feeding it alone into the reader did not improve line agreement. Measured over the
18 scans, Collatinus alone agreed with gold on 23,684 lines against the bundled lexicon's 23,716,
and the losses concentrated in a small number of repeated forms, missing tags and enclitic
suffixes. The measurement was taken on 2026-12-30 with the live adapter and the licensed scansion
in `knowledge/exceptions.toml`.

## Options considered

1. **Replace the bundled lexicon with Collatinus.** Rejected. Collatinus alone loses 32 lines, and
   the defects are in its generated readings and conversion rather than in the forms it covers.
2. **Use Collatinus as a fallback when the bundled lexicon is silent.** Rejected as the primary
   strategy. It agrees on 23,723 lines, seven more than the baseline, but it loses lines where the
   bundled lexicon's form-level evidence is better and does not gain where Collatinus offers a
   reading beside a Wiktionary one.
3. **Export Collatinus to another large lexicon artefact.** Rejected. A generated file repeats
   data that the external tool already owns, goes stale, and distances the integration from the
   GPL tool; the project's data note forbids committing derived material without a licence ruling.
4. **Add live Collatinus readings beside the bundled lexicon at a higher cost.** Accepted. The
   bundled sources keep their ranks and the live source is offered as an extra candidate at cost
   3.

## Ruling

`spike/collatinus_source.py` asks an external `collatinus-lookup` executable for a form over
stdin/stdout JSON lines and returns the marked forms as `Reading` records tagged
`source = "collatinus"`. `spike/reader.py` appends those readings to the bundled lexicon when a run
passes `--collatinus-lookup`; no Collatinus code or data enters this repository, and no generated
Collatinus cache is written.

`quantity.rank_of` places Collatinus at rank 3, behind Wiktionary at 0 and Lewis & Short at 1. A
Collatinus reading therefore costs more than either bundled source where they disagree, while it
can still supply a reading where neither bundled source speaks.

## Consequences

- The default scan is unchanged when `--collatinus-lookup` is omitted; enabling the source requires
  the external GPLv3 fork `bnagy/collatinus` branch `Daemon`, which documents the lookup CLI and
  its macOS build in its README.
- Over the 18 scans on 2026-12-30 the bundled lexicon agrees on 23,716 lines and the lexicon with
  Collatinus at cost 3 agrees on 23,724, a net gain of 8 lines: Epodes +9, Odes +7, Satires +4
  and Ars Poetica +1 against Aeneid −7, Catullus elegy −3, glycpher −1, hexameter −1 and
  priapean −1.
- The lexical order is still expressed only in `quantity.rank_of` (ADR 0009). Adding another
  source is a new rank and a new adapter rather than a consumer change.
