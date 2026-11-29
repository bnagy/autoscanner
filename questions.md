# autoscanner — open questions

Working document for the design of `bnagy/autoscanner`. Answer inline under each
`**Answer:**`. IDs are stable — quote them in commits, ADRs and rule-KB entries.

Rules for this document:

- One decision per item. If an item needs splitting, split it and say so.
- An unanswered item blocks only the module that depends on it, not the whole plan.
- "Your recommendation" is a complete answer.
- If a question is wrong, delete it and say why. A padded answer is worse than no answer.

## Settled — recorded so we don't revisit them

| # | Decision |
|---|---|
| S1 | Design note → tests → code; each stage reviewed and signed off by you before the next begins. |
| S2 | Public repository from day one. Code at `bnagy/autoscanner`, corpus files at `bnagy/latinverse`. |
| S3 | Product target: unscanned medieval Latin verse, plain text, one verse per line, with or without macra, with or without u/v and i/j normalisation, variable spelling. |
| S4 | Classical and comic corpora are training and regression data, not the product target. |
| S5 | No LLM in the pipeline: rules, tables mined from gold, small discriminative models trained on gold only. |
| S6 | Accuracy target is "very high 90s". Plautus and Terence are the hardest case. Strict agreement with annotator choices is not required for comic meters. |
| S7 | You are the metrical expert and final authority on philological questions. |
| S8 | The corpus repo is a separate, human-driven project; verse will arrive one line at a time. `check-corpus` is deferred until its schema exists. |

## Rulings after discussion (2026-11-29)

These refine or supersede the inline answers below; where they conflict, these win. The
full plan, scope boundary and milestone gates are in `docs/plan.md`.

| ID | Ruling |
|---|---|
| A1, A2 | Read the 2026 JSON only. No reconciliation step, no HTML reader. |
| A4 | Syllables carry word-level spans only; per-character offsets deferred (option d). |
| B1, B3 | Not decided now. A timeboxed spike compares both lattice representations and both scorer schemes; scope and metrics in `docs/plan.md` §7. |
| B2 | Collapsing equivalent analyses goes in behind a switch; the spike reports analysis counts and decides. |
| C5, C6 | No accentual verse at this stage: scanned classical models are the source of truth. Quantitative meters only, so no stress model and no basis detection in v1. |
| D1 | Transfer-split membership is ruled by Ben before the split file is frozen. |
| D2 | The equivalence definition is written before the metrics module is designed. |
| Scope | This repository is the scanner only. Corpus acquisition, encoding and QA live in `bnagy/latinverse`; rhyme detection, the stress model and downstream modelling are separate projects. |
| Corpus | Only the hypotactic JSON is used. `hypotactic_data_6_17_2025/` is the latest export and is canonical. |
| Ausonius | Out of scope: it belonged to a separate, focused project. No Ausonius data is read, scored or referenced. |
| Licences (confirmed from the files) | The hypotactic JSON declares CC-BY-SA-4.0 in every author file (D. Chamberlain, hypotactic.com, June 2025), so derived data must be share-alike. The current pedecerto XML export declares CC-BY-NC-ND-4.0 in `<rights><licence>`, so the `mqdq-parser` README was right and mine from those scansions is adapted material that cannot be published. The site footer's "all rights reserved" text is the website's notice, not the data licence, and it forbids automatic capture without the board's agreement. |

---

## A. Corpus and data model

### A1 — Canonical corpus view

**Context.** Two primary representations exist and they disagree: the HTML export
(`hypotactic/corpus/`, 2022–23) and the 2026 JSON re-conversion
(`hypotactic_data_6_17_2025/`). Per-play line counts differ by −5 to +11; the Casina
diff is renumbering plus fragment splitting. Both carry syllable text, weight,
resolution and phenomenon flags; the JSON also carries speakers.

**Options.**
- (a) JSON primary, HTML for cross-checks and anything the JSON drops.
- (b) HTML primary, JSON for the drama structure.
- (c) Read both, reconcile at load time, never call either canonical.

**Recommendation.** (a).

**Answer:**

We should work with JSON only from the latest hypotactic update.

### A2 — Reconciliation method

**Context.** Line numbers can't be used to match the two views because both renumber
(ranges, lettered fragments). Matching on the word sequence per poem is robust but
needs a report so you can adjudicate the real differences.

**Options.**
- (a) Align per poem on word sequence, classify each difference (renumbering,
  split/merge, text change, syllable change), emit one report for adjudication.
- (b) Take one view as truth, ignore the other, document the choice.
- (c) Reconcile by hand in `latinverse` and treat that as the only input.

**Recommendation.** (a) — it is a few hundred lines and it lets a funded project
demonstrate the corpus's integrity rather than assert it.

**Answer:**

We will treat the newer JSON as canonical, so there is no need to reconcile.

### A3 — Quarantine policy

**Context.** The corpus flags suspect lines: `partial` (74), `incertum`, `wrong` (89),
`fixme` (87). Comic files additionally carry lettered fragment numbers.

**Options.**
- (a) Load them, flag them, exclude from headline metrics, report as a separate stratum.
- (b) Exclude entirely at the data layer.
- (c) Include everywhere and correct them as we go.

**Recommendation.** (a). Also: which of these flags do you trust as "not gold" versus
"gold but awkward"? That distinction I cannot make from the data.

**Answer:**

This needs to be investigated more, but a) for now

### A4 — Span mapping

**Context.** The review app should highlight real characters in the source text, and
we need round-tripping for the corpus checker. That requires every syllable edge to
carry offsets into the *original* verse string, not the normalised one.

**Options.**
- (a) Offsets into original text (more bookkeeping in the lattice, usable for review).
- (b) Offsets into the normalised string (simpler, useless for review).

**Recommendation.** (a).

**Answer:**
I don't follow.

### A5 — Where derived data lives

**Context.** Generated artefacts (per-verse JSONL, mined lexicon, mined meter templates,
reconciliation report) are derived from corpora with mixed licensing. Public repo from
day one.

**Options.**
- (a) `autoscanner` holds code, build scripts and hashes only; artefacts are generated
  locally and published as releases/DOIs when we have a licence-clean set.
- (b) Artefacts committed to `bnagy/latinverse`.
- (c) Artefacts committed to `bnagy/autoscanner`.

**Recommendation.** (a). Do you want a machine-readable manifest of artefact versions
(hashes, generator commit, corpus hash) as a committed file? I'd say yes either way.

**Answer:**

a)

### A6 — Which corpora are in scope, and under what licence

**Context.** Candidates: hypotactic classical (140,526 lines), hypotactic drama
(42,634), Ausonius gold (`cento/data/ausonius-gold`, 4,352 lines, 4th c.), the cento gold
file (131 lines), pedecerto XML (`mqdq-parser/mqdq/*.xml`, 62,954 lines, adds foot-level
and word-boundary annotation). The pedecerto files are described in `mqdq-parser`'s
README as CC-BY-NC-ND. **Confirmed from the files themselves:** the current export declares
`<rights><licence>https://creativecommons.org/licenses/by-nc-nd/4.0/legalcode</licence></rights>`
in each `<head>`, so the README is right; the site footer's "all rights reserved" text is the
website's general notice. Separately, the hypotactic JSON declares CC-BY-SA-4.0.

**Options.**
- (a) Use all of them locally for training; publish only code and derived statistics
  that don't redistribute the annotated text.
- (b) Use only the hypotactic-derived material, to keep provenance simple.
- (c) Use all, and treat the final release's licensing as an open problem to resolve later.

**Recommendation.** (a) for now, with the decision revisited before any data release.
Does your funder or institution have a position on NC-ND inputs? I need to know whether
"derived tables" are acceptable output.

**Answer:**

All this work is non-commercial. For now we're going to assume that things from pedecerto will give us a license. We will also need to download everything from the Musa Medievalis project which has much more medieval poetry.

---

## B. Search formalism

### B1 — Lattice representation

**Context.** Two ways to represent the search space for one verse.

**Options.**
- (a) Per-word analysis sets (1–3 analyses per word), composed across word boundaries by
  a boundary automaton that owns elision, prodelision, synizesis and hiatus.
- (b) One general weighted FSA over characters, composed with the meter FSA.

**Recommendation.** (a): each word's alternatives stay enumerable and unit-testable, and
the boundary phenomena — where the philology lives — are explicit. (b) is more elegant
and much harder to explain, test and debug.

**Answer:**

Both, until I compare the performance

### B2 — Merging equivalent analyses

**Context.** Two analyses of a word with identical syllable count and weights are
indistinguishable to the meter.

**Options.**
- (a) Merge them, keep one witness for the trace view.
- (b) Keep both and let the meter's accounting distinguish them.

**Recommendation.** (a) — it shrinks the lattice and is a testable invariant.

**Answer:**

Decide later

### B3 — Scoring, smoothing, backoff

**Context.** Costs must be additive negative log-probabilities. We need a smoothing
scheme that survives review and can be described in a paper.

**Options.**
- (a) Explicit floor plus hierarchical backoff (author → genre/period → corpus).
- (b) Proper probabilistic smoothing (e.g. Witten–Bell) over the same hierarchies.
- (c) Uniform weights from hand-authored rules only, no estimated costs.

**Recommendation.** (a) — predictable, auditable, and honest about being a heuristic.
(b) is defensible if you want the statistics to be the contribution.

**Answer:**
We're going to be doing a lot of modelling later, this project is primarily an input to more interesting things. Again, both and compare the performance later

### B4 — k-best output

**Context.** The review app needs ranked alternatives per line, not just the best path.

**Options.**
- (a) Exact k-best list decoding.
- (b) 1-best only; the app shows the chosen path and diagnostics.

**Recommendation.** (a) — cheap given B1(a), and the alternatives are what you will
adjudicate.

**Answer:**

a)

### B5 — Performance target

**Context.** Needed to decide exact versus pruned search, and to size the app's run files.

**Options.**
- (a) Whole corpus (≈180k lines) in under ten minutes single-core, no pruning.
- (b) Faster is required — say what, and I'll prune.
- (c) No target; correctness first.

**Recommendation.** (a) as a soft target; exact search preferred.

**Answer:**
c)

---

## C. Knowledge base, profiles and philology

### C1 — KB format

**Context.** Orthographic rules, licences, meter templates, variant rates and stress rules
all need to be hand-editable, diffable and ideally citation-bearing.

**Options.**
- (a) TOML via stdlib `tomllib` (no dependency, comments, hand-editable).
- (b) YAML (needs PyYAML; better for large repetitive rule sets).
- (c) JSON (machine output only; poor for hand editing).

**Recommendation.** (a) for hand-authored KB; JSON for generated artefacts.

**Answer:**

Your recommendation

### C2 — KB strictness

**Context.** Every rule entry would carry id, scope, pattern, effect, weight, citation,
source class, added-by, date, examples.

**Options.**
- (a) Loader fails on a missing citation or weight.
- (b) Loader warns.
- (c) Citations optional, recorded in a separate bibliography.

**Recommendation.** (a). It is what stops the KB drifting into folklore, and it makes the
loader a hard gate in CI.

**Answer:**

a)

### C3 — Profile composition

**Context.** Profiles (period, region, author, genre) must combine without surprises.

**Options.**
- (a) Ordered override with explicit precedence.
- (b) Additive evidence, combined in a probabilistic model.

**Recommendation.** (a) — predictable and auditable; (b) makes the interaction with the
floor opaque.

**Answer:**

a)

### C4 — Where medieval variant rates come from

**Context.** The synthetic-medievalisation harness needs per-variant probabilities
(`ae`→`e`, geminate collapse, `h` insertion, `ti`→`ci`, …). There is no medieval corpus yet.

**Options.**
- (a) Provisional rates as KB data with citations, explicitly marked unvalidated.
- (b) Your judgement, recorded as KB entries with you as source.
- (c) Uniform provisional rates across variants until evidence exists.

**Recommendation.** (a) + (b) in combination: cited where Stotz supports it, your
judgement where not, always marked provisional.

**Answer:**

Your recommendation

### C5 — Stress model scope

**Context.** Stress depends on weight under the *contemporary* phonology, and that is
what changed in the Middle Ages. Classical penultimate law plus enclitic/proclitic
extensions is well understood; medieval practice needs period rule sets.

**Options.**
- (a) Author period stress rule sets (classical, late antique, high medieval) as KB data,
  cited to Stotz, beginning with classical only.
- (b) One classical rule set for now; add periods when medieval material arrives.
- (c) Defer the stress model entirely to a later phase.

**Recommendation.** (a) in structure, (b) in content — build the mechanism now, populate
periods as evidence arrives. Do you want to author these entries yourself?

**Answer:**

c)

### C6 — Metrical basis: declaration versus detection

**Context.** Quantitative, accentual/rhythmic, and hybrid verse all need representing; a
position carries optional weight and stress constraints plus a flag for which is enforced.

**Options.**
- (a) Basis declared per poem in the input when known, detected when unknown, with the
  detection returning a verdict, its evidence and a confidence, overridable in the app.
- (b) Always detected; input declares meter only.
- (c) Basis always declared; no detection in v1.

**Recommendation.** (a).

**Answer:**

a)

---

## D. Evaluation

### D1 — Splits

**Context.** I need pre-registered splits before tuning. Line counts here are from the
hypotactic classical corpus.

**Options.**
- (a) Hold out by period and genre rather than at random — e.g. didactic hexameter
  (Manilius, Grattius, Columella, Germanicus) plus one comic author — to test transfer.
- (b) Hold out a random 10% of lines (tests interpolation only).
- (c) Both, reported separately.

**Recommendation.** (c), with (a)'s membership decided by you. Which authors are
metrically idiosyncratic enough to be unfair held-out cases, and which are representative?

**Answer:**

c)

### D2 — Metric definitions

**Context.** Strict string equality is the easy metric. "Equivalence-aware" accuracy
permits differences that are legitimate rather than errors.

**Options.**
- (a) Define equivalence as: anceps positions anywhere in the template, free placement of
  resolution, and free locus of iambic shortening. Report strict and equivalence-aware.
- (b) Equivalence only for anceps; resolution and shortening placement must match gold.
- (c) Your own definition — this is a research decision, and it sets the headline number
  for Plautus and Terence.

**Recommendation.** (a), but the definition is yours to write. Please state it precisely
enough to code, including whether vowel length in a resolved pair matters.

**Answer:**

Discuss later

### D3 — Gold noise

**Context.** Some gold is wrong or self-inconsistent; a "failure" may be the annotation's
fault.

**Options.**
- (a) Estimate gold noise independently (fraction of gold lines that fail their own meter
  template; internal inconsistency per word) and report it alongside accuracy.
- (b) Assume gold is correct and count all disagreement as error.
- (c) Hand-audit a stratified sample and report the error rate we find.

**Recommendation.** (a) + (c) on a small sample; (c) is where your expertise pays off.

**Answer:**

Your recommendation

### D4 — Medieval proxies

**Context.** No medieval corpus yet. What we can measure now.

**Options.**
- (a) Synthetic medievalisation of gold (same scansion, rewritten spelling) plus Ausonius
  as a late-antique proxy.
- (b) Ausonius only.
- (c) Something else you have in mind, on disk or in print.

**Recommendation.** (a). Is there other late or medieval verse with a published scansion
you know of that we could encode cheaply?

**Answer:**

We're going to go looking for medieval corpora, but as for scanned, I don't know. If they are scanned it will likely only be for dactylic meters.

### D5 — Seed set for stress and accentual ground truth

**Context.** Accentual detection has no ground truth at all without medieval material, and
a stress model cannot be validated against gold scansion (gold encodes weight, not stress).

**Options.**
- (a) You hand-scan a seed set (say 200–400 lines across 3–5 poems, quantitative and
  accentual) when material is available; those become the first medieval regression fixtures.
- (b) Construct test cases synthetically and defer real ground truth indefinitely.
- (c) Recruit a collaborator to produce the seed set.

**Recommendation.** (a), scoped small and early. How many lines would you be willing to
scan, and roughly when?

**Answer:**

Defer until we have medieval material

### D6 — Error budget harness

**Context.** Oracle substitution (feed the decoder perfect syllabification, then perfect
quantity, then perfect elision, and measure the change) tells us where errors actually
live. It is also the most publishable artefact we will produce.

**Options.**
- (a) Build it as part of the evaluation harness from the start.
- (b) Add it once the pipeline works end to end.

**Recommendation.** (a) — it changes what we work on, so it has to exist early.

**Answer:**

a)

---

## E. Engineering

### E1 — Python floor and dependency policy

**Options.**
- (a) Floor 3.11; core package stdlib-only; extras `dev` (pytest, ruff, mypy, hypothesis)
  and `app` (Flask, Jinja2).
- (b) Floor 3.14 (this machine); same policy otherwise.
- (c) Allow numpy/pandas in the core.

**Recommendation.** (a). Does anything downstream need a specific floor?

**Answer:**

Floor 3.11, use whatever packages we need, no need to worry about other people yet

### E2 — CLI framework

**Options.** (a) `argparse`; (b) `click`; (c) `typer`.

**Recommendation.** (a).

**Answer:**

Whatever.

### E3 — Review app framework

**Options.**
- (a) Flask + Jinja2 — less code to own, one external dependency.
- (b) stdlib `http.server` + Jinja2 — no new dependency, more lines of ours to own and test.

**Recommendation.** (a): the app is a tool, not a research artefact, so minimising our own
code there is the right trade.

**Answer:**

a)

### E4 — Naming

**Context.** Repo is `bnagy/autoscanner`; the local working directory is `autoscan`.

**Options.**
- (a) Package and CLI named `autoscanner`; rename the local directory to match.
- (b) Package `autoscanner`, local directory left as `autoscan`.
- (c) Package `autoscan`, repo `autoscanner` (mismatch, not recommended).

**Recommendation.** (a).

**Answer:**

a)

### E5 — Licence split

**Context.** You said the project will be CC-BY. CC-BY is not an OSI software licence and
some funders expect one.

**Options.**
- (a) Code MIT or Apache-2.0; docs and data CC-BY-4.0.
- (b) Everything CC-BY-4.0.
- (c) Code GPL-3.0; docs and data CC-BY-4.0.

**Recommendation.** (a), with a `DATA_LICENCE.md` recording input provenance.

**Answer:**

a) with MIT for code

### E6 — CI

**Options.**
- (a) GitHub Actions: ruff, mypy strict, pytest on 3.11–3.14, plus a KB-validation job.
- (b) Local pre-commit only.
- (c) (a) plus a scheduled full-corpus regression run.

**Recommendation.** (a) now, (c) once the pipeline exists.

**Answer:**

Your recommendation

### E7 — Style and type gates

**Context.** You asked for lint-clean, fully typed, Google-style docstrings.

**Options.**
- (a) ruff with a broad rule set (`E,F,I,UP,B,SIM,RUF,ANN,D` subset), line length 88,
  mypy `strict`, docstring checking enforced, coverage floor 90% on new code.
- (b) The above but without docstring linting (write them, don't enforce).
- (c) Tell me your exact preferences.

**Recommendation.** (a), with the `D` selection narrowed to avoid noise.

**Answer:**

a) with line length maximum 100

---

## F. Process

### F1 — Cadence

**Options.** (a) Weekly checkpoint plus per-module sign-off; (b) per-module only;
(c) continuous, as things land.

**Recommendation.** (a).

**Answer:**

c)

### F2 — How design notes and ADRs are delivered

**Options.**
- (a) Design notes and ADRs as PRs against `main`, reviewed and merged like code.
- (b) Committed directly to `main` after discussion.
- (c) Kept in this file until settled, then moved to `docs/`.

**Recommendation.** (a) for ADRs, (c) for exploratory notes like this one.

**Answer:**

Your recommendation

### F3 — How you review code

**Options.** (a) Commit by commit; (b) per PR; (c) live session per module before merge;
(d) combination.

**Recommendation.** (b) with (c) for anything algorithmic — the lattice, the decoder, the
EM adaptation.

**Answer:**

Ad hoc, mostly at milestones

### F4 — Where your rulings land

**Options.**
- (a) Answer here → summarised into an ADR → any operational content becomes KB entries
  attributed to you.
- (b) Answer here and nowhere else.

**Recommendation.** (a).

**Answer:**

a)

### F5 — First module

**Options.**
- (a) M0 data layer: readers, reconciliation, profiles skeleton, data model — the thing
  every later decision depends on.
- (b) The lattice and syllabifier first, with a throwaway reader.
- (c) Something else.

**Recommendation.** (a).

**Answer:**

a)

---

## Deferred — flagged, not asked yet

- `check-corpus` specification, once `latinverse` has a schema.
- Rhyme modelling for accentual verse.

First we syllabify and scan, later we will write a rhyme detector as a separate project

- Regional and diachronic variation inside the medieval period.

tbd

- Manuscript abbreviation marks and other non-edition input.

Not planning HT-OCR at this stage.

- Meter changes within a poem; prose embedded in verse.
- Data release: what we publish, under what licence, with what DOI.

## Blocking order

These are what I need first, in this order: **A1, A5, A6, B1, E4, E5**. With those answered
I can write the M0 design note; everything else can be settled while that is under review.




