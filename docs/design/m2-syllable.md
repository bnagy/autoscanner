# M2 — the syllable type

**Status:** implemented 2026-12-01, from a note approved the same day by the project lead. Revises the `Length` placement of
[`m2-quantity.md`](m2-quantity.md) §4 and §6, and the division helpers described in §3 of
[`m1-orthography-syllabification.md`](m1-orthography-syllabification.md), under the ruling recorded in
[ADR 0006](../decisions/0006-quantity-belongs-to-the-nucleus.md).

## 1. What this changes, and why now

A syllable is currently three conventions rather than one thing. `syllabify.Division` is a tuple of cut
indices, `syllables()` turns that into strings, and the parts are computed on demand: `_nuclei` returns
the vowel index and a diphthong flag per syllable, `_coda_and_onset` returns two strings, and
`mine._onset` does its own version of the second for the miner. Quantity is attached to a letter, so a
diphthong — a nucleus of two letters that is long as a unit — has to be handled by forcing a length
(`_reading_lengths`), excluded from the measurement (`measure_quantity`), mislabelled in the weight tags
(`long-vowel` for a nucleus whose letters are individually unknown), and recognised from a hardcoded
eight-pair set (`DIPHTHONGS`) that agrees with neither the profile nor the division.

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
    rules: tuple[str, ...]       # what the nucleus's length and the weight rest on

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
   rule can make it short.
2. **The kind follows the division.** A nucleus is a diphthong exactly when the division put two
   adjacent vowel letters in one syllable, and the cost that division paid for the grouping is the
   lattice's business, not the nucleus's. The profile prices `eu` and `ei` at 1 rather than 0 because
   the corpus divides them more often than it joins them, and the joined readings are still the ones
   that make `Orpheus` two syllables and `Achilleus` three; a rule that asked the profile for a verdict
   would throw those readings away.
3. **Quantity belongs to the nucleus.** `Length` appears nowhere else in the analysis: not on a letter,
   not on a syllable, and not on a weighting except through its syllables.
4. **`Letter.long` is evidence, not a conclusion.** It records what the text printed, and a nucleus
   takes its length from it only through the evidence ladder of
   [`m2-quantity.md`](m2-quantity.md) §6, at the cost that ladder assigns.
5. **Weight is derived once, in `weight_of`.** Nothing else may set a syllable's weight, and the tag
   that comes back names what decided it, which is `diphthong` where the nucleus is one.
6. **A syllable's parts are nullable at the ends and never in the middle.** An onset may be empty, a
   coda may be empty, and a nucleus never is; a span with no vowel is not a syllable and is counted
   rather than returned.
7. **The artefact is unchanged.** A reading states one length per vowel letter, because it cannot know
   the division; the grouping into nuclei happens in `structure`.
8. **Determinism and purity.** The same word, division, lengths and rules give the same syllables in
   the same order, and no function here reads global state.

## 4. Algorithm

**Build the nuclei.** The division carries `roles`, one per letter, because the lattice resolves whether
an open `u` or `i` is a glide or a nucleus and two readings that differ only there share the same cuts:
the cheaper resolution survives the lattice's deduplication, so the cuts alone cannot say which was
taken. For each syllable span the onset is the letters before the first letter whose role is `vowel`,
the coda is the letters after the last, and the nucleus is what remains. A span with no vowel role is
not a syllable. A nucleus of one vowel letter is a `VOWEL`; a nucleus of two adjacent vowel letters
is a `DIPHTHONG`, because the division joined them and paid the profile's price for doing so. The
profile is not consulted again here, and must not be: its costs price a grouping in the lattice, and
they do not classify the result.

That distinction is what keeps the Greek names working. `Orpheus` has two divisions, one of two
syllables (`or|pheus`) and one of three (`or|phe|us`), and the two-syllable reading exists only because
the lattice may join `eu` at the profile's cost of 1. `Achilleus` has twelve divisions over three and
four syllables, and `cui` and `huius` have both a monosyllabic and a longer reading. A rule that
declared a nucleus a diphthong only where the profile charges nothing would reject every one of those
joined readings, which is the ambiguity the meter is there to settle.

**Give each nucleus a length.** A diphthong is `LONG` with the evidence `diphthong`. A single vowel
takes the length at its ordinal from `lengths`, which the caller built either from a lexicon reading or
from the rule path, and keeps that source's evidence string.

**Derive the weight.** `weight_of` applies the table in [`m2-quantity.md`](m2-quantity.md) §6: a
nucleus whose coda and following onset amount to two consonants between them is heavy and tagged
`closed`, one with an empty coda and two consonants after it is heavy and tagged `position`, a long
nucleus with nothing closing it is heavy, a short one with at most one consonant following is light,
an unknown one offers both at a cost, and the word's last syllable is unweighted. A diphthong's
nucleus is long, so it takes the long row and the tag names the diphthong rather than the vowel.

**Assemble the weighting.** A weighting is the tuple of syllables for one division under one assignment
of lengths, with the costs summed and the tags collected, and it is what the lattice and the decoder
consume at M3.

## 5. Failure modes

| condition | outcome |
|---|---|
| a syllable span holds no vowel | not a syllable; counted as `empty_nucleus` and the division is skipped |
| a span holds three or more vowels | the division is rejected, since the grouping should have cut it |
| a reading does not cover a nucleus's ordinal | that nucleus is `UNKNOWN` with evidence `no_reading` |
| a nucleus is two vowel letters the division did not join | impossible: the span defines the nucleus |
| a nucleus holds two vowels that are not adjacent | the division is malformed; counted as `split_nucleus` and rejected |
| the word is Greek and the vowel is dichronous | `UNKNOWN`, as the profile states |
| the syllable is the word's last | `UNKNOWN` weight with the tag `final-syllable` |
| a diphthong whose coda and following onset amount to two consonants | heavy by both routes, tagged `closed`, since position is the stronger statement |

## 6. Test plan

Unit tests, one per rule, each stating its own evidence:

- **the parts**: `pat|ris` gives onset `p`, nucleus `a`, coda `t`; `pa|tris` gives onset `tr`, nucleus
  `a`, coda empty; `a|mo` gives an empty onset on the first syllable;
- **the diphthong**: `sae|uae` gives two nuclei of kind `DIPHTHONG`, each `LONG`, tagged `diphthong`;
  `sa|e|uae` gives three nuclei, the first two single vowels with whatever length the reading states;
- **the Greek names keep both readings**: `or|pheus` and `or|phe|us` both survive, the first with `eu`
  as a diphthong and the second with `e` and `u` as separate nuclei; `Achilleus` keeps its three- and
  four-syllable readings, and `cui` keeps its monosyllabic one, even though the profile prices `eu` and
  `ei` at 1 and everything else by default;
- **the length is the nucleus's**: a reading of `rosa` states short and short, and the syllables carry
  those lengths on their nuclei while `Letter.long` stays false;
- **a macron is evidence**: `rōsa` yields a long first nucleus through the text evidence at its cost,
  and no nucleus takes a length from a weight;
- **the weight table**: a coda and a following onset amounting to two consonants is heavy, an
  empty coda with two consonants after it is heavy, a long nucleus open is heavy, a short one open
  is light, an unknown one offers both at a cost, and the last syllable is unweighted;
- **position beats quantity**: a diphthong whose coda and following onset amount to two
  consonants is heavy and the tag says `closed`;
- **the nullable ends**: a word of one syllable has an onset and a coda, either of which may be empty,
  and no syllable is returned without a nucleus;
- **the miner agrees**: `mine._onset` is gone and the mined onsets are read from the syllable type, with
  the mined table byte-identical to the one committed today;
- **the measurement reads nuclei**: `measure_quantity` maps a gold syllable to the nucleus in the same
  position and scores the same vowels as before, with the held-out figures unchanged;
- **purity**: the same inputs give the same syllables, in the same order, twice.

**Measured 2026-12-01.** The gate moved, and by less than the earlier estimate: held-out
determinable vowels fell from 126,621 to 126,218 and accuracy rose from 98.1211% to 98.2630%, with the
corpus-restricted artefact. The v/j normalisation (ADR 0008) then moved them again, to 126,933 and
97.8468%. The regression that matters is that the syllable counts did not move: every sampled word kept
the same lattice under both spellings. Every division the lattice offers
today must still be offered, with the same syllables, because a count that changes is a defect in the
change rather than a new measurement. The gate figures themselves are expected to move in one place:
the measurement excludes diphthong nuclei from its denominator, and today it recognises a diphthong
from a hardcoded eight-pair set rather than from the syllable. 789 held-out syllables carry two vowels
whose pair is outside that set, 543 of them currently scored, so the exclusion grows when the kind comes
from the division. That is a correction, and the figures are re-recorded with it rather than matched to
the old ones.

The old set also loses data that the type recovers: a joined pair it does not recognise, such as the
`ui` of `cui`, is treated as a single nucleus holding the second vowel, so the first vowel's length is
silently dropped. The note's `structure` keeps both letters and the nucleus owns them.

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
4. **The kind follows the division, not the profile's cost.** The lattice prices a grouping and the
   syllable reports what was chosen; asking the profile again would reject the joined readings that
   `Orpheus`, `Achilleus` and `cui` depend on, and the hardcoded `DIPHTHONGS` set is deleted with it.
5. **The weight tag names the diphthong**, so a trace can say why a syllable is heavy without
   pretending a vowel is long.
6. **Gold's `Syllable` keeps its name.** Renaming the source's record would touch the artefact reader
   and every test for no gain in meaning.

