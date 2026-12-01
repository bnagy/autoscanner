# M2 — the syllable type

**Status:** draft for review, 2026-12-01. Revises the `Length` placement of
[`m2-quantity.md`](m2-quantity.md) §4 and §6, and the division helpers described in §3 of
[`m1-orthography-syllabification.md`](m1-orthography-syllabification.md), under the ruling recorded in
[ADR 0006](../decisions/0006-quantity-belongs-to-the-nucleus.md).

## 1. What this changes, and why now

A syllable is currently three conventions rather than one thing. `syllabify.Division` is a tuple of cut
indices, `syllables()` turns that into strings, and the parts are computed on demand: `_nuclei` returns
the vowel index and a diphthong flag per syllable, `_coda_and_onset` returns two strings, and
`mine._onset` does its own version of the second for the miner. Quantity is attached to a letter, so a
diphthong — a nucleus of two letters that is long as a unit — has to be handled by forcing a length
(`_reading_lengths`), excluded from the measurement (`measure_quantity`), and mislabelled in the weight
tags (`long-vowel` for a nucleus whose letters are individually unknown).

This note makes the syllable a type, moves `Length` onto its nucleus, and derives weight in one place.
The reasons for doing it now rather than after M3 are that the decoder consumes these types, that the
clitic splitter and the morphology both return lengths that have to land somewhere, and that a later
milestone's rhyme calculation needs nucleus identity, nucleus kind, coda and onset as properties rather
than as helpers that disagree with each other.

## 2. Interface

The type belongs to `quantity`, which already owns `Length` and `Weight`. `syllabify` stays what it is,
a statement about where cuts may fall, and gains no dependency on quantity.

```python
class NucleusKind(StrEnum):
    """What kind of nucleus a syllable has."""
    VOWEL = 'vowel'          # one vowel letter
    DIPHTHONG = 'diphthong'  # two letters that are long as a unit

@dataclass(frozen=True, slots=True)
class Nucleus:
    """The nucleus of one syllable, with the quantity that belongs to it."""
    letters: str                 # normalised, e.g. 'a' or 'ae'
    places: tuple[int, ...]      # letter indices in the word
    ordinals: tuple[int, ...]    # each letter's place among the word's vowels
    kind: NucleusKind
    length: Length               # long, short or unknown; a diphthong is always long
    evidence: str                # what decided the length

@dataclass(frozen=True, slots=True)
class Syllable:
    """One syllable of a division, with its parts and its weight."""
    onset: str                   # may be empty
    nucleus: Nucleus
    coda: str                    # may be empty
    weight: Weight               # derived, never assigned by hand
    cost: int
    rules: tuple[str, ...]       # what decided the weight

def structure(
    word: NormalisedWord,
    division: Division,
    lengths: Sequence[tuple[Length, str]],
    rules: PositionRules,
) -> tuple[Syllable, ...]: ...

def weight_of(
    nucleus: Nucleus, coda: str, next_onset: str, final: bool, rules: PositionRules
) -> tuple[Weight, int, str]: ...
```

`structure` is the only function that knows how a division, a set of per-vowel lengths and the position
rules combine into syllables. `lengths` carries one `(Length, evidence)` pair per vowel letter of the
word, which is what both a lexicon reading and the rule path already produce; `structure` groups them
into nuclei using the ordinals, so a diphthong takes the kind rather than a length from either letter.

`weight_of` is the one place a weight is computed, and it is a pure function of a nucleus, a coda, the
next syllable's onset and whether the syllable is the word's last. `weightings` becomes a loop over
length assignments that calls `structure` and sums the costs; the lattice at M3 consumes
`tuple[Syllable, ...]` directly.

The last syllable's weight stays `UNKNOWN`, as [`m2-quantity.md`](m2-quantity.md) §7 requires, because
its weight depends on the first consonant of the following word.

## 3. Invariants

1. **A diphthong is long by nature.** Its kind settles its length, and no reading, macron or position
   rule can make it short. A nucleus of two letters that the profile does not join is two nuclei, not
   one, and the division has already said which it is.
2. **Quantity belongs to the nucleus.** `Length` appears nowhere else in the analysis: not on a letter,
   not on a syllable, and not on a weighting except through its syllables.
3. **`Letter.long` is evidence, not a conclusion.** It records what the text printed, and a nucleus
   takes its length from it only through the evidence ladder of
   [`m2-quantity.md`](m2-quantity.md) §6, at the cost that ladder assigns.
4. **Weight is derived once, in `weight_of`.** Nothing else may set a syllable's weight, and the tag
   that comes back names what decided it, which is `diphthong` where the nucleus is one.
5. **A syllable's parts are nullable at the ends and never in the middle.** An onset may be empty, a
   coda may be empty, and a nucleus never is; a span with no vowel is not a syllable and is counted
   rather than returned.
6. **The artefact is unchanged.** A reading states one length per vowel letter, because it cannot know
   the division; the grouping into nuclei happens in `structure`.
7. **Determinism and purity.** The same word, division, lengths and rules give the same syllables in
   the same order, and no function here reads global state.

## 4. Algorithm

**Build the nuclei.** For each syllable span, the onset is the letters before the first vowel, the coda
is the letters after the last vowel, and the nucleus is what remains. A span whose remainder is empty
is not a syllable. The nucleus is a diphthong when it is two adjacent letters that the profile joins at
cost 0, which is the same test the division used to make the cut; otherwise it is a single vowel.

**Give each nucleus a length.** A diphthong is `LONG` with the evidence `diphthong`. A single vowel
takes the length at its ordinal from `lengths`, which the caller built either from a lexicon reading or
from the rule path, and keeps that source's evidence string.

**Derive the weight.** `weight_of` applies the table in [`m2-quantity.md`](m2-quantity.md) §6: a
nucleus whose syllable is closed is heavy, one followed by two or more consonants is heavy, a long
nucleus with nothing closing it is heavy, a short one is light, an unknown one offers both at a cost,
and the word's last syllable is unweighted. A diphthong's nucleus is long, so it takes the long row and
the tag names the diphthong rather than the vowel.

**Assemble the weighting.** A weighting is the tuple of syllables for one division under one assignment
of lengths, with the costs summed and the tags collected, and it is what the lattice and the decoder
consume at M3.

## 5. Failure modes

| condition | outcome |
|---|---|
| a syllable span holds no vowel | not a syllable; counted as `empty_nucleus` and the division is skipped |
| a span holds three or more vowels | the division is rejected, since the grouping should have cut it |
| a reading does not cover a nucleus's ordinal | that nucleus is `UNKNOWN` with evidence `no_reading` |
| a nucleus is two letters the profile does not join | two nuclei, which means the division was misread; rejected |
| the word is Greek and the vowel is dichronous | `UNKNOWN`, as the profile states |
| the syllable is the word's last | `UNKNOWN` weight with the tag `final-syllable` |
| a diphthong in a closed syllable | heavy by both routes, tagged `closed`, since position is the stronger statement |

## 6. Test plan

Unit tests, one per rule, each stating its own evidence:

- **the parts**: `pat|ris` gives onset `p`, nucleus `a`, coda `t`; `pa|tris` gives onset `tr`, nucleus
  `a`, coda empty; `a|mo` gives an empty onset on the first syllable;
- **the diphthong**: `sae|uae` gives two nuclei of kind `DIPHTHONG`, each `LONG`, tagged `diphthong`;
  `sa|e|uae` gives three nuclei, the first two single vowels with whatever length the reading states;
- **the length is the nucleus's**: a reading of `rosa` states short and short, and the syllables carry
  those lengths on their nuclei while `Letter.long` stays false;
- **a macron is evidence**: `rōsa` yields a long first nucleus through the text evidence at its cost,
  and no nucleus takes a length from a weight;
- **the weight table**: closed is heavy, two consonants following is heavy, a long nucleus open is
  heavy, a short one open is light, an unknown one offers both at a cost, and the last syllable is
  unweighted;
- **position beats quantity**: a diphthong in a closed syllable is heavy and the tag says `closed`;
- **the nullable ends**: a word of one syllable has an onset and a coda, either of which may be empty,
  and no syllable is returned without a nucleus;
- **the miner agrees**: `mine._onset` is gone and the mined onsets are read from the syllable type, with
  the mined table byte-identical to the one committed today;
- **the measurement reads nuclei**: `measure_quantity` maps a gold syllable to the nucleus in the same
  position and scores the same vowels as before, with the held-out figures unchanged;
- **purity**: the same inputs give the same syllables, in the same order, twice.

The regression that matters is that the M2 gate does not move. The measurement is re-run over the
held-out works and the whole corpus after the change, against the lexicon artefact in force, and the
figures are compared with [`m2-quantity.md`](m2-quantity.md) §10; any difference is a defect in the
change rather than a new measurement.

## 7. What does not change

The artefact schema, the profile format and the knowledge files are untouched. Gold's
`model.Syllable` keeps its name and its fields: it is the source's record of a syllable, quoted rather
than derived, and the analysis type is a different thing that happens to share a word. The two are kept
apart by their modules, and a caller that needs both imports them explicitly.

`Length` and `Weight` keep their names and their meanings, and `syllabify` keeps its interface: cuts
in, spans and strings out.

## 8. Decisions this note takes

1. **The type lives in `quantity`**, because it owns `Length` and `Weight`, and `syllabify` gains no
   dependency on the analysis.
2. **`structure` is the only builder and `weight_of` the only place weight is computed.** A consumer
   that needs a part reads it from the syllable rather than recomputing it.
3. **A diphthong's kind settles its length.** The forced-length special case is deleted rather than
   moved.
4. **The weight tag names the diphthong**, so a trace can say why a syllable is heavy without
   pretending a vowel is long.
5. **Gold's `Syllable` keeps its name.** Renaming the source's record would touch the artefact reader
   and every test for no gain in meaning.

