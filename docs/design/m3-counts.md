# M3 — the syllable counts the corpus keeps

**Status:** implemented and measured 2026-12-01 on the `scanning-experiments` branch; not approved for
`main`. The module is `src/autoscanner/counts.py`, the command is
`autoscanner mine-scan-counts`, and the evidence for it is [`spike-report.md`](spike-report.md) §7.

## 1. What this delivers

A record of the syllable count each word form is used with, for the forms whose letters leave the
count open. `Troia` may be two syllables or three, `cui` may be one or two, and `studiis` has two `i`
that are usually two syllables and occasionally one. Nothing in the spelling settles any of them, so a
scanner with only the letters and a price is guessing, and a guess about the count breaks the whole
line: of the Aeneid lines the scanner gets wrong, 94% are wrong about a word's count rather than a
weight.

The record answers that question from the corpus's own practice, one form at a time.

## 2. What it is not

It states no vowel quantity and no syllable weight. A count is a claim about how many syllables a word
occupies, which is far weaker than a claim about which vowel is long, and it is strong enough for the
question that matters. It records nothing for a form whose letters already settle the count, because
such an entry would only repeat the letters. And it records nothing for a form the corpus uses two
ways, because `Troia` is two syllables in twenty-seven Aeneid lines and three in nine, and a record
that had to choose between them would be inventing a fact where the corpus says two things.

## 3. Interface

```python
@dataclass(frozen=True, slots=True)
class Count:
    key: str           # the form's normalised letters
    syllables: int
    tokens: int        # how many times the corpus shows it
    share: float       # how much of that usage the count accounts for
    division: str      # the commonest division, for a reader, never for the decoder

@dataclass(frozen=True, slots=True)
class Counts:
    entries: Mapping[str, Count]
    def of(self, key: str) -> Count | None: ...

def ambiguous(key: str) -> bool: ...
def looks_greek(key: str) -> bool: ...
def mine_counts(lines, profiles, minimum_tokens, share, limit, allowed, greek_only) -> MinedCounts: ...
def write_counts(mined: MinedCounts, out: Path, origin: str) -> dict[str, Any]: ...
```

The artefact is `counts.jsonl` beside a `manifest.json`, laid out like the lexicon's: one record per
form, a digest of the file, and the thresholds that produced it. It is generated, so it is never
committed; the manifest is.

## 4. Invariants

1. **A record is evidence about a count, never about a vowel.** Nothing here may be read as stating a
   quantity, and a scanner that wants a weight still has to get it from the lexicon.
2. **A record exists only where the letters leave the count open.** `ambiguous` decides, and a form it
   calls settled is not recorded however often it appears.
3. **A record exists only where the practice is uniform.** One count must account for at least the
   recorded share of the tokens, and a form the corpus divides between counts is left out.
4. **The thresholds are in the manifest.** A reader can rebuild the artefact and check that it is the
   same file, because the thresholds, the source and the digest are all recorded.
5. **The decoder prices a contradiction and never forbids one.** The artefact narrows a choice; it
   does not remove a reading, since a line may need a count the corpus does not show.

## 5. Algorithm

Mining streams the artefact and, for every word whose normalised letters are `ambiguous`, tallies the
syllable count gold gives it and the division it prints. Forms are then filtered by
`minimum_tokens` and `share`, ranked by how often the corpus uses them, and cut at `limit`, so that a
bound on how many may be kept keeps the ones that matter. The decoder adds a penalty to each reading
whose syllable count differs from the recorded one, in proportion to the difference, and leaves the
reading in place.

## 6. Failure modes

| condition | outcome |
|---|---|
| the form is absent from the artefact | no penalty; the lattice and the prices decide as before |
| the corpus divides a form between counts | no record, so no penalty; the scanner is free to choose |
| a line needs a count the record contradicts | the reading costs more and remains available |
| the artefact is mined from the work being scanned | the measurement is void; the split must exclude it |
| the artefact is stale against a new corpus | a rebuild is deterministic from the thresholds, so the digests differ and the manifest says why |
| a record is malformed, or a key repeats | a load error rather than a silent default |

## 7. Test plan

Unit tests, one per rule, are in `tests/test_counts.py`: `ambiguous` on a glide, a vowel pair and a
settled word; a form the corpus uses one way is recorded with its evidence; a form used two ways is
dropped; a settled form is ignored; the threshold and the bound both bite, and the bound keeps the
most frequent forms; the artefact round-trips and the manifest records the thresholds; a malformed
record and a repeated key are load errors; and an empty record knows nothing. `tests/test_cli.py`
covers the command end to end over the fixture corpus.

The measurement that matters is not a unit test but a held-out one: the artefact is mined without the
work it is measured on, and the spike reports the lines it fixes and the lines it breaks. On the
Aeneid, the first 1,000 forms fixed 176 lines and broke 8, and the thresholds have since been lowered
until the artefact holds the whole hard vocabulary: a floor of one token at a 90% share keeps 34,527
of the 34,718 hard forms and covers 259,735 of the 268,761 hard tokens, and each lowering paid, from
9,564 lines with gold at the old thresholds to 9,623 at the new ones. The bound on how many forms may
be kept is now set high enough not to bite, because a form meeting the criteria has already earned its
place and cutting the list is a way of losing evidence quietly.

A second pass mines the borrowed names, which `looks_greek` selects from a `y`, an opening `eu`, or one
of the onsets `ch`, `th`, `ph`, `rh`, `mn`, `pt` or `ps`. Those forms are kept whether or not their
letters leave the count open, because a borrowed name's scansion is worth recording even when the
spelling settles it, and because the names that appear in only one work are exactly the ones a
held-out pass cannot reach.
