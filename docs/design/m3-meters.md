# M3 — meters

**Status:** draft for review, 2026-12-01, second draft. This is the first of two notes for M3; the
decoder, the phonology decisions and the lattice comparison follow once the shape here is settled,
because everything downstream composes against it.

## 1. What this note delivers

A meter definition is a statement about which sequences of syllable weights are legal. This note
delivers the representation that holds such statements, the catalogue for the two meters M3's gate
names, the mapping from the corpus's own labels onto it, and the rendering of a scansion in the
notation the metronome work uses.

Not in this note: the decoder, elision, prodelision, synizesis, resolution, iambic shortening, hiatus
and diaeresis. A definition states what a line looks like *after* those decisions, and the second note
is where they are taken.

## 2. What the corpus contains, measured 2026-12-01

181,821 lines over 274 distinct labels, from which M3 needs two. The largest labels are `hexameter`
112,623 lines, `ia6` 20,759, `pentameter` 18,566 and `tr7` 10,146. The corpus also labels 1,698 lines
`elegy` and separately labels those verses `hexameter` and `pentameter`, which is the fact that makes a
structure over lines necessary rather than convenient.

**Gold agrees with the canonical templates.** Taking each line's own weights, dropping the syllables
gold marks elided, and matching the remainder:

| meter | lines in the sample | matching | share |
|---|---|---|---|
| hexameter | 112,605 | 112,433 | 99.8473% |
| pentameter | 18,564 | 18,543 | 99.8869% |

The failures are almost all lines with too few syllables to be a verse at all: 45 hexameter lines with
none, and a tail of lines with two to eleven, which are fragments, headings and source defects. Fewer
than forty lines of either meter have a plausible number of syllables and fail, and those are the
material for the error taxonomy the gate asks for.

**The shapes.** A hexameter is five feet, each a dactyl or a spondee, then a final foot of two
syllables whose first is heavy. A pentameter is two halves, each two dactyls or spondees and a final
heavy syllable. The observed syllable counts agree: 13 to 17 for hexameter with the mode at 15, and 12
to 14 for pentameter with the mode at 13.

## 3. The abstraction: named definitions that refer to each other

The unit of composition is not the foot. A dactylic hexameter composes from feet, an iambic senarius
from metra, a Horatian lyric line from colons, and a stanza from lines, and the same label can demand a
different unit in different authors: the corpus distinguishes `ia6` from `ia6g` because Seneca's metron
is stricter than Plautus and Terence's. So this note does not define a type per level. It defines one
thing, a **named definition**, and lets the levels be conventions of naming.

```python
@dataclass(frozen=True, slots=True)
class Pattern:
    """One way a definition may be filled: positions and references, in order."""
    parts: tuple[str, ...]     # 'S', 'w' or 'x' for a position; '@name' for a reference

@dataclass(frozen=True, slots=True)
class Definition:
    """A named metrical unit: a foot, a metron, a colon, a line or a stanza."""
    name: str
    patterns: tuple[Pattern, ...]   # the alternatives this unit may take
    source: str                     # where the definition comes from

@dataclass(frozen=True, slots=True)
class Meters:
    """The definitions in force, and what each labels."""
    definitions: Mapping[str, Definition]
    labels: Mapping[str, str]       # corpus label to definition name

    def match(self, name: str, marks: Sequence[str]) -> tuple[Match, ...]: ...
```

`S`, `w` and `x` are the template's alphabet: a heavy position, a light one, and anceps, which admits
either. `@name` is a reference, and references are how every level is built.

```toml
[[definition]]
name = "dactyl"
patterns = ["Sww", "SS"]
source = "a dactyl or a spondee; the corpus agrees on 112,433 of 112,605 hexameter lines, 2026-12-01"

[[definition]]
name = "ending"
patterns = ["Sx"]
source = "the last foot is heavy then anceps, so that 47% of line-final syllables may carry a mark"

[[definition]]
name = "hexameter"
patterns = ["@dactyl @dactyl @dactyl @dactyl @dactyl @ending"]
source = "Dactylic hexameter, docs/reference/meter-labels.md"

[[definition]]
name = "hemiepes"
patterns = ["@dactyl @dactyl S"]
source = "two feet and a long, which is one half of a pentameter"

[[definition]]
name = "pentameter"
patterns = ["@hemiepes @hemiepes"]
source = "Elegiac pentameter, docs/reference/meter-labels.md"

[[definition]]
name = "elegy"
patterns = ["@hexameter @pentameter"]
source = "the elegiac couplet: a hexameter followed by a pentameter"

[[definition]]
name = "ia6"
patterns = ["@metron_plautine @metron_plautine @metron_plautine"]
source = "Iambic senarius: three metra of x S w S in Plautus and Terence"

[[definition]]
name = "ia6g"
patterns = ["@metron_senecan @metron_senecan @metron_senecan"]
source = "Iambic senarius: Seneca's stricter metron, which the corpus labels separately"
```

A Horatian line and a stanza use the same machinery under different names: a colon is a definition over
feet or positions, a line is a definition over colons, and a stanza is a definition over lines. The
levels are therefore conventions, not types. A definition is a stanza because it expands to more than
one line end, a line meter because it expands to exactly one, and a colon because it expands to none,
and the loader checks that when the file is read, so the convention is enforced rather than assumed.

## 4. Rendering a scansion

The rendered form follows the metronome notation: `S` for a heavy syllable, `w` for a light one, `.`
for a word boundary and `|` for the end of a line. It is deliberately portable: it says nothing about
how Latin arrived at the weights, so the same renderer serves any tradition.

What it cannot carry is the information this project needs most. Elision, prodelision and synizesis
remove or merge a syllable, and iambic shortening and hiatus change what a position may hold; none of
them is expressible in a string of `S`, `w`, `.` and `|`. So a rendered scansion is a pair: the string,
and a mark per input syllable naming what happened to it.

```python
@dataclass(frozen=True, slots=True)
class Scansion:
    """A rendered scansion, and the marks that explain it."""
    marks: str                        # 'SSw.wS|' — heavy, light, word break, line end
    events: tuple[Event, ...]         # one per input syllable: kept, elided, merged, shortened …

class Event(StrEnum):
    KEPT = 'kept'
    ELIDED = 'elided'
    PRODELIDED = 'prodelided'
    SYNISED = 'synised'
    SHORTENED = 'shortened'
    HIATUS = 'hiatus'
```

An event names what happened to a syllable rather than restating a weight, so the pair is lossless in
both directions: the string can be rendered for any consumer, and the events can be read back without
consulting the words.

## 5. Invariants

1. **A definition states a regular language.** A definition is a finite set of patterns over positions
   and references, so matching is a bounded recursion and never an unbounded search.
2. **References resolve, and a definition is not recursive.** A definition that refers to itself, or a
   cycle of references, is a load error. Nothing needs it and it would make matching exponential.
3. **The last position of a line is anceps.** The corpus admits either weight in that position and
   marks it half the time; a definition that fixed it would be contradicted by the corpus.
4. **A definition is a claim about the language and carries its source**, the two in §2 citing the
   handbook description and the count that corroborates it.
5. **A label maps to at most one definition.** The corpus spells labels inconsistently — `Hexameter`
   and `hexameter`, `Elegy` and `elegy` — and the mapping normalises that once, here.
6. **A line is legal under the definition the source declares**, never under one we chose, because a
   scanner can make any line legal by relabelling it (plan §5).
7. **A line may fail.** No definition licenses every line, and a line that matches none is reported as
   unscannable rather than forced into the nearest shape.
8. **The rendered string is portable and the events are not.** Nothing in the string names a Latin
   phenomenon; everything Latin is in the events.

## 6. Algorithm

**Load.** Reading the file parses every pattern into its parts, checks that a literal part is one of
`S`, `w` and `x`, and resolves every `@name` against the definitions given. A reference that names
nothing, a reference cycle, or a definition with no patterns is a load error naming the file and the
definition. The loader also computes, for each definition, how many line ends it expands to and the
shortest and longest syllable sequence it admits; the first classifies it as a colon, a line or a
stanza, and the second lets a matcher fail early on a line that is far too short.

**Match.** A matcher is handed a definition name and the weights of the line's syllables, and returns
every way the definition can consume them. Descent tries each pattern in turn; a position consumes one
weight if it admits it, and a reference recurses. Because references are acyclic and expansions are
fixed, memoising on the pair of definition and offset keeps the work proportional to the line's length
times the number of definitions, which is the property that lets a stanza be matched as a unit.

**Report.** A match carries the span each sub-definition consumed, so the caller can say which colon or
foot filled which syllables and can render §4's string and events from the same path. A line with no
match reports the furthest position any attempt reached, which makes the failure readable.

## 7. Failure modes

| condition | outcome |
|---|---|
| a label has no definition | counted as `no_definition`; the line drops out of the legality metric |
| a definition refers to a name that does not exist | load error, naming the file and the definition |
| definitions refer to each other in a cycle | load error; matching would not terminate |
| a part is neither a position nor a reference | load error |
| fewer syllables than the shortest expansion | `too_short`, reported |
| more syllables than the longest expansion | `too_long`, reported; resolution arrives at M5 |
| an `elided` syllable | it is not in the weight sequence, because the decoder removed it |
| an `unk` syllable | it fills any position, at a cost the decoder prices |
| a definition matches more than one way | every match is returned, ranked by the decoder |

## 8. Test plan

Unit tests, one per rule:

- **the mapping**: `Hexameter`, `hexameter` and `Hexam` reach one definition, and a label with none
  returns None rather than a guess;
- **references**: a definition that names another expands to the same language as writing it out, and a
  missing name or a cycle is a load error;
- **the levels**: `hexameter` classifies as a line, `dactyl` as a colon, `elegy` as a stanza, and the
  classification follows the expansion rather than the name;
- **the templates**: a canonical hexameter line matches, one with a spondee in the first foot matches,
  and the same line with its weights shifted by one position does not;
- **anceps**: a line ending heavy and the same line ending light both match;
- **the metra**: `ia6` and `ia6g` differ on a line whose second metron is senecan, which is why the
  corpus distinguishes them;
- **too short and too long**: a line of eleven syllables fails a hexameter, and one of eighteen fails
  even though its first seventeen match;
- **a stanza**: the two lines of an elegy match the couplet together, and neither matches it alone;
- **rendering**: a matched line renders to the metronome string, with `.` after every word and `|` at
  the end, and its events are one per input syllable;
- **purity**: the same line matches the same way twice.

And one regression over the corpus, which is the figure §2 quotes:

- **gold against its own definition**: every hexameter and pentameter line in the headline sample is
  matched, and the share that matches is asserted to stay above 99.8%, so an edit to a definition fails
  the suite rather than the gate.

## 9. Decisions this note takes

1. **One type, named definitions, with references.** Feet, metra, colons, lines and stanzas are the same
   thing at different scales, and the corpus already distinguishes a stricter iambic by label rather
   than by parameter.
2. **A definition's level is derived from its expansion.** A stanza expands to more than one line end, a
   line to exactly one, a colon to none, and the loader enforces it.
3. **Matching is a bounded recursion with memoisation**, not a search over analyses, which is what lets
   a stanza be matched as a unit.
4. **The renderer emits the metronome string and a per-syllable event list**, because the string is
   portable and the Latin phenomena are not.
5. **A line may fail.** Unscannable is a reported outcome, not a licence to pick the nearest shape.
6. **Only hexameter, pentameter, their couplet and the two iambic senarii are defined here.** The other
   labels wait for M5, and the shapes above are what they will be written in.

## 10. Questions this raises

1. **Whether a stanza is matched as a unit.** The Alcaic stanza constrains its four lines jointly, and
   matching the stanza would use that; matching line by line would not, and would call a line legal
   whose stanza fails.
2. **Whether parameters are ever wanted.** `ia6g` is a separate definition because the corpus labels it
   separately. A tradition that varied a metron without naming it would need either a new label or a
   parameter on a definition, and only one of those fits this note.
3. **Whether the event list is complete.** It has kept, elided, prodelided, synised, shortened and
   hiatus. Resolution and diaeresis arrive with the comic meters at M5; anything else a rendering must
   explain needs a name now, because adding one later changes every stored scansion.
4. **Whether `.` is emitted after every word.** The proposal is yes, so the string renders the whole
   line; the alternative is to omit a break that falls outside a foot, which makes the string shorter
   and less informative.
5. **Whether the weight sequence a matcher sees may contain anceps.** The proposal is no: the decoder
   resolves an unknown weight to one of the two, and anceps belongs to templates. A matcher that
   accepted `x` would let an unanalysed syllable satisfy a position without the decoder pricing it.

