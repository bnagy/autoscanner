# M3 — meters

**Status:** third draft, 2026-12-04, carrying the notation the experiments settled. This is the
first of two notes for M3; the decoder, the phonology decisions and the lattice comparison follow
once the shape here is settled, because everything downstream composes against it. The branch
`scanning-experiments` implements a scanner against an earlier hardcoded template and measures
99.29% agreement with gold on the Aeneid and 99.10% on Juvenal; this note states the format that
template moves into, and the scan does not yet read it.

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

## 3. The abstraction: named shapes that refer to each other

The unit of composition is not the foot. A dactylic hexameter composes from feet, an iambic senarius
from metra, a Horatian lyric line from colons and a stanza from lines, and the same label can demand
a different unit in different authors: the corpus distinguishes `ia6` from `ia6g` because Seneca's
metron is stricter than Plautus and Terence's. So this note does not define a type per level. It
defines one thing, a **named shape**, and lets the levels be a consequence of how far a shape
expands.

### 3.1 The expression language

A shape is one expression, and an expression is tokens separated by whitespace. A token is one of
seven things and there are no others: a component name, a weight literal `S`, `w` or `x`, a repeat
`name*n`, an alternative marker `|`, a required word end `#`, a forbidden word end `~`, or a line
end `;`. Adjacency concatenates, so `foot*4 fifth close` is five components in sequence and the
Anceps one-liner `(H_FOOT,) * 5 + (H_FINAL_FOOT,)` is the same statement.

The alphabet of a shape is deliberately not the alphabet of a rendering. A rendering writes `.` for
every word break and `|` for the end of a line, because it describes one verse; a shape writes `#`
and `;`, because it describes every verse the meter allows. Keeping the two apart is what stops a
template being read as a scansion, and a scansion as a template.

A price is named where it is used and its amount belongs to a profile, so a shape writes
`spondee@spondaic` rather than `spondee@10`. That is what lets one file describe the meter and
another describe a poet, and it is why the vector of amounts in §3.3 is not in this section.

### 3.2 Conventions, and their closed vocabulary

A shape says which weight sequences are legal. Everything else a meter does is a **convention**: a
property of the analysis, priced or merely recorded. A convention selects a part of the analysis
with a selector and states what it wants, and both halves come from closed sets, so a writer is
never inventing vocabulary:

| selector | attributes | values |
|---|---|---|
| `foot[n]` | `shape`, `end`, `break` | `dactyl`, `spondee`; `word`, `join`; `none`, `after-1`, `after-2` |
| `syllable[n]` | `weight`, `ends` | `S`, `w`; `vowel`, `m`, `consonant` |
| `word[n]` | `syllables`, `ends` | an integer; `vowel`, `consonant`, `enclitic` |
| `line` | `syllables`, `excess`, `dactyls` | an integer |
| `break[after:name]` | — | `present`, `absent` |

An index is an integer, `last`, `last-1`, or a range `1:4` read universally. Operators are `=`,
`!=`, `<`, `>`, `<=` and `>=`, joined by `and`, `or` and `not`. `line.excess` is how many syllables a
line has beyond the shape it would otherwise fill, and is zero when it fills one. A selector naming
a component the shape does not have is a load error rather than a silent no-op, which is what makes
the whole thing checkable instead of merely documented.

A convention is one of four kinds, and the kind decides what the matcher does with it. A `marker` is
recorded and never charged, because a spondaic line is 7.09% of the Aeneid and a price on it would
have the decoder invent dactyls. A priced convention carries `cost`, or `costs` keyed by the closed
values of the attribute it selected. A convention with `requires` states a condition the licence
depends on, which is how a hypermetric verse is distinguished from a merely overlong one. And a
convention may state `rung`, the outcome it produces, because a line that is reported needs a name
for what it is.

Every statement in the file carries `source`, and it is the only prose field. A count is given with
the date it was taken and a handbook claim with its page. A price marked `provisional` has not been
through a ladder and is a placeholder of the right order of magnitude rather than a measurement.

### 3.3 The file, for the two meters this note defines

```toml
[shape]
dactyl      = "Sww"
spondee     = "SS"
foot        = "dactyl | spondee"
fifth       = "dactyl | spondee@spondaic"
close       = "S x"
half_open   = "foot foot S"
half_closed = "dactyl dactyl x | foot foot x@loose_close"
hexameter   = "foot*4 fifth close"
pentameter  = "half_open # half_closed"
elegy       = "hexameter ; pentameter"

# Standing decisions about the analysis, each a closed choice, so no convention restates one.
[analysis]
enclitics   = "lean-left"        # lean-left | separate
prodelision = "lean-left"        # lean-left | separate
elision     = "consumes-break"   # consumes-break | leaves-break

[[convention]]
meter = "hexameter"
name  = "third-foot caesura"
when  = "foot[3].break = none"
cost  = "third_foot_caesura"

[[convention]]
meter = "hexameter"
name  = "spondaic line"
when  = "foot[1:4].shape = spondee"
marker = true

[[convention]]
meter = "hexameter"
name  = "hypermetric"
when  = "line.excess = 1"
requires = "syllable[last].ends = vowel|m"
cost  = "beyond_runs_on"
rung  = "beyond:runs-on"

[[convention]]
meter = "hexameter"
name  = "extra foot, closed"
when  = "line.excess > 1"
requires = "syllable[last].ends = consonant"
marker = true
reports = ["line.syllables", "line.longest"]

[[convention]]
meter = "pentameter"
name  = "final disyllable"
when  = "word[last].syllables != 2"
costs = "final_word"

[labels]
hexameter = "hexameter"
Hexameter = "hexameter"
pentameter = "pentameter"
elegy     = "elegy"
Elegy     = "elegy"
```

The amounts those names refer to live in a profile, and a profile is chosen per work: `default` is
the vector every comparable figure is taken at, and an author profile lists only the names it changes
and records which statement of the default it was written against. A fitted profile is a claim about
a poet rather than about Latin, so it is reported beside the default figure and never becomes the
gate.

### 3.5 What the branch implements of this section

`knowledge/meters/latin.toml` holds the hexameter, the pentameter and their couplet, and
`spike/shapes.py` expands a shape into the concrete readings it admits together with the offset at
which each component ends. A token is one component, so it contributes one bound, its own end: the
positions inside a component are not boundaries of the shape, and a metron written as several
positions still ends once. That is what makes a bound a boundary a reader can use. Expanding
`epode_ia3` gives bounds of four, eight and twelve syllables, one per metron, and a resolution
lengthens the metron it falls in rather than adding a boundary. `spike/meter.py` keeps that template,
rebuilds it when a run applies a profile, and hands it to the decoder. The amounts a shape names are
resolved from `knowledge/profile/default.toml` at the moment of expansion, which is why the profile
is applied before the meter is built.

The metron boundaries a scan used are therefore in its record, as `metra`: the count of syllables
each metron ends after, which is the template's bounds at the reading the line completed on.
`spike/iambic_gaps.py` draws its bars there and no longer recovers them from the weights. Measured
2026-12-13 on the Epodes with `spike/scan_iambics.py --shape epode`: all 366 records state their
metra, every trimeter states three and every dimeter two, and every bar the report draws ends a
metron. The agreement with gold is 338 lines of 366, with the last position of each verse free.

The dimeter's fourth position takes a resolution licence as the trimeter's does, because the corpus
resolves it at Epodes 2.62: `vidēre` is `vi|dē|re`, the lexicon states that `ē` long, and the
reading that fits the template is `w S w` followed by the fourth position filled by two shorts. The
licence is priced at `resolution_long`, so it fires only where the meter needs it.

The alternatives a record keeps are laid on the same column grid as the chosen parse and gold, so
that every row is compared at the same syllable positions. The grid is built word by word against
gold, a word's insertions being the widest any of the parses needs, so a parse that divides a word
into fewer syllables than another leaves a column blank rather than sliding the rest of the line
along: `he|ju|la|ti|o` and `he|i|u|la|ti|o` share the columns the longer division needs. The bars
are the line's recorded metra, drawn at the same columns on every row, so a variation whose own
metra would end elsewhere still lines up with the chosen reading.

The syllable texts a record carries are the division's, and they spell the role the division chose:
a `u` or `i` read as a consonant is printed `v` or `j`, which is how the corpus itself spells a
consonantal `u` and, almost always, a consonantal `i` (`vir` 1,990 times and `uir` never; `jam`
9,591 times against `iam` 31). The `u` of `qu` stays `u`, because it is
the second half of the digraph and not a consonant of its own. The record has to say this because
the audit prices the role: measured 2026-12-12, 165 of the Epodes' 366 records print a consonantal
`u` or `i` and 5,156 of the Aeneid's 9,896, across the cheapest parses and their alternatives.

An anceps is a position that admits either weight, and the heavy reading claims more than the meter
does, so the Epodes' shapes price it at the first and third metra of the trimeter and the first metron
of the dimeter: those first elements are written `S@anceps_heavy_* | w` rather than `x`. The amount
is a token, so the light reading is the cheaper of two parses that are otherwise equal; the claim is
in the score rather than in a tie-break, the names are per position so a profile can tune one
without the others, and the amounts are fitted like any other. The dimeter's second metron, the
trimeter's second metron and the close are left as `x`: gold fills the dimeter's second anceps heavy
166 times in 183, measured 2026-12-12, and the trimeter's second anceps heavy 102 times in 165
aligned lines, measured 2026-12-20, where unpricing it gained three Epodes lines without a loss. The
plain `ia` shapes, and so the senarius, price nothing, because Seneca fills the metron's first
element with a spondee often enough that the same preference would cost 553 of 8,510 lines.
Measured 2026-12-12, the priced positions took the Epodes' agreement from 323 of 366 to 330,
`quālis` at 2.41 among them, where the heavy `lis` now costs a point more than the light one and
gold takes the light.

The word ends a shape states are read: `#` asks for one at the offset where it stands, `~` refuses
one, and either may be priced inline, `#caesura` taking the profile's `caesura` amount. The offsets a
component states are shifted into the coordinates of the whole line when the component is placed, so
a caesura written inside a metron lands where the metron puts it. The decoder carries the offsets at
which the line's words end and charges a parse that gets a stated break wrong, once, on the reading of
the template the line completed on. What is still on paper is the `[[convention]]` table and its
selectors above: no shape names `@third_foot_caesura` and no line pays for a weak caesura or a long
final word, because those are stated as conventions rather than in the shape. Measured 2026-12-13 on
the Epodes with `spike/scan_iambics.py --shape epode`: the fifth-position caesura is kept by 168 of
the 183 trimeters and paid for by the other 15, and a run charging nothing for a break agrees with
gold on the same 338 lines.

### 3.4 What the shapes are held to

A file is not a definition unless it reaches the corpus. Expanding `hexameter` gives 16 weight
strings with the line-final anceps free and 32 once it is spent — the 64 readings of §2 count the
fifth foot as free, so pricing the spondaic fifth is exactly what takes 64 to 32 — and `pentameter`
gives 4. Every one of the 16 arrangements of feet 1–4 is attested in both the Aeneid and Juvenal.
Of the Aeneid's 9,896 lines, 9,810 fall in the free language and the 86 that do not are its 23
spondaic fifths and the 63 lines that do not walk as six feet at all; of Juvenal's 3,878, the 35 that
fall outside are exactly its spondaic fifths. Measured 2026-12-04.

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

1. **A shape states a regular language.** A shape is a finite set of patterns over positions
   and references, so matching is a bounded recursion and never an unbounded search.
2. **References resolve, and a shape is not recursive.** A shape that refers to itself, or a
   cycle of references, is a load error. Nothing needs it and it would make matching exponential.
3. **The last position of a line is anceps.** The corpus admits either weight in that position and
   marks it half the time; a shape that fixed it would be contradicted by the corpus.
4. **A shape is a claim about the language and carries its source**, the two in §2 citing the
   handbook description and the count that corroborates it.
5. **A label maps to at most one shape.** The corpus spells labels inconsistently — `Hexameter`
   and `hexameter`, `Elegy` and `elegy` — and the mapping normalises that once, here.
6. **A line is legal under the shape the source declares**, never under one we chose, because a
   scanner can make any line legal by relabelling it (plan §5).
7. **A line may fail.** No shape licenses every line, and a line that matches none is reported as
   unscannable rather than forced into the nearest shape.
8. **The rendered string is portable and the events are not.** Nothing in the string names a Latin
   phenomenon; everything Latin is in the events.
9. **A price is named in the shape and given by a profile.** The file says that a spondaic fifth
   foot costs something and the profile says how much, so that a meter and a poet are separate
   files and a figure is always reported at a named profile.
10. **A marker is recorded and never charged.** A spondaic line is 7.09% of the Aeneid and a price
    on it would have the decoder invent dactyls to avoid a construction the poet chose.
11. **A line is reported at the highest rung it reaches.** The rungs are `whole`,
    `whole:alternative`, `beyond:runs-on`, `fragment`, `beyond:closed` and `nothing`, and only the
    last is a failure. A fragment is a structure the corpus declares rather than a line the
    scanner could not read: the Aeneid has 57 and Juvenal none, which is a fact about the Aeneid.


## 6. Algorithm

**Load.** Reading the file splits every shape into tokens, checks that a literal token is one of `S`,
`w` and `x`, and resolves every name against the names given. A name that resolves to nothing, a
cycle, or an entry with no expression is a load error naming the file and the entry. The loader also
computes, for each shape, how many line ends it expands to and the shortest and longest syllable
sequence it admits; the first classifies it as a colon, a line or a stanza, and the second lets a
matcher fail early on a line that is far too short. Two further checks belong here because they turn
a convention from prose into code: every selector must name a component the shape it applies to
actually has, and every statement must carry a source. A price name used in a shape must have an
amount in every profile that is loaded, and a profile that names an amount for a price no shape uses
is a load error rather than a silent typo.

**Match.** A matcher is handed a shape's name and the weights of the line's syllables, and returns
the highest rung of the ladder the line reaches: `whole` when a shape consumes it, `whole:alternative`
when the shape that consumes it used a priced component, `beyond:runs-on` when an extension's
condition holds, `fragment` when the line is a proper prefix of a shape, `beyond:closed` when it is
longer than any shape and cannot run on, and `nothing` when no shape reaches even its first position.
Descent tries each alternative in turn; a position consumes one weight if it admits it, and a name
recurses. Because references are acyclic and expansions are fixed, memoising on the pair of shape and
offset keeps the work proportional to the line's length times the number of shapes, which is the
property that lets a stanza be matched as a unit.

The ladder is not a courtesy to the corpus. A dactylic fragment is a verse that stops, and the
Aeneid's 57 of them are headings, lacunae and source defects, so reporting them as failures would
lost the only information they carry. `nothing` is therefore a claim about the file or the text
rather than a verdict on the line: either a meter is undefined or the line's opening cannot be a
verse at all, and the report prints the line and its first syllables so the difference is visible.

**Report.** A match carries the span each shape consumed, so the caller can say which colon or foot
filled which syllables and can render §4's string and events from the same path. A fragment carries
the shape it truncates and the number of positions left unfilled. A line with no match reports the
furthest position any attempt reached, which makes the failure readable, and every priced convention
a line paid is named in its record.

## 7. Failure modes

| condition | outcome |
|---|---|
| a label has no shape | counted as `no_definition`; the line drops out of the legality metric |
| a name resolves to nothing | load error, naming the file and the entry |
| shapes refer to each other in a cycle | load error; matching would not terminate |
| a token is neither a weight, a name, a repeat nor one of `|`, `#`, `~`, `;` | load error |
| a convention selects a component its shape does not have | load error |
| a statement has no source | load error |
| a price name has no amount in a loaded profile | load error |
| a profile prices a name nothing uses | load error, because it is a typo |
| the line is a whole shape | `whole`, and every word has a position |
| the line is a shape plus one syllable that ends in a vowel or `m` | `beyond:runs-on`, priced |
| the line is longer than any shape and cannot run on | `beyond:closed`, recorded with its count and longest token |
| the line is a proper prefix of a shape | `fragment`, with the shape and the positions unfilled |
| no shape reaches the line's first position | `nothing`, printed with the opening syllables |
| an `elided` syllable | not in the weight sequence, because the decoder removed it |
| an `unk` syllable | it fills any position, at a cost the decoder prices |
| a shape matches more than one way | every match is returned, ranked by the decoder |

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

1. **One type, named shapes, with references.** Feet, metra, colons, lines and stanzas are the same
   thing at different scales, and the corpus already distinguishes a stricter iambic by label rather
   than by parameter.
2. **A shape's level is derived from its expansion.** A stanza expands to more than one line end, a
   line to exactly one, a colon to none, and the loader enforces it.
3. **Matching is a bounded recursion with memoisation**, not a search over analyses, which is what lets
   a stanza be matched as a unit.
4. **The renderer emits the metronome string and a per-syllable event list**, because the string is
   portable and the Latin phenomena are not.
5. **A line may fail.** Unscannable is a reported outcome, not a licence to pick the nearest shape.
6. **Only hexameter, pentameter and their couplet are defined here.** The two iambic senarii and the
   other labels wait for M5, and the shapes above are what they will be written in. The iambic pair
   is three lines in this notation but their metra are not measured yet, and an entry without a
   source is a load error, so they wait for the run rather than sitting here with a citation that
   cannot be given.
7. **The expression language and the vocabularies are closed.** A token is a name, a weight, a
   repeat, an alternative, a break or a line end, and a convention selects with a fixed set of
   attributes and values, so a writer composes rather than invents. This is the canonical format
   for the branch until a later note says otherwise.
8. **A price is named in the shape and given by a profile**, so that a meter and a poet are
   different files and every figure is reported at a named profile. The default profile is the
   figure a gate is measured at; an author profile is reported beside it and never replaces it.
9. **A marker is recorded and never charged, and the ladder grades a line rather than passing it.**
   The Aeneid has 57 fragments and Juvenal none, which is a fact about the Aeneid, and a spondaic
   line is 7.09% of it, which is a fact about hexameter.

## 10. Questions this raises

1. **Whether a stanza is matched as a unit.** The Alcaic stanza constrains its four lines jointly, and
   matching the stanza would use that; matching line by line would not, and would call a line legal
   whose stanza fails.
2. **Whether parameters are ever wanted.** `ia6g` is a separate shape because the corpus labels it
   separately, and the closed selector vocabulary gives a convention a way to reach into a shape
   without a parameter. A tradition that varied a metron without naming it would still need either
   a new label or a parameter, and only one of those fits this note.
3. **Whether the event list is complete.** It has kept, elided, prodelided, synised, shortened and
   hiatus. Resolution and diaeresis arrive with the comic meters at M5; anything else a rendering must
   explain needs a name now, because adding one later changes every stored scansion.
4. **Whether `.` is emitted after every word.** The proposal is yes, so the string renders the whole
   line; the alternative is to omit a break that falls outside a foot, which makes the string shorter
   and less informative.
5. **Whether the weight sequence a matcher sees may contain anceps.** The proposal is no: the decoder
   resolves an unknown weight to one of the two, and anceps belongs to templates. A matcher that
   accepted `x` would let an unanalysed syllable satisfy a position without the decoder pricing it.

