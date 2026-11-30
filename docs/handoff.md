# Handoff — state at the end of 2026-11-30

Written for the next session, which starts without the conversation that produced this. Facts only;
the reasoning lives in `docs/plan.md`, the design notes and the ADRs.

## Where things stand

- **M0 complete**, gate met: domain model, hypotactic reader, artefact builder with manifest, label
  inventory, CLI, CI. Counts reconcile with the source (2,722 poems, 181,821 lines, 1,178,345 words,
  2,685,176 syllables).
- **M1 complete and signed off 2026-11-30**: `text.py`,
  `orthography.py`, `syllabify.py`, `mine.py`, `evaluate.py`, four TOML knowledge files, four CLI
  commands. 136 tests, coverage 94.46% against a 90% floor, four gates green locally on 3.14; CI
  runs 3.11–3.14.
- **Greek is read**, as of 2026-11-30 (ADR 0002): transliterated letter for letter through
  `knowledge/orthography/greek.toml`, with `ph`, `th` and `ch` recorded as single consonants. All 132
  Greek words in the corpus are measured, at 100% coverage and 87.8788% top-1.
- **M2 under way**, against [`docs/design/m2-quantity.md`](design/m2-quantity.md), approved
  2026-11-30: `quantity.py` (length, weight and the evidence that licenses them),
  `knowledge/quantity/position.toml` (Allen's classes and position rules), `corpus/lexicon.py` (the
  artefact builder) and `evaluate.measure_quantity` (the gate measurement), with `build-lexicon` and
  `quantity-coverage` on the CLI, and the Lewis & Short parser, which fills gaps where Wiktionary is
  silent (ADR 0004; rank per ADR 0005). **Not built yet:** the morphology that derives a regular form
  from a lexicon entry, and the wiring of weightings into the lattice, which belongs to M3.
- **Not started:** M3 (meters and decoder).

## Numbers the next session should not have to recompute

Measured 2026-11-30 against the artefact whose `gold.jsonl` digests to `5b443da823ef4bb7`:

| run | words | coverage | count available | count cheapest | top-1 |
|---|---|---|---|---|---|
| classical, committed rules | 1,177,751 | 99.9471% | 99.9767% | 89.5885% | 86.8040% |
| medievalised | 1,088,263 | 99.9457% | 99.9910% | 88.9369% | 80.5787% |
| held-out works, rules mined from training | 120,667 | 99.9354% | 99.9702% | 89.5962% | 86.7495% |
| the training half those rules came from | 1,057,084 | 99.9473% | 99.9775% | 89.5876% | 86.8101% |

Greek, inside those rows: 132 words in the classical run (100% coverage, 87.8788% top-1), 6 in the
held-out works (100%, 83.3333%), 126 in the training half. Latin alone is 1,177,619 words at
99.9471% coverage and 86.8039% top-1.

Strata from the classical run: 8 words with no letters, 20 with no nucleus, 1 with an empty syllable,
116 lines outside the headline sample, and 69 words whose lattice was cut at the 64-division bound and
measured against what survived (three of them misses). No word is set aside for being Greek any
longer.

## The M2 figures

Measured 2026-11-30 with the lexicon built from the Wiktionary index (75,001 keys, 178,783 readings,
35.5 MB, digest `f78ce4d5f3cd415db1dce308f0a01fc1464fe4c7e0ca270f5be8dd67e77c3653`):

| run | tokens hit | types hit | determinable vowels | accuracy | divided |
|---|---|---|---|---|---|
| whole corpus | 94.8906% | 75.5704% | 1,308,606 | 92.1650% | 15.6031% |
| held-out works | 94.8230% | 84.8312% | 132,848 | 92.1889% | 15.4642% |

Accuracy is over the vowels the lexicon speaks for; 19.3% of determinable vowels have no reading at
all. Macron ablation changes nothing, because the lexicon never reads the text's macra.

## How to reproduce

```
autoscanner build-gold --source ~/code/syntax-danger-paper/hypotactic_data_6_17_2025 --out /tmp/autoscan-gold2
autoscanner coverage --artefact /tmp/autoscan-gold2
autoscanner coverage --artefact /tmp/autoscan-gold2 --medieval
autoscanner mine-syllable-rules --artefact /tmp/autoscan-gold2 --out /tmp/rules-training.toml
autoscanner coverage --artefact /tmp/autoscan-gold2 --split held-out --rules /tmp/rules-training.toml
autoscanner orthography-report --artefact /tmp/autoscan-gold2
```

The full coverage run takes about a minute; mining about thirty seconds. `coverage` prints the
headline, then a `latin:` and a `greek:` line, then the strata.

## Next, in order

1. **Finish M2.** The morphology that derives a regular form from its lemma's paradigm, so that a form
   the index lacks is not silent, and a first hand audit of the attributions.
3. **Wire the weightings into the lattice at M3.** A division and its weight travel together, and the
   decoder rejects a pair whose weight cannot serve a position (M2 note §7).
4. **Greek ranking, if more Greek appears.** A second rules file chosen by script would fix ζ as a
   single consonant and make the vocalic `i` free, which is worth about 12 points of top-1 on a
   stratum that is 0.011% of the corpus. Not worth building on 132 words.

## Traps found the hard way, worth not rediscovering

- **`_boundary_options` order matters**: `doubles`, then `singles`, then `clusters`. Single letters
  are also in the cluster table and a two-letter digraph is also a cluster span, so reversing either
  test silently reverts a ruling.
- **Mining the ambiguous letters**: classify by whether the letter falls inside a syllable's
  *onset*, not by whether it begins one — a glide can sit inside an onset cluster (`tia`). Also
  exclude the `u` of `qu`, or every `qu` counts as vocalic.
- **The onset inventory needs `u` and `i`** even though no word begins with either in this
  spelling, because a glide heads syllables.
- **A Greek letter must be decomposed** before folding: `ἄ` is one precomposed character, and a fold
  table keyed on base letters never sees it. The guard is that a Latin profile has no fold for the
  base, so the same word reduces to nothing through it and to `andra` through the Greek profile.
- **The script is chosen per word**, not per line, and a word with one Greek letter is Greek. The
  Greek profile repeats the Latin `v`/`j` folds for that reason.
- **"Count available" is a lattice property, not an accuracy**: it is bounded below by coverage and
  says almost nothing alone. Report "count cheapest" beside it. 27.0431% of word tokens have more
  than one possible count; 72.9569% have exactly one (measured 2026-11-30).
- **Gold's divisions are partly etymological** (`tam|en`, `sic|ut`, `ab|īre`, `ip|se`), which is why
  the measured cluster table beats maximal onset by seven points. Do not "fix" a cluster entry to
  the phonological reading without checking the count column.
- **The `gn`/`mn` and `x`/`z` decisions are deliberate and opposite** (C9, C10): `gn` follows the
  corpus because it agrees with [ŋn]; `x`/`z` follow the phonetics against the corpus and cost
  about half a point of top-1. Greek ζ is the case where the corpus wins again, and the Greek
  stratum pays for reading it as a double.
- **A lattice cut at the bound is measured, not skipped**: the 64 cheapest divisions are kept and the
  word is counted against them, so gold outside the cut is a miss. Only a lattice with no divisions at
  all is a stratum. A digraph span has three readings instead of two since the `single` table arrived,
  so 69 words reach the bound where 61 did before, and three of them fail by it.
- **The two largest lattices are run-together words**, `abitōceanō,tōtīussertacorōnae` at 16,384
  divisions and `flāgitiafaceretē!haectēadmittere` at 2,048. They reach the bounded stratum rather than
  the `merged_word` note, which does not fire on them; that is a labelling gap, not a bound.
- **A printed `v` or `j` is a consonant when lengths are aligned**, even though both fold to `u` and
  `i` for division. Counting vowels in the folded key gave a lexicon 8 points short on hit rate until
  the printed character decided it (`quantity._vowel_positions`, `lexicon.form_lengths`).

## Reference material

- `books/vox-latina-allen-2004.pdf` — gitignored, never committed. Extracted with `pypdf`; the text
  layer is usable. Syllable division is ch. 6, pp. 89–90; `gn` is pp. 23ff. and 71–73; `x`/`z` p. 45;
  vowel junction ch. 4, pp. 78ff.; hidden quantity pp. 65–75 (M2 material); the aspirated digraphs
  `ph`/`th`/`ch` p. 40; Greek υ borrowed as `u`, p. 42.
- Allen's own caveat on p. 89 — that the rules fix quantity, not the exact point of division — is the
  licence for reporting count separately and keeping alternative boundaries in the lattice. Quote it
  when someone asks why the analyser does not decide.
- The old syllabifier in `~/code/mqdq-parser/mqdq/cltk_hax/` is worth re-reading before M2: it scores
  93.9% exact on the same corpus by reading the printed `i`/`j` and `u`/`v` distinction, which is what
  this project gave up on purpose. Its `PREFIXES` list and its `_legal_onset` false-prefix guard are
  the two ideas worth taking.
