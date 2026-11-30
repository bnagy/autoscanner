# Handoff — state at the end of 2026-11-30

Written for the next session, which starts without the conversation that produced this. Facts only;
the reasoning lives in `docs/plan.md`, the design notes and the ADRs.

## Where things stand

- **M0 complete**, gate met: domain model, gold reader, artefact builder with manifest, label
  inventory, CLI, CI. Counts reconcile with the source (2,722 poems, 181,821 lines, 1,178,345 words,
  2,685,176 syllables).
- **M1 complete and signed off 2026-11-30.** Orthography, syllabification, mining, coverage, Greek read
  by transliteration (ADR 0002), and the vowel/syllable ruling (ADR 0003). 172 tests at the time of
  sign-off.
- **M2 nearly complete.** Built against [`docs/design/m2-quantity.md`](design/m2-quantity.md):
  `quantity.py` (length, weight, evidence and costs), `knowledge/quantity/position.toml` (Allen's
  classes and position rules), `corpus/lexicon.py` (the artefact builder, with the Wiktionary and
  Lewis & Short parsers), and `evaluate.measure_quantity` with `build-lexicon` and `quantity-coverage`
  on the CLI.
  **Outstanding:** the morphology that derives a regular form from its lemma's paradigm, and the first
  hand audit of attributions.
- **Not started:** M3 (meters and decoder).

## Numbers the next session should not have to recompute

**M1 coverage**, artefact `gold.jsonl` = `5b443da823ef4bb7`: classical 1,177,751 words at 99.9471%,
held-out 120,667 at 99.9354%, Greek 132 words at 100% coverage and 87.8788% top-1. Strata: 8 words with
no letters, 20 with no nucleus, 1 with an empty syllable, 116 lines outside the sample, 69 words with a
lattice cut at the bound (three of them misses).

**M2 quantity**, lexicon artefact `07d798ff502ac04994d8ae00b57de0e0a39532756679550944ea69cf2f543203`
(76,000 keys, 189,858 readings, 41.7 MB):

| run | tokens hit | types hit | determinable | accuracy | divided |
|---|---|---|---|---|---|
| held-out works | 95.1371% | 85.4832% | 126,621 | 96.9293% | 16.0140% |
| whole corpus | 95.1727% | 76.5752% | 1,246,080 | 97.1318% | 16.1691% |

Wiktionary ranks and Lewis & Short fills gaps (ADR 0005). With the dictionary ranked first, accuracy
falls to 96.2958% and division to 12.8929%: the trade is measured in the M2 note §10.

## How to reproduce

```
autoscanner build-gold --source ~/code/syntax-danger-paper/hypotactic_data_6_17_2025 --out /tmp/autoscan-gold2
autoscanner coverage --artefact /tmp/autoscan-gold2
autoscanner coverage --artefact /tmp/autoscan-gold2 --medieval
autoscanner mine-syllable-rules --artefact /tmp/autoscan-gold2 --out /tmp/rules-training.toml
autoscanner coverage --artefact /tmp/autoscan-gold2 --split held-out --rules /tmp/rules-training.toml

# the quantity lexicon: build once, then measure
autoscanner build-lexicon --index ~/.local/share/wikt/index.sqlite \
    --vocabulary /tmp/vocab.txt --lewis-short datasets/perseus-ls/lat.ls.perseus-eng1.xml \
    --out /tmp/autoscan-lexicon-ls
autoscanner quantity-coverage --artefact /tmp/autoscan-gold2 --lexicon /tmp/autoscan-lexicon-ls --split held-out
```

`/tmp/vocab.txt` is the corpus vocabulary, one key per line, produced by folding every word of the
artefact; `/tmp/gk/vocab.py` from the last session did it and is not in the repository. The coverage
run takes about a minute, the lexicon build about four, the measurement about three.

## Next, in order

1. **Finish M2.** The morphology: derive a regular form from its lemma's paradigm so that the 14.5% of
   held-out types the two dictionaries lack are not silent. The Wiktionary index carries the paradigms,
   so this is an ending table and a lookup rather than a new source.
2. **The attribution audit.** Read a sample of weightings and check that each names what actually
   decided it.
3. **Decide what the lexicon is for scanning.** The corpus-restricted artefact is a measurement
   convenience; a text the corpus never contained needs the whole index, either as an artefact built
   without `--vocabulary` (about 700 MB) or, better, as a read-only lookup over the index at scan time.
4. **M3.** Build the lattice by joining each division to its weightings, and write the decoder, where a
   division whose weight cannot serve a position becomes inadmissible (M2 note §7). Reopen the L&S
   ranking there: the meter arbitrates per line, not a corpus metric per vowel.

## Traps found the hard way, worth not rediscovering

- **`_boundary_options` order matters**: `doubles`, then `singles`, then `clusters`.
- **A printed `v` or `j` is a consonant for length alignment**, though both fold to `u` and `i` for
  division. Counting vowels in the folded key cost 8 points of lexicon hit rate until fixed.
- **The corpus's macra are weight marks.** 694,079 of 716,518 are long, 99 short, and 47% of line-final
  syllables carry one. They are evidence of a vowel's length only where the meter cannot have decided
  the weight (Allen p. 64) — never at a line end, never in a closed syllable.
- **Diphthongs are excluded from the measurement**, because a diphthong is long by nature and no
  lexicon needs to say so. Scoring them as lexicon misses was masking 5 points of accuracy.
- **A ranked source settles a disagreement; it does not add to it.** Ranking at word level is too
  coarse: an unmarked vowel in a higher-ranked entry must fall through to the next rank, never mask it.
- **A lattice cut at the bound is measured, not skipped**: the 64 cheapest divisions are kept and the
  word is counted against them, so gold outside the cut is a miss. Only a lattice with no divisions is
  a stratum.
- **Greek must be decomposed** before folding: `ἄ` is one precomposed character, and a fold table keyed
  on base letters never sees it. The script states η and ω long and ε and ο short; α, ι and υ are
  dichronous.
- **Gold's divisions are partly etymological** (`tam|en`, `sic|ut`, `ab|īre`); the measured cluster
  table beats maximal onset by seven points because of it.
- **The `gn`/`mn` and `x`/`z` decisions are deliberate and opposite** (C9, C10).

## Reference material

- `books/vox-latina-allen-2004.pdf` — gitignored. Syllable division ch. 6, pp. 89–90; `gn` pp. 23ff.;
  `x`/`z` p. 45; open and closed syllables p. 64; the lengthening classes pp. 65–74; `h` p. 43; `qu`
  and `gu` pp. 16–17; final `m` p. 30; the aspirated digraphs p. 40; Greek υ as `u` p. 42.
- `datasets/perseus-ls/lat.ls.perseus-eng1.xml` — gitignored, 77 MB, Lewis & Short with macra and
  breves in the headwords (`būcĭna`). Its provenance and licence are in `docs/data.md`.
- `~/.local/share/wikt/index.sqlite` — the Wiktionary index from `~/code/wiktionary-latin`, 2.77M
  forms over 849,856 lemmas, built from the kaikki.org extract.
- The Oxford Latin Dictionary PDF in `books/` **cannot be used**: it has no text layer, and every OCR
  tried (Vision, CATMuS Print, both CLLG models, PP-OCRv6, and the archive.org ABBYY layer) returns
  zero macra. Reading its marks would need a classifier trained on them, which is out of scope for now.
- The old syllabifier in `~/code/mqdq-parser/mqdq/cltk_hax/` reads the printed `i`/`j` and `u`/`v`
  distinction and scores 93.9% exact by doing what this project gave up on purpose; its `PREFIXES`
  list and `_legal_onset` guard are worth reading before the morphology.

## Working rules for the next session

- Four gates before any commit: `ruff check .`, `mypy`, `pydoclint src`, `pytest`.
- Commit and push at the end of every session, with the gates green. One-line messages, twenty-five
  words at most.
- Milestones begin only after the previous gate is signed off; a module begins with its design note.
