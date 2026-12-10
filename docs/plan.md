# autoscanner — project plan

**Status:** draft for sign-off, version 0.1.
**Domain authority:** Ben Nagy. **Implementation:** Cline.
**Companion documents:** `questions.md` (live worklist), `docs/design/` (per-module design
notes, written before code), `docs/decisions/` (ADRs, one per settled choice).

## 1. What this project is

A standalone, automatic scansion tool for Latin verse: it takes plain text and returns a
metrical analysis. It is one component of a larger research programme; the other
components are separate repositories.

**In scope**

| Area | Contents |
|---|---|
| Data | the domain model; a reader for the hypotactic JSON gold corpus; the scripts that derive training and evaluation artefacts from it, with hashes |
| Text processing | normalisation; orthographic variant handling; orthography detection; syllabification with alternatives |
| Quantity | mined lexicon keyed on canonical phonological form; morphology-based fallback; handling of input macra |
| Meter | meter definitions for quantitative meters; template mining from the corpus's own labels plus hand-curated core meters |
| Search | the lattice; the decoder; k-best output; diagnostics and traces |
| Interfaces | a Python API and a CLI |
| Review | a local web app for adjudicating scansions, which also produces new test data |
| Evaluation | gold metrics, oracle substitution (error budget), synthetic medievalisation, gold-noise estimation |

**Out of scope**

| Excluded | Where it lives |
|---|---|
| Corpus acquisition, encoding, QA | `bnagy/latinverse`, a separate human-driven project |
| Downloading Musa Medievalis and other medieval corpora | `bnagy/latinverse` |
| Rhyme detection | a separate project, later |
| The stress model and accentual verse | deferred; see §8 |
| Medieval seed-set transcription | deferred until material exists |
| Downstream modelling, stylometry, publication figures | separate projects |

The scanner consumes a directory of verse and a directory of gold data. It does not
fetch, clean or encode corpora.

## 2. Product contract

**Input.** UTF-8 text, one verse per line. Macra may be present or absent. `u`/`v` and
`i`/`j` may be conflated or distinguished. Spelling may be classical or medieval.
Optional per-poem metadata: declared meter, declared date/region.

**Output.** For each verse, a record containing:

- the original text, plus per-word character spans;
- the normalised form (reversible);
- syllables: text, word index, weight, nucleus position, feature flags;
- feet: assignment of syllables to metrical positions;
- meter and the evidence for it;
- the cost of the chosen parse and the k-best alternatives;
- diagnostics: which rules, lexicon entries and licences were used; which words were
  unseen; why the line failed if it did.

Records are JSON, with a versioned schema. The CLI emits JSONL; the API returns typed
objects.

**Failure.** A verse that cannot be analysed is reported as such with diagnostics. It is
never silently scanned as something invalid.

## 3. Architecture

One pass over a lattice, decoded against a meter. Nothing is decided in a pre-pass that
the search might later contradict.

```
text
  -> normalise (reversible, records original spans)
  -> word analyses: orthographic variants x syllabifications x weight candidates
  -> line lattice: word analyses composed across boundaries
  -> decode against meter model (DP, k-best)
  -> analysis: syllables, feet, meter, diagnostics
```

| Module | Responsibility |
|---|---|
| `text` | normalisation, tokenisation, reversible span mapping |
| `orthography` | variant grammar, orthography detection, canonical phonological keys |
| `syllabify` | candidate syllable divisions per word, with legality rules as data |
| `mine` | counting the rules over part of the corpus, for a held-out measurement |
| `quantity` | nucleus weight candidates: lexicon, morphology, positional rules, input macra |
| `phonology` | boundary phenomena: elision, prodelision, synizesis, hiatus |
| `meters` | meter definitions; template mining; label normalisation |
| `lattice` | assembly of word analyses into a line lattice |
| `decode` | DP decoder, k-best, cost accounting |
| `scan` | public API |
| `corpus` | gold reader, artefact builder, manifest |
| `evaluate` | metrics, splits, oracle substitution, medievalisation |
| `app` | review application |
| `cli` | command line |

**Invariants.** Costs are additive. Every syllable maps back to a word span in the
original text. Every non-default decision is attributable to a named rule, lexicon entry
or licence. Equivalent analyses (same syllable count and weights) are collapsed before
decoding, keeping one witness.

**Extension point, not built yet.** A metrical position carries weight constraints only.
Stress constraints join the same position type if accentual verse is ever in scope; no
provision is made for it in v1.

## 4. Data

**Canonical gold** is the 2026 hypotactic JSON export, per author, with `segments`,
`speakers`, per-syllable `length`, `resolution` and `features`. The feature field is noisy:
52 distinct tokens occur, most of them explaining why a syllable carries the weight it does.
Six marks are modelled — synizesis, hiatus, brevis brevians, systole, diastole and correption —
with the remainder preserved verbatim for auditing. `hypermetric` is recorded as a line flag,
since it always marks the line's elided final syllable, and `diaeresis` (94% of whose
occurrences sit on a word-final syllable at a metrical boundary) is treated as a structural
check rather than a syllable feature. The older HTML export is not read.

Volumes, counted from the JSON rather than from the HTML export: 2,722 poems, 181,821 verse
lines, 1,178,345 words and 2,685,176 syllables, with 95,249 resolution marks and 2,596
hiatus, 2,675 synizesis, 4,891 brevis brevians, 229 diastole, 18 systole and 8 correption
marks. All are labelled rather than inferred. The edge cases the reader counts are 131
empty segments, 318 syllables with no recorded weight, 40 hypermetric lines, 75 lines whose
meter is uncertain, and 13 lines carrying a source defect — which together put 116 lines,
0.06% of the corpus, outside the headline metric sample.

**Lexical sources for quantity.** Vowel length is taken from dictionaries rather than from the
corpus's macra, which record weight (ADR 0003). Two lexical sources are used, in this order:

- **Lewis & Short**, in the Perseus encoding of the 1879 *A Latin Dictionary*: 51,596 entries, 71,910
  headwords of which 58,027 carry a mark, and the marks give **both** lengths — a macron long, a breve
  short (`būcĭna`, `ăbȳdos`). 1,593 of the corpus's 24,329 otherwise silent keys are covered directly,
  almost all of them names and compounds. The text is public domain and the encoding is CC-BY-SA.
- **Wiktionary**, through the kaikki.org Latin extract and the inflection index built from it
  (`~/code/wiktionary-latin`): a form-to-readings lookup covering 75,001 of the 99,330 corpus keys.

Where both speak, Wiktionary is preferred: it indexes inflected forms, while Lewis & Short has
lemmas, and its extra answers are right about 69% of the time where Wiktionary is silent (ADR 0005,
superseding the ranking of ADR 0004). The dictionary is therefore a gap-filler. The XML is downloaded
locally and gitignored, like the corpus, and nothing derived from it is committed except the manifest
of the artefact built from it.

**Additional gold**, pending licence confirmation: the pedecerto XML corpus (62,954 lines,
foot and word-boundary annotation). For now the hypotactic JSON is the only corpus in use;
`hypotactic_data_6_17_2025/` is confirmed as the latest export, and nothing else is read.

**Derived artefacts** are built locally and never committed: per-verse JSONL, mined
lexicon, mined meter templates, label inventory, evaluation splits. A committed manifest
records artefact name, schema version, source hash, generator commit and counts.

**Licensing of the inputs.** The hypotactic JSON declares CC-BY-SA-4.0 in every author file,
credited to David Chamberlain (hypotactic.com, June 2025); artefacts derived from that corpus
are therefore published under CC-BY-SA-4.0. The pedecerto XML export declares
`<rights><licence>https://creativecommons.org/licenses/by-nc-nd/4.0/legalcode</licence></rights>`
in each file's `<head>`: non-commercial, **no derivatives**, so nothing mined from those
scansions can be published. It lives in `datasets/`, gitignored, for training and evaluation
only. Acquisition, hashes and inventory are in [`docs/data.md`](data.md).

**The current pedecerto export differs from the 2022 copies** bundled in `mqdq-parser`. In
`VERG-aene.xml`: `<head>` gains `<resp>` (Udine, Ca' Foscari, and four named people — use it
for citation) and the `<rights>` block; the line attribute `metre=` is now `meter=` (9,896
lines); and the unscannable sentinel `pattern="corrupt"` is now `pattern="not scanned"` (56
lines). The scansion data itself is otherwise unchanged. A reader must accept both attribute
spellings and both sentinels — `mqdq-parser`'s `line_analyzer` guards on `"corrupt"` and would
now walk straight into those lines instead of refusing them.

**Meter labels need auditing.** The corpus's own labels are inconsistent in case and
naming: `hexameter` (219) vs `Hexameter` (5), `elegy` (1663) vs `Elegy` (2), `scazon` (92)
vs `Scazon` (3), `Iambic Trimeter` alongside `senarii`, plus misspellings (`glycpher`,
`sapadon`) and opaque codes (`asc1`–`asc5`, `iamtetcata`, `2nd_pythiambic`). M0 produces an
inventory with counts and applies only mechanical normalisation (case folding, obvious
spelling equivalences). Mapping a label to a meter definition is deferred to M3 and requires
a ruling by the project lead; unresolvable labels are listed, never guessed.

**Quarantine.** `partial` (74), `incertum`, `wrong` (89), `fixme` (87) lines are loaded and
flagged, excluded from headline metrics, and reported as a separate stratum.

## 5. Evaluation

**Splits.** Two, both pre-registered before tuning:

- *interpolation*: a fixed seeded 10% of lines from each author;
- *transfer*: whole works held out, chosen by a seeded algorithm so that the holdout is about
  a tenth of the corpus by volume and its metrical composition resembles the corpus it comes
  from. Works are atomic — books of one poem are never divided between the halves — and no
  work is withheld if it is the last source of its meter. The selected set is frozen in
  [`splits/transfer.toml`](../splits/transfer.toml): 11 works, 18,316 lines of 181,821
  (10.07%), with hexameter, iambic senarius, pentameter and trochaic septenarius each near
  10% and hendecasyllables over at 19.4% because the works that carry them are few.

**Metrics**, reported per meter, per author and per stratum:

- `line_strict` — agreement with the annotation, read as annotator agreement rather than
  truth: the source is a human scanning, and in comedy a human can be wrong;
- `line_legal_declared_meter` — whether our scansion is legal for the meter the *source*
  gives the line. This is never computed against the meter we chose, because a scanner can
  make any line legal by relabelling it;
- `meter_agreement` — how often our chosen meter equals the declared one, reported so that
  relabelling cannot inflate the legality figure unnoticed;
- `syllable_count_accuracy` — share of words whose gold syllable count the analysis reproduces.
  Always reported beside the word-level figures, because a division that moves a boundary without
  changing the count still scans, so the count and the division measure different things and a
  fall in one is not a fall in the other;
- syllable-weight accuracy, aligned on gold syllable boundaries, and vowel-length accuracy where the
  annotation determines it (ADR 0003);
- elision precision and recall;
- unscannable rate (lines with no legal parse) — always reported, never hidden;
- mean cost margin between the chosen parse and the second-best.

**Metric sample.** The headline figures are computed over lines that can be scanned
correctly by anyone: lines flagged `INCERTUM` or `SOURCE_DEFECT`, and lines containing a
syllable with no recorded weight, are excluded and reported as their own stratum beside every
headline number. Hypermetric lines stay in — they are unusual, not unscannable. On the
current corpus that excludes 116 lines of 181,821, leaving 181,705 in the sample.

Legality is narrower than strict agreement, because it needs a definition to test against.
Lines whose declared meter has none — 2,726 lines over 241 labels, mostly comic composites —
stay in `line_strict` and drop out of `line_legal_declared_meter`, and their number is
reported with every legality figure so that the two headlines are never compared as though
they shared a denominator.

**Equivalence, deferred.** A stricter agreement metric — counting a line as correct when it
differs from the annotation only in ways that are legitimate rather than wrong, such as
placement of resolution or of iambic shortening — is deferred until there is something to
measure it on. The definition has to be precise enough to code, and it is the project lead's
to write. Until then the pair that is always reported is strict agreement and legality under
the declared meter, and the gap between the two is where the deferred decision will land. The
source supplies a seed for it: `orlong`, `orshort` and `orHiatus` mark a syllable where gold
itself declares more than one scansion legal (ADR 0001).

**Baselines.** Three, on the same splits and metrics. Trivial: all-long and all-short.
Rule-based: Anceps run locally on the meters it supports (hexameter, pentameter, elegiacs,
trimeter). Learned: the published per-meter F1 figures of Nolden (2021–22) as the literature
comparator, with a small CRF of our own only if an empirical neural comparison is wanted.
Details and numbers in [`docs/reference/prior-work.md`](../reference/prior-work.md).

**Error budget.** Oracle substitution: re-run evaluation with gold syllabification, then
gold quantity, then gold elision injected in turn, and report the accuracy gain at each
step. This says where errors actually come from, and it is built before tuning begins.

**Gold noise.** Report the fraction of gold lines that fail their own meter template, and
per-word inconsistency (the same form scanned differently in identical contexts). A
stratified hand audit supplies an independent error estimate.

**Medieval robustness**, measurable now without medieval gold:

- *synthetic medievalisation*: gold text with scansion preserved and spelling rewritten
  by the variant grammar (`u`/`v`, `i`/`j`, `ae`→`e`, geminate collapse, `h`
  insertion, `ti`→`ci`, `qu`→`cu`). Same answers, degraded input;
- *macron ablation*: strip all macra from gold and re-measure; then partial macra.

**Validation mode** for unscanned text: report the fraction of lines that parse under the
poem's modal meter, the licences each line needed, and the lines to review. This is a
diagnostic, not a gold metric, and is labelled as such in every output.

## 6. Milestones

Each milestone has a deliverable and an exit gate. No milestone begins before its
predecessor's gate is signed off.

**M0 — data foundation.** Domain model; reader for the 2026 JSON gold; artefact builder
writing per-verse JSONL plus a manifest with source hashes; meter-label inventory;
`quarantine` flags preserved and queryable; CLI skeleton with `build-gold` and
`label-inventory`; project scaffolding (pyproject, ruff, mypy strict, pytest, CI); the
evaluation harness skeleton with the error-budget hook stubbed.
*Gate:* line and syllable counts match the source exactly; every record round-trips
through the model; five hand-checked fixture verses (hexameter, pentameter,
hendecasyllable, iambic senarius with segments and resolution, elegiac couplet); tests,
lint and types green. No scanning code yet.

**M1 — orthography and syllabification.** Variant grammar as KB data; orthography
detection report; syllabifier producing candidate divisions; word-level spans.
*Gate:* the gold analysis is present among the candidates for ≥99.9% of gold words, with the
rules mined from the training half of the transfer split and measured on the held-out works;
top-1 and lattice-size statistics reported; the same coverage re-measured on synthetic
medievalised gold.

**M2 — quantity.** Canonical phonological keys; a lexicon built from Lewis & Short and the Wiktionary
index, with morphology-based derivation and Allen's stated classes of natural quantity; gold read only
where the meter cannot have decided a vowel's weight, and its macra read as weight marks rather than as
vowel length (ADR 0003, ADR 0004).
*Gate:* lexicon hit rate and vowel-length accuracy where length is determinable, on the transfer
split; the ambiguity that survives the positional rules; macron-ablation numbers.

**M3 — meters and decoder.** Meter definitions (mined templates plus hand-curated core);
label mapping applied; DP decoder with k-best; cost accounting including which syllable-count
lever each line used, since a parse that reaches for one on every line is satisfying the template
for the wrong reason. The decoder treats division and weight as one choice, so a division that
leaves a syllable light cannot serve a heavy position (ADR 0003, M2 note §7). The comparison of
lattice representations and scorer schemes (§7) happens here, on real lattice output rather than a
hand-built toy, and its result is part of this milestone's gate.
*Gate:* hexameter and pentameter accuracy against the §5 targets on both splits, with the
error taxonomy attached, and a written comparison report ruled on by the project lead.

**Status at 2026-12-08:** open, and the scanning experiments have not closed it. The branch
`scanning-experiments` carries a scanner that agrees with gold on 99.29% of the Aeneid's 9,896 lines
and 99.10% of Juvenal's 3,878, and with pedecerto on 98.43% and on 99.00% of the Juvenal lines its
text aligns with; it has a decoder over a meter stated as data (ADR 0010), a price vector with
named profiles (ADR 0012), and an error taxonomy that names the kind of each divergence. None of
that counts toward the gate until it is in `src` with tests, and the gate still wants k-best, the
label mapping and the lattice comparison. Experiment lives in `spike/` by design: it is where an
approach is tried and measured, and a milestone counts only what has moved into `src` with tests
and four green gates.

**M4 — review app.** Verse list with the corpus's colour conventions; candidate scansions;
trace view naming the rule, lexicon entry or licence behind each decision; adjudication
(accept, choose alternative, edit a syllable, mark corrupt, set meter) written to JSONL.
*Gate:* a full evaluation run is reviewable end to end, and adjudications are consumed by
the test suite.

**M5 — remaining quantitative meters.** Hendecasyllable, scazon, iambic senarius, then the
lyric strophes, then the comic meters with resolution, iambic shortening, hiatus and
diaeresis licences.
*Gate:* the per-meter accuracy table, with gold-noise estimates beside it.

**M6 — medieval readiness.** Synthetic medievalisation harness in the evaluation suite;
profiles as KB data; validation mode.
*Gate:* robustness numbers under medievalisation and macron ablation, and a validation
report on a real medieval text, reviewed by the project lead.

**M7 — release.** Stable API and JSON schema, CLI documentation, package metadata, v0.1.0,
optional data release with provenance and licence.

## 7. Comparison experiment: lattice representation and scorer (decides B1 and B3)

It runs at the decoder milestone (M3), not before M1, because both designs consume the same
thing from the syllabifier — a set of candidate syllable divisions per word, each with
candidate weights — and differ only in how those analyses are composed and searched. Building
M1 against per-word analyses therefore commits to nothing that a later ruling can waste. The
experiment is bounded and timeboxed so that it cannot expand into two half-built scanners.

**Question.** Does a general weighted FSA over characters (B1b) beat per-word analyses
composed by a boundary automaton (B1a) on accuracy, speed and maintainability — and does
probabilistic smoothing (B3b) beat an explicit floor with hierarchical backoff (B3a)?

**Workload.** Two slices, fixed and seeded: 2,000 hexameter lines (Ovid *Metamorphoses*
and Vergil *Aeneid*) and 1,000 lines of iambic senarius and trochaic septenarius from
Plautus. These two cover the easy regime and the hardest one.

**Held constant** across implementations: the quantity source, the meter definitions, the
enabled phenomena (elision, prodelision, synizesis, resolution, iambic shortening,
hiatus), and the evaluation harness.

**Prerequisites, both throwaway.** Quantity is held near-oracle: the lexicon is mined from
the very lines being evaluated, so the spike isolates representation and scoring rather
than measuring lexicon quality. Meter definitions are three hand-written templates
(hexameter, iambic senarius, trochaic septenarius), not the mined catalogue. Neither
survives the spike; both are replaced in M2 and M3.

**Measured.**

| Dimension | Metric |
|---|---|
| Accuracy | line accuracy, strict and equivalence-aware; syllable-weight accuracy; unscannable rate |
| Search cost | lattice edges per word; decoder states explored per line; lines per second |
| Engineering cost | source lines, test lines, number of defects found during development |
| Extensibility | effort to add one phenomenon (synizesis) and one meter, recorded as a note |

**How the comparison is kept honest.** Same author (me), same harness, same data, same
phenomena; both implementations must pass the same behavioural test suite derived from
the gold fixtures; results published in the report whether or not they favour the
recommendation.

**Deliverable.** `docs/design/spike-report.md`: the numbers, an error analysis per
implementation, and a recommendation. Cost of the spike is thrown away except for the
`Lattice` and `Scorer` interfaces, the shared test suite and the measurement harness,
which are kept either way.

**Decision rule, proposed.** Adopt the representation that wins on equivalence-aware
accuracy; break ties on engineering cost (source plus test lines, defect count), not
speed, unless one is more than 2× slower. Adopt the scorer that wins on accuracy at equal
interpretability; if neither is clearly better, adopt (a) for explainability and revisit.

## 8. Risks and deferred work

| Risk | Mitigation |
|---|---|
| Syllabification, especially Greek loans and synizesis, is the dominant error source | Measure it first (M1), before any quantity modelling; lattice coverage as the gate |
| Gold annotations contain errors and inconsistencies | Quarantine strata, gold-noise estimate, hand audit, error budget to separate our errors from theirs |
| Corpus meter labels are inconsistent | M0 inventory; explicit mapping ruled by the project lead; unmappable labels listed, never guessed |
| Comic meters admit multiple legal scansions, so strict accuracy is not the right target | Equivalence definition (a project-lead ruling) plus the strict number always reported |
| No medieval gold yet | Synthetic medievalisation, macron ablation and validation mode for real texts |
| Licensing of input data | Hypotactic JSON is CC-BY-SA-4.0, so derived artefacts must be SA; pedecerto XML declares CC-BY-NC-ND-4.0 in its `<rights>` element, so nothing mined from those scansions can be published; no scraping without the board's agreement; nothing derived is committed until agreed in writing |

**Deferred.** Stress model and accentual verse (not in scope: no accentual material at
this stage); rhyme detection (separate project); regional and diachronic variation;
manuscript abbreviation marks; meter changes within a poem; prose embedded in verse; data
release decisions. One item to revisit: because the reduced feature set does not model why a
syllable carries its weight, an unusual licence and an annotation slip in comic verse look
identical in the record. If the error budget shows comic lines failing for reasons the schema
cannot express, that distinction has to be recovered.

## 9. Decision register

Rulings taken from `questions.md`, with status. Full answers remain in that file.

| ID | Ruling | Status |
|---|---|---|
| A1 | Read the 2026 JSON only; the HTML export is not read | settled |
| A2 | No reconciliation: the newer JSON is canonical | settled (work deleted) |
| A3 | Load flagged lines, exclude from headline metrics, report separately | provisional — flags to be investigated |
| A4 | Word-level spans only; per-character offsets deferred | settled |
| A5 | Repo holds code, scripts and a manifest of hashes; artefacts built locally | settled |
| A6 | Non-commercial project; pedecerto licence being sought; Musa Medievalis sought for `latinverse` | provisional |
| B1 | Decided by the Mσ spike, not now | open — §7 |
| B2 | Collapsing equivalent analyses: implement behind a switch, decide on spike evidence | open |
| B3 | Decided by the Mσ spike, not now | open — §7 |
| B4 | Exact k-best output | settled |
| B5 | No performance target; correctness first | settled |
| B6 | M1 emits one lattice per word; boundary phenomena belong to `phonology` and `lattice` | settled |
| C1 | TOML for hand-authored KB; JSON for generated artefacts | settled |
| C2 | KB loader fails on missing citation or weight | settled |
| C3 | Profiles compose by ordered override | settled |
| C4 | Variant rates as KB data, cited where possible, project-lead judgement where not, marked provisional | settled |
| C5 | No stress model in v1 | settled |
| C6 | Quantitative only; meter detection reports fit among quantitative meters | settled (revised) |
| C7 | `orlong`/`orshort`/`orHiatus` record licensed optionality: kept raw, not modelled, reserved for the legality metrics (ADR 0001) | settled |
| C8 | An enclitic is not split from its host; `-que` words are divided as words | settled |
| C9 | `gn` and `mn` head a syllable as one unit, following the corpus and Allen's [ŋn] rather than his first rule; the closing reading stays at cost 1 | settled |
| C10 | `x` and `z` divide as the two consonants they stand for, closing the preceding syllable, with the spelling untouched; the rewrite to `cs`/`dz` is `phonology`'s own stage | settled |
| C11 | Greek is transliterated letter for letter through a profile of its own, and a word is read in the script it is printed in; Greek coverage is reported as its own stratum (ADR 0002) | settled |
| C12 | Vowels are long or short, syllables heavy or light; only certain long vowels are marked, and a syllable heavy by position never carries a macron (ADR 0003) | settled |
| C13 | Lewis & Short (Perseus) is a lexical source for vowel length, filling gaps where Wiktionary is silent; a macron is long, a breve short, and an unmarked vowel unknown (ADR 0004, ranking superseded by 0005) | settled |
| D1 | Both splits (seeded interpolation and author-held-out transfer) | settled; membership pending |
| D2 | Equivalence definition to be written before the metrics module | open |
| D3 | Gold-noise estimate plus stratified hand audit | settled |
| D4 | Synthetic medievalisation and macron ablation; medieval corpora being sought | settled |
| D5 | Medieval seed set deferred until material exists | deferred |
| D6 | Error-budget harness built from the start | settled |
| D7 | Coverage is compared on letters, not character offsets | settled |
| D8 | The M1 rules are mined from the training half and measured on the held-out works, because mined counts cannot measure generalisation otherwise | settled |
| E1 | Python 3.11 floor; dependencies permitted as needed | settled |
| E2 | `argparse` | settled |
| E3 | Flask + Jinja2 | settled |
| E4 | Package and CLI `autoscanner`; local directory renamed to match | settled |
| E5 | MIT for code; CC-BY-4.0 for docs, and for data *except* artefacts derived from the hypotactic corpus, which carry share-alike and must be CC-BY-SA-4.0 | settled |
| E6 | CI: ruff, mypy strict, pytest; scheduled full-corpus run later | settled |
| E7 | ruff broad set, line length 100, mypy strict, docstring lint, coverage floor | settled |
| F1 | Continuous working, review at milestones | settled |
| F2 | ADRs as PRs; exploratory notes stay in `questions.md` until settled, then move to `docs/` | settled |
| F3 | Ad hoc review, mostly at milestones | settled |
| F4 | Ruling → ADR → KB entry, attributed | settled |
| F5 | M0 first | settled |

## 10. Pending before code

Nothing. [`docs/design/m1-orthography-syllabification.md`](design/m1-orthography-syllabification.md)
is approved and its three rulings are taken, so M1 implementation proceeds under the working rules
in `AGENTS.md`: tests and implementation reviewed together, gates green at every push.

M0 is complete and its gate met; the note that specifies it is
[`docs/design/m0-data-foundation.md`](design/m0-data-foundation.md).




