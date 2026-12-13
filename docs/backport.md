# The backport to main

**Status:** working plan, 2026-12-12. Delete this file when the series is merged.

## 1. What the branch carries

The branch `horatian-iambics` is twenty-seven commits ahead of `main`, and the working tree holds
the rest of the day's work: forty-three modified files and seven new ones, +5,162/−625 against
`main` (`git diff --stat main`). The work falls into six groups:

- **The iambic harness.** `scan_iambics.py`, `iambic_gaps.py`, `iambic_benchmark.py`, and the
  readers they need: `divisions.py`, `corrections.py`, `lexicon_rules.py`, `finals.py`,
  `lemma_final.py`, `quantities.py`, `hints.py`, `grammar.py`.
- **The miners** the harness reads: `mine_case.py`, `mine_finals.py`, `mine_iambic_shape.py`,
  `mine_quantities.py`, `mine_clusters.py`, `mine_nuclei.py` (schema 2), `mine_doubles.py`.
- **The shape language and the metres.** `shapes.py`, `meter.py`, `decoder.py`,
  `knowledge/meters/latin.toml` (the epode shapes, the anceps charges, the dimeter licence),
  `knowledge/profile/default.toml`, `prices.ANCEPS_HEAVY_*`.
- **The decoder's k-best and the audit.** `decoder._alternatives`, `hexameter.scan_line(…,
  alternatives=)`, `spike/audit.py`, `nuclei.NucleusPair` and `Nuclei.charge`.
- **The reader's rules.** The two-part count of position (`position.toml`, `quantity.py`), the
  leftmost `x`/`z` (`latin.toml`, `syllabify.py`), the printed `j`/`v` at a word's edge
  (`lattice.py`, `hexameter.py`, `evaluate._fold`), the corrections (`o`, `uis`, `ieiunae`) and
  the stated divisions (`canidia`, `tacuit`, `ionius`).
- **The infer module.** `src/autoscanner/infer.py`, `spike/infer_meter.py`,
  `spike/render_inferred.py`, `docs/design/infer.md`, `tests/test_infer.py`.

## 2. Review: what to simplify before the PRs

1. **The decoder's search is written twice.** `_solve` and `_alternatives` are the same dynamic
   program with a different `wanted`; `_solve` should call the engine with one and return the first
   parse. Sixty lines go, and the two cannot drift apart.
2. **The readers are built twice.** `scan_aeneid.reader` and `scan_iambics.reader` take the same
   seventeen parameters and build the same chain of wrappers. One builder with a settings object
   serves both; `scan_iambics.main` currently passes sixteen positional arguments to it.
3. **The miners repeat themselves.** The seven `spike/mine_*.py` files carry their own `letters`,
   `coda`, `onset` or `_fold`, their own manifest writer and their own command line. A shared
   `spike/mining.py` removes about 250 lines and makes the artefact schemas comparable.
4. **The position symbols are stated three times.** `meter.ADMITS`, `iambic_gaps.PATTERN` and
   `infer.ACCEPT` each say what `S`, `w`, `R` and `x` admit. One table, or a note saying why the
   three differ, is owed.
5. **`iambic_gaps.blocks` is a 180-line function of closures.** The grid is already separate; the
   caesura and row builders can be too, which lets them be tested without a record.
6. **The lexicon wrappers repeat their delegation.** `lexicon_rules`, `corrections`, `divisions`,
   `finals`, `quantities` and `lemma_final` each implement `entries` and `readings` around an inner
   lexicon. One base class or protocol removes the boilerplate.
7. **`meter.py` hides its template in five globals** and a five-tuple type, and its docstring says
   "four tables" in one place and five elsewhere. A dataclass rebuilt per shape would read better.
   Low priority: the decoder imports the names directly.
8. **`mine_iambic_shape` and `infer` both align weights to positions.** Decide whether the
   alignment is one function before the infer PR lands.
9. **A figures pass.** Every number in `m3-meters.md`, the handoff and `prices.py` is re-measured at
   the tip before the last PR; the gates do not check prose.

## 3. Code quality for main

- The five gates pass and the CI matrix runs them on Python 3.11–3.14.
- The duplication report has been read as part of the cleanup, and each block it named is either
  shared or explained.
- **The audit has no design note.** Every other module begins with one, and the audit states a new
  principle — a parse pays for the weights its structures entail — that a note has to argue before
  the code is reviewed. It also has to state the `FAILED` price, why the senarius shapes are not
  priced, and why the charges are paid in the search with the re-rank kept as a comparison.
- **The infer note is a draft for sign-off** and the implementation is already written; the PR has
  to carry both and the sign-off has to precede the merge.
- **Two ADRs.** The printed `j`/`v` settling a word's edge extends ADR 0008, which says the analysis
  never reads the printed character; the anceps charge is a new price and a new shape statement and
  belongs with ADR 0012. A correction of a dictionary entry needs no ADR.
- **`docs/data.md` does not name the new artefacts.** The counts (mined per work, that work
  excluded), the nuclei schema 2, the quantities, finals, clusters and doubles tables, and the case
  table all need their provenance, licence and the command that rebuilds them.
- **`docs/plan.md` needs the milestone and gate this work sits in**, and the exit gate's figures.
- **The regression lock churns.** The Aeneid's digest and counters change in the rule, edge and
  record PRs; each re-blesses the lock with its figures in the same commit.
- **Commit hygiene.** A fresh branch off `main`, one-line commits of twenty-five words or fewer, a
  PR per theme, and none of the session's checkpoint commits.
- **`questions.md` is due for deletion** once its content is in `plan.md` and the ADRs.

## 4. The PR series

| # | PR | Scope | Depends on |
|---|---|---|---|
| 1 | Position, the rules and the refinements | `position.toml` and its docstrings, `syllabify`'s `x`/`z`, the corrections, the divisions, `AGENTS.md`, the tests; the Aeneid lock | — |
| 2 | The word's edge and the printed `j`/`v` | `lattice._spelt_consonant` and `onset_of`, `hexameter`'s `opens`, `evaluate._fold`, the m1 sentence, the digest | 1 |
| 3 | The shapes, the anceps charges and the record's roles | `shapes`, `meter`, `decoder`'s rank, `latin.toml`, the profile, `prices.ANCEPS_HEAVY_*`, `lattice._spelt` and `_text`, the m3 record sections, the digest | 2 |
| 4 | The decoder's k-best | `decoder._alternatives`, `hexameter.scan_line(alternatives=)`, the tests | 3 |
| 5 | The iambic harness | the readers chain, the drivers, the report, the miners, the m3 harness sections, the handoff | 4 |
| 6 | The audit | `audit.py` and its note, the inline charges, the `--rerank` path, the nuclei schema 2 and `Nuclei.charge`, the opt-in roles table, the data note | 5 |
| 7 | The infer module | `infer.py`, `infer_meter`, `render_inferred`, the note, the test | — |
| 8 | The documents and the plan | `plan.md`, `data.md`, the handoff's figures, `questions.md`'s deletion, the ADRs | 1–7 |

PRs 1–3 are small and can be reviewed closely; 5 is the large one and can be split into the readers
chain and the drivers if a reviewer wants it smaller. PRs 2 and 3 each move the Aeneid digest, which
is expected and re-blessed in the same commit.

## 5. What is not in the backport

- Whether the plain `ia2`, `ia3` and `senarius` shapes end on an anceps as the epode shapes do.
- The two-step preference for `qualis` (the lemma first, then the nominative).
- Type-checking `spike/` under `mypy --strict`; the honest fix is moving the core modules into
  `src/autoscanner/`, which is a larger change than this backport.
- Any comedy scansion; Plautus and Terence stay out until iambic shortening, hiatus and resolutions
  in every foot are modelled.
