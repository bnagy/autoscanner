# Handoff — state at the end of 2026-11-29

Written for the next session, which starts without the conversation that produced this. Facts only;
the reasoning lives in `docs/plan.md`, the design notes and the ADRs.

## Where things stand

- **M0 complete**, gate met: domain model, hypotactic reader, artefact builder with manifest, label
  inventory, CLI, CI. Counts reconcile with the source (2,722 poems, 181,821 lines, 1,178,345 words,
  2,685,176 syllables).
- **M1 substantially built and its gate met**, though not yet signed off (see below): `text.py`,
  `orthography.py`, `syllabify.py`, `mine.py`, `evaluate.py`, three TOML knowledge files, four CLI
  commands. 105 tests, coverage 91.45% against a 90% floor, four gates green on 3.11–3.14.
- **Not started:** M2 (quantity), M3 (meters and decoder). Greek is designed but unbuilt.

## Numbers the next session should not have to recompute

Measured 2026-11-29 against the artefact whose `gold.jsonl` digests to `5b443da823ef4bb7`:

| run | words | coverage | count available | count cheapest | top-1 |
|---|---|---|---|---|---|
| classical, committed rules | 1,177,558 | 99.9473% | 99.9767% | 89.5906% | 86.8068% |
| medievalised | 1,087,773 | 99.9469% | 99.9910% | 88.9529% | 80.6037% |
| held-out works, rules mined from training | 120,656 | 99.9354% | 99.9702% | 89.5969% | 86.7508% |
| the training half those rules came from | 1,056,902 | 99.9476% | 99.9775% | 89.5899% | 86.8132% |

Strata from the classical run: 8 words with no letters, 131 with Greek script, 20 with no nucleus,
61 lattices at the bound, 2 with an empty syllable, 116 lines outside the headline sample.

## How to reproduce

```
autoscanner build-gold --source ~/code/syntax-danger-paper/hypotactic_data_6_17_2025 --out /tmp/autoscan-gold2
autoscanner coverage --artefact /tmp/autoscan-gold2
autoscanner coverage --artefact /tmp/autoscan-gold2 --medieval
autoscanner mine-syllable-rules --artefact /tmp/autoscan-gold2 --out /tmp/rules-training.toml
autoscanner coverage --artefact /tmp/autoscan-gold2 --split held-out --rules /tmp/rules-training.toml
autoscanner orthography-report --artefact /tmp/autoscan-gold2
```

The full coverage run takes about fifty seconds; mining about thirty.

## Next, in order

1. **Greek.** A `greek.toml` profile with transliteration folds (α→a … ω→o, breathings and accents
   dropped by NFD), Greek nuclei (αι, ει, οι, υι, αυ, ευ, ου), and a Greek onset inventory; a
   per-word script choice, since a line mixes scripts; its own stratum in the report. 132 words in
   60 lines across 34 poems, all with gold divisions, mostly Plautus and Martial. Expect around 95%
   rather than 99.9%: gold divides Greek at morpheme boundaries (`προσ|ωπον`, `ἐξ|απατῶν`), so the
   residual needs prefix knowledge. `non_latin_script` is already emitted as its own note.
2. **M1 sign-off**, then M2.
3. **M2 quantity.** Canonical phonological keys, lexicon mined from gold, morphology, positional
   rules. The transfer split starts to matter much more here: a lexicon mined from the test works
   would inflate the figures, and `mine.py` is the pattern for keeping that honest.

## Traps found the hard way, worth not rediscovering

- **`_boundary_options` order matters**: `doubles` is consulted before `clusters`, because single
  letters are also in the cluster table. Reversing that silently reverts the `x`/`z` ruling.
- **Mining the ambiguous letters**: classify by whether the letter falls inside a syllable's
  *onset*, not by whether it begins one — a glide can sit inside an onset cluster (`tia`). Also
  exclude the `u` of `qu`, or every `qu` counts as vocalic.
- **The onset inventory needs `u` and `i`** even though no word begins with either in this
  spelling, because a glide heads syllables.
- **"Count available" is a lattice property, not an accuracy**: it is bounded below by coverage and
  says almost nothing alone. Report "count cheapest" beside it. 27% of word tokens have more than
  one possible count; 73% have exactly one.
- **Gold's divisions are partly etymological** (`tam|en`, `sic|ut`, `ab|īre`, `ip|se`), which is why
  the measured cluster table beats maximal onset by seven points. Do not "fix" a cluster entry to
  the phonological reading without checking the count column.
- **The `gn`/`mn` and `x`/`z` decisions are deliberate and opposite** (C9, C10): `gn` follows the
  corpus because it agrees with [ŋn]; `x`/`z` follow the phonetics against the corpus and cost
  about half a point of top-1.

## Reference material

- `books/vox-latina-allen-2004.pdf` — gitignored, never committed. Extracted with `pypdf`; the text
  layer is usable. Syllable division is ch. 6, pp. 89–90; `gn` is pp. 23ff. and 71–73; `x`/`z` p. 45;
  vowel junction ch. 4, pp. 78ff.; hidden quantity pp. 65–75 (M2 material).
- Allen's own caveat on p. 89 — that the rules fix quantity, not the exact point of division — is the
  licence for reporting count separately and keeping alternative boundaries in the lattice. Quote it
  when someone asks why the analyser does not decide.
- The old syllabifier in `~/code/mqdq-parser/mqdq/cltk_hax/` is worth re-reading before M2: it scores
  93.9% exact on the same corpus by reading the printed `i`/`j` and `u`/`v` distinction, which is what
  this project gave up on purpose. Its `PREFIXES` list and its `_legal_onset` false-prefix guard are
  the two ideas worth taking.
