# M0 — data foundation

**Status:** design note for sign-off. No code until this is approved.
Implements milestone M0 of [`docs/plan.md`](../plan.md) §6.

## 1. What M0 delivers

1. A typed domain model for gold data.
2. A reader for the hypotactic JSON export that normalises key names and preserves
   everything it does not understand.
3. `build-gold`: writes a per-line JSONL artefact plus a manifest carrying source hashes
   and counts.
4. `label-inventory`: counts every meter label, overall and per author, applies only
   mechanical normalisation, and lists labels absent from
   [`docs/reference/meter-labels.md`](../reference/meter-labels.md).
5. Project gates: ruff, mypy strict, pytest, CI.
6. The evaluation package with the error-budget hook stubbed, so the shape exists before
   there is anything to measure.

Not in M0: text normalisation, syllabification, quantity, meter definitions, decoding.

## 2. Domain model

Frozen dataclasses with slots; tuples rather than lists; no mutable defaults.

```python
class Weight(StrEnum):
    LONG = "long"; SHORT = "short"; ELIDED = "elided"; UNKNOWN = "unk"

class Resolution(StrEnum):
    NONE = ""; FIRST = "1"; SECOND = "2"

class Feature(StrEnum):
    SYNIZESIS = "synizesis"; HIATUS = "hiatus"; BREVIS_BREVIANS = "brevis_brevians"
    SYSTOLE = "systole"; DIASTOLE = "diastole"; CORREPTION = "correption"

class LineFlag(StrEnum):
    INCERTUM = "incertum"; HYPERMETRIC = "hypermetric"; SOURCE_DEFECT = "source_defect"

@dataclass(frozen=True, slots=True)
class Syllable:
    text: str
    weight: Weight
    resolution: Resolution = Resolution.NONE
    features: tuple[Feature, ...] = ()
    raw_features: str = ""

@dataclass(frozen=True, slots=True)
class Word:
    text: str
    syllables: tuple[Syllable, ...]

@dataclass(frozen=True, slots=True)
class Segment:
    speaker: str
    words: tuple[Word, ...]

@dataclass(frozen=True, slots=True)
class Line:
    index: int                          # positional identity within the poem
    number: str                         # source label; may repeat, may be "a1" or "1034b"
    meter: str                          # normalised label
    segments: tuple[Segment, ...]
    structure: tuple[tuple[str, str], ...]   # stanza/scene/chorus/prologue/... as found
    flags: tuple[LineFlag, ...]

@dataclass(frozen=True, slots=True)
class Poem:
    author: str
    work: str
    subwork: str | None
    number: str
    title: str
    meter: str                          # poem-level label, e.g. "elegy"
    lines: tuple[Line, ...]

@dataclass(frozen=True, slots=True)
class Provenance:
    source_file: str
    source_sha256: str
```

**Invariants.**

- `Line.index` is unique within a `Poem`; `Line.number` is not (every Seneca poem repeats
  its line numbers).
- `Poem.meter` is not derived from `Line.meter` and may disagree: `elegy` at poem level
  with `hexameter` and `pentameter` lines is normal. Both are kept; meters are built from
  `Line.meter`.
- `Word.text` is the concatenation of its syllable texts as written in the source. M0 does
  no normalisation. Violations are counted and reported, not raised on, so the data
  teaches us rather than stopping the build.
- `raw_features` always holds the source string, even when every token is recognised, so
  nothing is lost by parsing.


## 3. Key and label normalisation

**Key names.** The source spells the field `metre` in some places; the project spells it
`meter` everywhere. The reader maps keys on the way in:

| source key | model field |
|---|---|
| `poem metre`, `poem meter` | `Poem.meter` |
| `metre`, `meter` (line) | `Line.meter` |
| `poem content`, `lines` | `Poem.lines` |
| `line number` | `Line.number` |
| `segments` / `segment` | `Line.segments` |
| `words` | `Segment.words` |
| `syllables` | `Word.syllables` |
| `length`, `weight` | `Syllable.weight` |
| `resolution` | `Syllable.resolution` |
| `features` | `Syllable.features` + `raw_features` |

**Meter labels.** Mechanical normalisation only: strip, case-fold, spaces to underscores,
and an explicit equivalence table (`senarii` → `ia6`, `iambic_strophes` →
`iambic_strophe`, `iambic trimeter` → `ia6`; `hendecasyllables` and `hen` stay distinct
because they are different meters). No semantic mapping to meter definitions: that is M3,
and it requires a ruling by the project lead. No label is ever dropped or silently coerced.

**Weights.** `long`, `short`, `elided`, `unk` map directly. An unrecognised value is a
reader error (none observed; if one appears we want to know).

**Features.** The field is noisy: 52 distinct tokens occur, and most of them explain *why* a
syllable carries the weight it does (`icorr`, `orlong`, `mcl`, `locjac`, `caesura`, `oq`,
`bil`, and a long tail of one-offs and typos). The engine needs to know three things: what
the syllable weighs, whether it is present, and whether its weight departs from the expected.
The reader therefore models six marks and leaves the rest alone:

| source tokens | member | what it records |
|---|---|---|
| `synizesis` | `SYNIZESIS` | two vowels in one syllable |
| `hiatus`, `semihiatus` | `HIATUS` | a vowel left unelided before another |
| `bb` | `BREVIS_BREVIANS` | a long syllable shortened by its iambic environment |
| `systole` | `SYSTOLE` | a long vowel scanned short |
| `diastole` | `DIASTOLE` | a short vowel scanned long |
| `correption`, `icorr` | `CORREPTION` | a vowel shortened before another vowel |

`diaeresis`, which the corpus spells `dihaeresis`, is **not** modelled. It sits on the last
syllable of a word in 98% of its 11,749 occurrences, three-quarters of them long and before a
consonant, and the remainder are short finals at a unit boundary — which is to say it marks a
word end coinciding with a metrical boundary, not an event at the syllable. That is computable
from our own parse, like `caesura`, so it stays in `raw_features` and earns its keep as a check
on foot assignment rather than as model input.

Everything else is preserved verbatim in `raw_features` and counted by `label-inventory`,
and never raises an error. The enumeration uses the project's own spellings, so the
misspelling in the source appears in exactly one place: the mapping.

Two token families read like notes on the annotation rather than on the syllable: `orlong` (8),
`orshort` (5), and the singleton `orHiatus`. They are the source saying that the scansion it
recorded is one of at least two legal ones — `orlong` on a syllable it scanned short, `orshort`
on one it scanned long, `orHiatus` on one it elided. The token always names the weight *not*
used, and all thirteen sit where the metre is permissive: at a `diaeresis`, at a `locjac1`, at
a line end, or on an elided syllable. They are therefore not modelled and not mapped onto
`SYSTOLE` and `DIASTOLE`, which would assert a departure from expectation that the source has
not asserted. They stay in `raw_features` and are reserved as evidence for the equivalence and
legality metrics, where a differing scansion at a flagged syllable is licensed rather than
wrong. See [`docs/decisions/0001-optional-scansion-marks.md`](../decisions/0001-optional-scansion-marks.md).

`semihiatus` maps to `HIATUS`. All 21 occurrences are a word-final syllable standing before a
vowel- or h-initial word, marked short and not elided, so the phenomenon is hiatus and the
weight change is already carried by the weight; one instance is tagged
`semihiatus, correption` in the source, which is the same analysis. The original token
survives in `raw_features`.

`hypermetric` is a line-level fact rather than a syllable feature. All 40 occurrences sit on
the last syllable of the line, and that syllable is always `elided`, so the fact is recorded
as `LineFlag.HYPERMETRIC` with the elided final syllable as its evidence.

The cost of not modelling the remaining tokens is that the record cannot distinguish an
unusual licence from an annotation slip in comic verse, since both appear as a weight with no
explanation. This is accepted for now and recorded in `docs/plan.md` as an item to revisit if
the error budget shows comic failures the schema cannot account for.

## 4. Traversal

Two nesting shapes occur:

- author → work → `poems` → `[poem]` (most works);
- author → work → subwork → `poems` → `[poem]` (e.g. `Vergil` → `Aeneid` → `Aeneid 1`).

Rule: descend while a dict contains neither `poems` nor a list, recording each level in the
path; the first work-level key becomes `work`, any further ones `subwork`. Document keys
whose value is not a dict (`licence`, `scansion credit`, and any future metadata) are
skipped by type, not by name, so new metadata cannot masquerade as an author.

Poem dicts carry `poem number`, `poem title`, `poem metre`, and `poem content`. A poem with
no lines is dropped and counted.

Line dicts carry `line number`, `metre`, `segments`, plus zero or more structural keys
(`stanza`, `prologue`, `chorus`, `scene`, `subchorus`, `distich`, `preface`), each holding a
short numeric string. These are captured generically into `Line.structure`, so a new
structural key needs no code change.

Three flags are set from what the source actually records, and no others. `INCERTUM` when the
line's meter is `incertum`. `HYPERMETRIC` when a syllable carries that token.
`SOURCE_DEFECT` when a word's syllables do not spell the word — see §6. The older HTML export
also carried `partial`, `wrong` and `fixme` markers, but the JSON export contains none of
them, so they are not modelled: an enum member that can never be set would be dead weight.

## 5. Artefact

**JSONL**, one record per line, UTF-8, `\n` line endings, keys sorted, no NaN or Infinity.
Each record carries poem identity (`author`, `work`, `subwork`, `number`, `title`, `meter`),
the line (`index`, `number`, `meter`, `structure`, `flags`), the segments with speakers and
words, the syllables with weights, resolution and features, and provenance.

**Manifest** (`manifest.json`): schema version, generator name and version, source files
with sha256 and byte size, counts per author and work (poems, lines, words, syllables), the
label inventory, the edge-case counts from §6, and the sha256 of the artefact itself.

**Determinism.** Same input bytes produce identical artefact bytes. The build is idempotent
and checks its own output hash on rebuild.

## 6. Edge cases found in the data

All are counted in the manifest and in `label-inventory`; none is dropped silently.

| Case | Observed in the full corpus | Handling |
|---|---|---|
| weight `unk` | 318 syllables | `Weight.UNKNOWN`; excluded from metrics, counted |
| empty segments | 131 segments | retained, counted |
| duplicate line numbers | every Seneca poem | identity is positional |
| poem meter ≠ line meter | every elegiac poem | both retained |
| noisy feature strings | 52 distinct tokens, six modelled | preserved in `raw_features`, reported |
| non-numeric line labels | `a1`, `1034b`, `897-898` | retained verbatim as `number` |
| syllables that do not spell their word | 587 words | line flagged `SOURCE_DEFECT`, excluded from headline metrics |
| segments without speakers | none observed | `speaker` defaults to the empty string |

**Source defects.** A word whose syllables do not reproduce its letters means the recording
has lost or duplicated a syllable, and no scanner can recover the right answer from it, so
those lines are flagged and excluded from headline metrics and reported as their own stratum.
Punctuation is discounted on both sides: `exacta.` spelled `exac|ta` is a difference of
typography, not of scansion, and is counted but not flagged. Later, once the syllabifier
works, these words are candidates for automatic repair and an upstream pull request.

## 7. API and CLI

```python
def read_document(path: Path) -> Document
def iter_poems(document: Document) -> Iterator[Poem]
def build_artefact(source: Path, out: Path) -> Manifest
def label_inventory(paths: Sequence[Path]) -> LabelInventory
```

- `autoscanner build-gold --source DIR --out DIR`
- `autoscanner label-inventory --source DIR [--json]`

No corpus path is baked into the code; it is always an argument.

## 8. Test plan

**Fixtures** (committed, hand-written, at most five lines each): hexameter, pentameter,
hendecasyllable, iambic senarius with two segments and a resolution pair, elegiac couplet;
plus malformed cases covering a missing syllable list, an unknown feature token and an
`unk` weight.

**Tests**

1. Each fixture parses to the expected model, field by field.
2. Corpus counts equal the source counts (poems, lines, segments, words, syllables) and
   match the manifest.
3. Round-trip: a parsed line serialises and re-reads to an equal object.
4. Determinism: build twice, compare artefact bytes and hashes.
5. Every label present in the corpus appears in the inventory, and inventory counts sum to
   the totals.
6. Each edge case in §6 is counted exactly once.
7. Reader failures (missing file, invalid JSON, unexpected structure) raise a named
   exception carrying the offending path.

## 9. Acceptance gate

- Counts reconcile against the source; manifest reviewed.
- Label inventory reviewed by the project lead, with the unmapped labels listed.
- `ruff`, `mypy --strict` and `pytest` green; CI green on 3.11–3.13.
- No scansion, syllabification or normalisation code in the tree.

## 10. Decisions taken in this note

Flag any of these that are wrong before implementation:

1. `Line.index` is the identity; source line numbers are labels.
2. Poem-level and line-level meters are both retained, and neither is derived from the
   other.
3. Unknown features and unknown weights are preserved and counted, never raised on.
4. Document metadata is skipped by value type, not by key name.
5. Segments, speakers and structural markers are kept in the artefact; nothing about drama
   or lyric is flattened away.
6. Weight, resolution and features keep their raw source forms alongside the parsed ones.
7. The feature field models six marks — the four structural ones, plus `SYSTOLE`, `DIASTOLE`
   and `CORREPTION` for weight that departs from the expected — because those are what the
   engine must reproduce. The remaining tokens explain the mechanism, which the engine never
   needs; a non-standard weight and its direction are modelled, its cause is not.
   `semihiatus` is read as hiatus. `diaeresis` is a structural annotation, checked against our
   own parse rather than modelled. `orlong`, `orshort` and `orHiatus` record licensed optionality
   and are kept in `raw_features` for the legality metrics (ADR 0001).
8. `hypermetric` is a line flag, not a syllable feature, since it always marks the line's
   elided final syllable.
9. A line is flagged `SOURCE_DEFECT` when a word's syllables do not spell the word. The flag
   is set on letters, not on punctuation, so a word whose syllables omit a trailing comma
   stays in the metric sample while a word missing a vowel does not.

