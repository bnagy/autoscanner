# M3 — meters

**Status:** draft for review, 2026-12-01. This is the first of two notes for M3; the decoder, the
phonology decisions and the lattice comparison follow once this one is approved, because the decoder's
interface depends on how a meter is represented.

## 1. What this note delivers

A meter definition is a statement about which sequences of syllable weights are legal. This note
delivers the representations and the catalogue for the two meters M3's gate names, hexameter and
pentameter: a template language, a mapping from the corpus's own labels onto it, the mining that
evidences the templates, and the tests that hold them.

Not in this note: the decoder, elision, prodelision, synizesis, resolution, iambic shortening, hiatus
and diaeresis. A template states what a line must look like *after* those decisions, and the second
note is where they are taken.

## 2. What the corpus contains, measured 2026-12-01

181,821 lines over 274 distinct labels, from which M3 needs two. The largest labels are `hexameter`
112,623 lines, `ia6` 20,759, `pentameter` 18,566 and `tr7` 10,146; `elegy` 1,698 is a couplet rather
than a verse, and its hexameter and pentameter lines carry their own labels.

**Gold agrees with the canonical templates.** Taking each line's own weights, dropping the syllables
gold marks elided, and matching the remainder against the template:

| meter | lines in the sample | matching | share |
|---|---|---|---|
| hexameter | 112,605 | 112,433 | 99.8473% |
| pentameter | 18,564 | 18,543 | 99.8869% |

The failures are almost all lines with too few syllables to be a verse at all: 45 hexameter lines with
none, and a tail of lines with two to eleven, which are fragments, headings and source defects. Fewer
than forty lines of either meter have a plausible number of syllables and fail the template, and those
are the material for the error taxonomy the gate asks for.

**The templates themselves.** A hexameter is five feet, each a dactyl or a spondee, then a final foot
of two syllables whose first is heavy. A pentameter is two halves, each two dactyls or spondees and a
final heavy syllable, and the caesura always falls between the halves. The syllable counts observed
agree: 13 to 17 for hexameter with the mode at 15, and 12 to 14 for pentameter with the mode at 13.

## 3. Interface

```python
class Scansion(StrEnum):
    """What a template position admits. A syllable is heavy or light (ADR 0003)."""
    HEAVY = 'heavy'
    LIGHT = 'light'
    ANCEPS = 'anceps'          # either weight is legal here

@dataclass(frozen=True, slots=True)
class Foot:
    """One foot of a template, as the weight patterns that may fill it."""
    patterns: tuple[tuple[Scansion, ...], ...]

@dataclass(frozen=True, slots=True)
class Meter:
    """One meter, as the sequence of feet a line must fill."""
    name: str
    labels: frozenset[str]     # the corpus labels that map here
    feet: tuple[Foot, ...]
    source: str                # where the template comes from

def load_meters(path: Path) -> Mapping[str, Meter]: ...
def meter_for(label: str, meters: Mapping[str, Meter]) -> Meter | None: ...
```

`Scansion` is the template's alphabet and is not `model.Weight`. The corpus names a syllable's weight
`long` or `short` and may say `elided` or `unk`; a template names a position heavy, light or anceps.
The mapping is stated once, where the decoder consumes it: a `long` syllable fills a heavy or anceps
position, a `short` one fills a light or anceps position, an `elided` syllable fills none because it is
not pronounced, and an `unknown` one fills any position at a cost.

A `Foot` is one metrical foot as the weight patterns that may fill it, which is how a quantitative
meter is described in every handbook: a dactyl or a spondee, not an optional light. Resolution and
catalexis, which let one foot hold more syllables or a foot stand empty, arrive at M5 as a change to
`Foot` and are deliberately not anticipated here.

## 4. Invariants

1. **A template states a regular language.** It is a finite sequence of feet with a fixed number of
   choices in each, so matching is a bounded walk and never a search; a line that needs a position the
   template does not offer is not legal for that meter, and is reported rather than forced.
2. **The last position of every verse is anceps.** The corpus prints a mark on 47% of line-final
   syllables and admits either weight; a template that fixed the final weight would be contradicted by
   half the corpus.
3. **A template is a claim about the language, and carries its source.** The two in this note cite the
   handbook description in `docs/reference/meter-labels.md` and are corroborated by the counts in §2,
   which is why the field is named `source` and not `evidence`.
4. **A label maps to at most one meter.** The corpus is inconsistent in spelling — `Hexameter` and
   `hexameter`, `Elegy` and `elegy` — and the mapping normalises it once, here, rather than in the
   decoder (M0's label inventory established the normalisation).
5. **A legal line is legal under the meter the source declares**, never under one we chose, because a
   scanner can make any line legal by relabelling it (plan §5).
6. **Silence is reported, not guessed.** A label with no template is counted and its lines drop out of
   the legality metric, which is what plan §5 says happens to the 2,726 such lines today.

## 5. Algorithm

**Build the template.** A meter is written as a sequence of feet, each foot a set of patterns over
three symbols: a heavy position, a light one, and anceps. Hexameter is five feet of `-- | uu` and a
sixth of `-- | u-`; pentameter is two halves of two `-- | uu` feet and a final heavy position.
Loading parses the file into `Foot` objects and checks that every pattern in a foot has the same
length, so that a foot always advances the line by the same number of syllables.

**Match a line.** With the syllables in order and their weights known, matching walks the feet,
consuming two or three syllables per foot according to which pattern is tried, and succeeds when the
syllables run out exactly as the feet do. It is a bounded search over feet and patterns — at most two
choices per foot for these meters — and never a search over analyses, so its cost is linear in the
line's length. A line fails when a syllable cannot fill a position, when syllables remain after the
last foot, or when a foot cannot be reached.

**Record what the line used.** Holding the path that matched gives, for every position, whether it was
filled heavily, lightly, or under an anceps, which is what the evaluation's per-foot report and the
review app's scansion trace both read.

## 6. Failure modes

| condition | outcome |
|---|---|
| a label has no template | the line is counted as `no_definition` and drops out of the legality metric |
| a line has fewer syllables than the shortest path through the template | `too_short`, reported and not forced |
| a line has syllables left after the last foot | `too_long`, reported; resolution arrives at M5 |
| a syllable is `elided` | it fills no position and is removed before matching |
| a syllable is `unk` | it fills any position, at a cost the decoder prices |
| a foot cannot be filled from the syllables at hand | the line is not legal for that meter |
| a label names a couplet or a strophe | no template in this note; `elegy` needs the distich, which is M3's decoder and the stanza meters are M5 |

## 7. Test plan

Unit tests, one per rule:

- **the mapping**: `Hexameter`, `hexameter` and `Hexam` reach one meter, and `Elegy` reaches none until
  the distich exists; a label with no template returns None rather than a guess;
- **the templates**: a canonical hexameter line matches, so does one with a spondee in the first foot,
  and the same line with its weights shifted by one position does not;
- **the last position is anceps**: a line ending heavy and the same line ending light both match;
- **too short and too long**: a line of eleven syllables fails a hexameter, and one of eighteen fails
  even though its first seventeen match;
- **elided syllables fill nothing**: removing one elided syllable turns a non-matching line into a
  matching one;
- **unknown syllables fill anything**: an `unk` syllable matches a heavy position and a light one;
- **purity**: the same line matches the same way twice.

And one regression over the corpus, which is the figure §2 quotes:

- **gold against its own template**: every hexameter and pentameter line in the headline sample is
  matched, and the share that matches is asserted to stay above 99.8%, so a template edit that breaks
  the corpus fails the suite rather than the gate.

## 8. Decisions this note takes

1. **The template is a sequence of feet, each with alternative patterns.** A fixed position sequence
   cannot express dactyl-or-spondee without enumerating every combination, and a general automaton is
   more machinery than six feet need.
2. **Matching is a bounded walk, not a search.** The decoder's k-best search happens over divisions and
   weights, at the second note; a meter is a predicate on a weight sequence.
3. **The template's alphabet is heavy, light and anceps**, and the corpus's `long`, `short`, `elided`
   and `unk` are mapped onto it in one place.
4. **Only hexameter and pentameter are defined here.** The other 272 labels wait for M5, except the
   elegiac distich, which the decoder needs and which the second note covers.
5. **A label with no template is counted, not guessed.** Legality is always reported against the
   declared meter, with the lines that lack a definition reported beside it.

## 9. Rulings wanted

1. **Whether the elegiac couplet is one meter or two.** The corpus labels 1,698 lines `elegy`, and its
   hexameter and pentameter lines carry their own labels as well. Treating `elegy` as a distich means
   the decoder matches pairs of lines; treating it as two meters means it is ignored here and the
   lines are read individually.
2. **Whether `incertum` lines are matched under the poem's modal meter.** Plan §5 excludes them from
   the headline sample, which suggests they are excluded rather than forced.
