# M2 — quantity

**Status:** approved 2026-11-30 by the project lead, with the three rulings in §12 taken on the same
day, and the gate signed off on 2026-12-01 on the figures §10 records. Implements milestone M2 of [`docs/plan.md`](../plan.md) §6. The terminology and marking policy in
§3 are ruled in [ADR 0003](../decisions/0003-vowel-and-syllable-terms.md).

## 1. What M2 delivers

1. A canonical phonological key, so that a spelling as printed reaches the entry for the word it
   is, and so that two spellings of one word share an entry.
2. A lexicon whose entries give, for each nucleus of a word, the vowel lengths that the evidence
   licenses, each attached to the reading that licenses it — lemma, part of speech, grammatical
   tags — and the evidence itself.
3. A loader for two kinds of knowledge: rules stated by Allen, committed as data with their page
   citations, and a generated lexicon built locally from the Wiktionary index described in
   `~/code/wiktionary-latin`, never committed.
4. A morphology fallback, which derives a regular form's nuclei from a lemma and its principal
   parts when the form itself is not indexed.
5. A quantity module that, given a normalised word and one of its divisions, returns candidate
   vowel lengths per nucleus with costs, and derives each syllable's weight from vowel length and
   position.
6. A last-resort reading of gold, restricted to the positions where the meter cannot have
   determined the weight, as §6 describes.
7. The measurements that make the gate a number: lexicon hit rate, vowel-length accuracy where
   length is determinable, the ambiguity that survives the positional rules, and the macron
   ablation.

Not in M2: the meter, elision, prodelision, synizesis, hiatus, correption and iambic shortening as
decisions. Those change which letters are nuclei and which vowels are pronounced, so they belong to
`phonology` and the decoder at M3. M2 offers candidate lengths for the nuclei M1 produced and does
not decide the meter.

## 2. What the corpus actually contains

Every figure in this section was measured on 2026-11-30 from the artefact written by
`autoscanner build-gold` over `hypotactic_data_6_17_2025/`, the artefact whose `gold.jsonl` digests
to `5b443da823ef4bb7`.

**The unit is the syllable, and the source marks syllable weight.** 2,685,176 syllables over
1,178,345 words and 99,302 distinct word forms; 71,213 of those forms carry at least one macron.
716,518 syllables (26.6842%) carry one, and of those 694,079 are long, 22,309 elided, 99 short and
31 unknown. A mark that lands on a long syllable 96.87% of the time and on a short one 99 times in
716,518 is a weight mark, not a mark of vowel length.

**The marks are at their densest where weight is least informative.** 181,699 syllables stand at
the end of a line, where a dactylic verse admits either weight; 85,479 of them (47.04%) carry a
macron, and 85,462 of those are long, the remainder elided or unmarked and none of them short. Of
the macronised syllables:

| where the mark sits | syllables | share |
|---|---|---|
| open, at most one consonant following, not line-final, long | 410,968 | 57.36% |
| open, followed by two or more consonants | 25,167 | 3.51% |
| closed by a consonant in their own syllable | 172,480 | 24.07% |
| line-final, or not a long reading | 107,903 | 15.06% |

Only the first row can be evidence about a vowel, and even that row needs §6's corrections for
`h` and final `-m`. The other three rows, 305,550 syllables, say only that the syllable scanned
heavy, which for a syllable heavy by position is the coda and the next onset doing the work and for
a final one is the meter's choice.

**The quantity the lexicon has to supply is the hidden kind.** 121,432 syllables are open, unmarked
and long. Where such a syllable is followed by nothing but a single consonant, Allen's rule (p. 64)
makes its vowel long by nature and the source has not said so: those are the cases the lexicon exists
for. A syllable that is heavy by position hides its vowel's length, which is why a long vowel there
is called hidden.

**What the evidence outside the corpus can reach.** The Wiktionary index built from the kaikki.org
Latin extract holds 2,770,939 forms over 849,856 lemmas. Matched against the corpus vocabulary of
99,330 keys (99,302 forms, normalised as §6 normalises them):

| | types | share | tokens | share |
|---|---|---|---|---|
| one length reading | 63,592 | 64.02% | 814,141 | 69.09% |
| several readings | 11,409 | 11.49% | 303,898 | 25.79% |
| absent from the index | 24,329 | 24.49% | 60,290 | 5.12% |

The absent tail is names and rare forms: a quarter of the types but a twentieth of the tokens. The
several-readings figure is an upper bound, because some of it is spelling convention (`nōn` beside
`non`) rather than a difference of length, and because a form can carry two readings that agree on
every vowel.

**Lewis & Short adds the names, and marks shorts as well as longs.** The Perseus encoding of *A Latin
Dictionary* (1879) holds 51,596 entries and 71,910 Latin headwords, of which 58,027 carry a mark. Its
headwords state both lengths — `būcĭna`, `ăbȳdos`, `ăchaemĕnĭus` — which matters for two reasons: a
breve is direct evidence that a vowel is short, where Wiktionary's silence means only that it did not
say, and the dictionary is edited rather than collaborative. Matched against the 24,329 keys the
Wiktionary index leaves silent, it covers 1,593, of which 1,404 carry a mark: exactly the names and
compounds missing from the index. Its headwords are lemmas, so its full contribution arrives with the
morphology, which projects a lemma's lengths onto its inflected forms.

**Ambiguity is already the normal case in the lattice.** 27.0431% of word tokens have more than one
possible syllable count among their M1 candidates, and every medial `u` or `i`, every vowel pair and
every disputed coda is a further dimension. M2 does not close that; it narrows it.

## 3. Vowels are long or short, syllables are heavy or light

Allen keeps two properties apart throughout (*Vox Latina*, chs. 3–6), and this note adopts the
distinction as a rule of the project rather than a preference of style. A **vowel** is long or
short by nature. A **syllable** is heavy or light, and its weight follows from the vowel's length
where the vowel is known, and from position where the letters close it. The two are not
interchangeable: a syllable can be heavy because its vowel is long, or heavy because two consonants
follow, or light because a short vowel is followed by nothing but the next syllable's single
consonant.

The consequence for marking is the policy the project lead ruled on 2026-11-30 and ADR 0003
records. **M2 marks only vowels it is certain are long, and it marks nothing else.** A vowel whose
length cannot be established stays ambiguous. A syllable that is heavy by position never produces a
macron: in `patris` the first syllable is heavy if the division is `pat|ris` and light if it is
`pa|tris`, and the `a` is short by nature either way, so no division of that word can license a
mark. A test asserts the property directly — every macron the analyser emits traces to a long
vowel, never to a closed syllable.

M1 already carries the input distinction this rests on: `Letter.long` records that a printed vowel
carried a macron, and `Weight` records what the source says a syllable scans as. M2 consumes the
first as evidence and produces vowel lengths; it never reads the second as evidence about a vowel
except under §6's restriction.

## 4. Interface

The module is `quantity`. It sits between `orthography`/`syllabify`, which give it letters and
candidate divisions, and the lattice and decoder, which consume weights and their costs. It
performs no I/O in the analysis path: knowledge is loaded once into immutable objects.

```python
class Length(StrEnum):        # the property of a vowel
    LONG = 'long'
    SHORT = 'short'
    UNKNOWN = 'unk'           # the evidence is silent or conflicting

@dataclass(frozen=True, slots=True)
class Reading:
    """One licensed length for a word, with the reading that licenses it."""
    lemma: str
    pos: str                  # part of speech, as the source names it
    tags: tuple[str, ...]     # case, number, person, mood, tense ...
    lengths: tuple[Length, ...]   # one per vowel letter of the canonical key
    source: str               # 'lewis-short' or 'wiktionary', which sets its rank
    evidence: str
    provisional: bool = False

@dataclass(frozen=True, slots=True)
class Lexicon:
    """Form key to the readings that license a length for each of its vowels."""
    def readings(self, key: str) -> tuple[Reading, ...]: ...

@dataclass(frozen=True, slots=True)
class Weighting:
    """One way of weighting a division, with what it cost and what justified it."""
    lengths: tuple[Length, ...]       # one per syllable of the division
    weights: tuple[Weight, ...]       # heavy, light, elided as `model.Weight` names them
    cost: int
    rules: tuple[str, ...]

def weightings(
    word: NormalisedWord,
    division: Division,
    lexicon: Lexicon,
    rules: PositionRules,
    morphology: Morphology,
) -> tuple[Weighting, ...]: ...
```

`Length` is new and deliberately separate from `model.Weight`, which the artefact needs in the
source's own vocabulary. Where a length is `UNKNOWN`, both weights are offered at a cost, which is
how an undecidable vowel reaches the decoder without being guessed. `PositionRules` carries Allen's
positional statements as data with citations, in the form M1's `SyllableRules` established:
`knowledge/quantity/position.toml`, committed, every entry with its page and, where the corpus
corroborates it, its count.

The artefact may be built from the whole index by omitting the vocabulary, and for scanning text the
corpus never contained it should be: the corpus-restricted build exists so the gate is cheap and
reproducible, not because the product only needs those keys. Querying the index directly, read-only and
per word, is the alternative and probably the better one, since it cannot go stale; that choice is
recorded as open in the handoff and belongs before M3.

The generated lexicon is an artefact, not knowledge: it is built locally from the Wiktionary index,
recorded in a manifest with its source digest, and not committed. The licence is not the obstacle —
share-alike is acceptable for artefacts derived from a share-alike source, and the project's own data
already carries CC-BY-SA-4.0 — size is: the index is 375 MB, and a lexicon restricted to the corpus
vocabulary of 99,330 keys is about 26 MB as JSONL at an average of 267 bytes a key. The knowledge base
holds the rules; the artefact holds the vocabulary. If a distributable lexicon is ever wanted, the
restricted extract is the file to publish, and committing it is a decision to take when it exists.

## 5. Invariants

1. **A macron means a long vowel.** No weight, position, coda or metrical consideration can produce
   one. This is the invariant ADR 0003 makes testable, and it is checked over a corpus sample.
2. **Weight is derived once.** Given a vowel length and a division, the syllable's weight is computed
   in one place from the coda and the next onset, and nothing else may set it.
3. **Every weighting is attributable.** Each carries the rules that produced it: a lexicon reading
   naming its lemma and tags, an Allen rule naming its page, a morphological derivation naming its
   lemma and principal parts, or a gold reading naming its location.
4. **Unknown is a value, not a failure.** A vowel whose length the evidence leaves open is recorded as
   unknown and reaches the lattice as both readings, at a cost. Silence is never read as short.
5. **Ambiguity is counted, not hidden.** Two readings that disagree keep both candidates, and the
   measurement reports the share of vowels so divided.
6. **Determinism and purity.** The same inputs give the same weightings in the same order, and the
   analysis reads no global state.
7. **The lexicon is not built from the works it is measured on.** Every gate figure is taken on the
   held-out works of `splits/transfer.toml`, as M1 §13 established for the syllable rules.
8. **A weight belongs to a division.** No weighting is stated for a word in the abstract; every one is
   attached to the division that induces it, and the pair travels together into the lattice.

## 6. Algorithm

**The canonical key.** The key identifies the word, not its quantity: letters only, decomposed with
combining marks dropped, casefolded, `v` normalised to `u` and `j` to `i`. That is exactly the string M1
already calls `NormalisedWord.normalised`, and the same key the Wiktionary index uses, so no new
normalisation is introduced and the measurement in §2 is a measurement of the real key. The index
holds both `silva` and `silua`, and both reach one entry.

**Evidence order.** The order is ruled by the project lead and runs from the most local knowledge to
the least:

1. **The Wiktionary index**, which gives for the form a set of readings, each naming its lemma, part
   of speech, grammatical tags and the quantity-marked spelling.
2. **Lewis & Short**, whose headword states a length directly, long or short, and which fills the
   gaps the index leaves (ADR 0004; rank per ADR 0005).
3. **Morphology**, for a regular form neither dictionary lists: the lemma is found from the form's
   stem and the ending's paradigm, and the lengths come from the lemma's principal parts.
4. **Allen's rules**, where a class decides the vowel whatever the word: vowels before `ns` and `nf`
   are long (p. 65); before `nct` and `nx` long (p. 66); before `ps` long (p. 67); before
   `sc` long (p. 68); Lachmann's law lengthens a participle's stem vowel (p. 68); the vowel before
   `gn` is long (p. 71); before `r` plus a consonant it is long (p. 73); before a word-final `m` it
   is long (p. 74). `x` is not a vowel class: it stands for `k` in the coda and `s` in the onset of
   the next syllable, so it makes the syllable before it heavy by position; medial `z` likewise is
   pronounced double and makes position, while word-initial `z` is single (Allen pp. 45-46).
5. **Gold, restricted** as below.
6. **Unknown**, which is a value rather than a failure.

Each source costs what its rank says: Wiktionary 0, Lewis & Short 1, morphology 2, Allen's rules 2, a
printed macron 3, gold 3, and an unknown vowel 4. A disagreement is therefore two candidates at
different costs, and the cheaper one is the ranked source, which is what makes the precedence a
consequence of the ladder rather than a special case in the code.

**The restricted reading of gold.** A gold syllable is evidence about its vowel only when the meter
could not have made it heavy, which by Allen (p. 64) means the vowel is followed by at most one
consonant and the syllable is not at the end of the line. Within that restriction:

- a long reading licenses **long**, unless the syllable carries a licence mark in `raw_features`
  (`diastole` and its kin), in which case it licenses nothing;
- a short reading licenses **short**, unless a licence mark explains it (`bb`, `systole`,
  `correption`), in which case likewise nothing.

Four corrections to the count in §2 belong to the implementation of that test, and each is Allen's:
`h` makes no position (p. 43), so it does not close a syllable; a final `-m` makes position before an
initial consonant and elides before a vowel (p. 30), so `-m` is not an open syllable in the one case
and is not a consonant in the other; `qu` and `gu` count as one consonant (pp. 16–17, 25); and the
plosive plus liquid group is asymmetric — a light syllable there licenses **short** in both comedy
and dactylic verse, while a heavy one licenses **long** only in comedy and not in a compound (p. 64
n. 1), which the meter label on the line lets the rule see.

**What the measurement counts.** A reading states one length per normalised vowel letter, so the
measurement counts slots on the normalised form and no longer on the printed word (ADR 0008). A slot
that came from a printed `v` or `j` carries `unknown`, because the source said nothing about a vowel
there, and the division's `roles` decide which slots are nuclei. Aligning to the printed letter instead
rejects every reading of the 8,530 keys whose spelling contains a `v` or `j`, which scored 11,571
held-out vowels silent.

**Deriving weight.** One function, called once per syllable, takes the vowel's length and the
letters around it:

| condition | weight |
|---|---|
| the coda holds a consonant and the coda and the next onset amount to two between them, `x` and `z` counting as two | heavy, tagged `closed` |
| the coda is empty and two or more consonants open the next syllable | heavy, tagged `position` |
| the coda is empty and a stop with a liquid opens the next syllable | both, the light reading first |
| the vowel is long and nothing closes the syllable | heavy |
| the vowel is short and the coda and the next onset amount to at most one consonant between them | light |
| the vowel is unknown and nothing closes the syllable | both, at a cost |

Position applies to a syllable when its coda and the onset of the syllable after it amount to two
consonants. What follows can add to that count and can never take away from it, so a following
consonant can make a syllable heavy, and where the count stays below two the vowel's length decides.
At a word break the run that follows counts one consonant at most, however many stand at the head of
the next word, so no word-initial cluster counts for more than a single consonant would
(`knowledge/quantity/position.toml`, Allen pp. 64–65). `x` and medial `z` are never onsets in the
orthography; `x` stands for `k` in the coda and `s` in the onset of the next syllable and medial
`z` is pronounced double, so `ax|is` and `gaz|a` are heavy by position and `mine_quantities.py`
excludes a syllable before internal `x` or medial `z` from length evidence, while a word-initial
`z` counts as a single consonant across the word break.

**Costs.** Cost ranks the evidence and never removes a reading. A length taken from the lexicon
costs 0, one derived by morphology costs 1, one taken from an Allen rule costs 1, and one inferred
from gold costs 2. A vowel left unknown contributes two candidates, one heavy and one light, each at
cost 1, so that the meter may choose between them without the lexicon having guessed. The numbers are
a starting point for the gate to tune; the ordering is the claim that matters.

**Conflicts.** Readings are combined per nucleus. A length is **long** when some reading asserts long
and none asserts short, **short** symmetrically, and **unknown** when the readings disagree or none
speaks. Two readings that differ only in case, number or person are one reading for this purpose,
which is what keeps `mēnsa` and `mēnsā` apart while collapsing the six readings of `mēnsa` that agree.

## 7. Scope: the word, and the boundary it cannot see

Weight is a property of a syllable in a line, and the count that decides position includes the onset
of the syllable after it, which at a word break belongs to the next word and supplies at most one
consonant. M2 therefore computes weightings **per division of a word, for every syllable but the
last**. The final syllable is the one the word cannot settle, because the onset that follows it is
not known until the line is, and deciding it is the business of `lattice` and `phonology` at M3,
along with elision and prodelision, which remove the syllable entirely rather than weighting it.

This is the same boundary M1 §7 drew, and it is what makes the ruling in §3 coherent: gold's
line-final macra are the meter's choice, and M2 neither reads them nor produces anything like them.

**Division and weight are chosen together.** A division is not free of the weight it induces:
`patris` divides as `pat|ris`, which closes the first syllable and makes it heavy, or as `pa|tris`,
which leaves it open and light on a short `a`. M2 therefore states no weight without the division it
belongs to, and it never discards a division because its weight would be inconvenient; the two are
offered as a pair, and the choice between them is metrical. The policy that follows belongs to the
decoder at M3, and M2 is what makes it enforceable: a division whose induced weight cannot satisfy a
position of the template is inadmissible for that parse, so a line that must scan heavy-light cannot
be parsed as `pa|tris`, and a line that must scan light-light cannot be parsed as `pat|ris`. The
diagnostics say which of the two the parse used, in the same way M1 §5 requires the syllable-count
lever to be reported. Where a vowel's length is unknown the constraint is weaker by construction,
since both weights are available at a cost, and no division is excluded by ignorance alone.

**Not in M2.** Elision, prodelision, synizesis, hiatus and correption as decisions; the meter; the
lattice. Greek vowels are not marked, because the script already states them: η and ω are long and ε
and ο are short, while α, ι and υ are dichronous and stay unknown unless something else speaks. Those
lengths are carried through the normalisation so that weight, and therefore scansion, can use them, and no
macron is ever added to Greek text in output: the letters are the statement and the marking would
restate it.

## 8. Failure modes

Each is a named outcome, reported and counted, never a silent guess.

| condition | outcome |
|---|---|
| form absent from the index, morphology silent | all vowels unknown; both weights offered; counted in the `no_evidence` stratum |
| readings disagree on a vowel (`populus`, `mēnsa`) | both lengths kept as candidates, ambiguity counted |
| index entry carries both marks (`hī̆rsūta`) | treated as no reading, not as either length |
| printed macron disagrees with the lexicon | the lexicon wins, the disagreement is recorded with the word and counted, since the source's marks record weight rather than length |
| syllable heavy by position, vowel unknown | heavy regardless; the vowel stays unknown |
| word whose M1 lattice is empty | no weightings; the M1 note carries it |
| text merging two words | no key, no readings; M1's stratum carries it |
| Greek vowel other than η or ω, no other evidence | unknown; η and ω arrive long from the profile's normalisation |
| more than one weighting for a division | all kept, ranked by cost, the rank and the ambiguity reported |

## 9. Test plan

Unit tests, one per rule, each with the citation that justifies it and, where the corpus bears on it,
the count:

- **the key**: `silva` and `silua`, `cuius` and `cujus`, `iam` and `jam` reach one entry; macra are
  not part of the key;
- **a macron means a long vowel**: over a corpus sample, every emitted macron traces to a length
  asserted LONG, and no word whose first syllable is heavy only by position — `patris`, `axis`,
  `nox` — carries a mark anywhere;
- **the lexicon**: readings load with lemma, POS, tags and evidence; a form with two lemmas and two
  lengths yields two readings; a form whose six readings agree yields one weighting;
- **the vowel count is the normalised form's**: a word printed with `v` or `j` has a slot there which
  carries no length of its own, and the division decides whether that slot is a nucleus;
- **morphology**: a regular form absent from the index is derived from its lemma's principal parts,
  and an irregular one is not invented;
- **Allen's classes**: each of `ns`/`nf`, `nct`/`nx`, `ps`, `sc`, `gn`, `r` plus consonant, final
  `-m` lengthens its vowel, and the test names the page; `x` makes position, not a vowel class;
- **position**: a coda and the next onset amounting to two consonants make the syllable heavy, a
  coda of one needs a consonant after it to make position, a word break counts one consonant at
  most, `h` makes no position, `qu` and `gu` count once, `x` and `z` count twice, `x` and medial
  `z` are never onsets in the orthography, word-initial `z` is single, and a final `-m` closes
  before a consonant and does not before a vowel;
- **the asymmetric stop plus liquid**: a light syllable licenses short in both genres, a heavy one
  licenses long in comedy and nothing in hexameter;
- **the restricted gold rule**: a line-final syllable yields no evidence, an open non-final one does,
  a licence-marked syllable yields none;
- **unknown stays unknown**: a vowel with no evidence produces two weightings at equal cost, and the
  ambiguity count rises by one;
- **division and weight are one choice**: `patris` yields `pat|ris` heavy and `pa|tris` light, both
  present, and no weighting is produced without the division it belongs to. The metrical half of the
  test — that a heavy-light template admits only the first and a light-light template only the second
  — is written with the decoder at M3 and fails until then;
- **Greek lengths**: η and ω yield long, ε and ο yield short, α, ι and υ stay unknown, and no rendered
  Greek word carries a macron;
- **the Lewis & Short parser**: `būcĭna` yields long, short, short; an unmarked vowel is unknown and
  not short; a capitalised or hyphenated headword normalises to the key the analyser uses;
- **purity**: the same inputs give the same weightings, in the same order, twice.

The measurements themselves are commands, not fixtures:

```
autoscanner build-lexicon --index ~/.local/share/wikt/index.sqlite --vocabulary vocab.txt --out LEXICON
autoscanner quantity-coverage --artefact ARTEFACT --lexicon LEXICON --split held-out
autoscanner quantity-coverage --artefact ARTEFACT --lexicon LEXICON --macron-ablation
```

`vocab.txt` is the artefact's own vocabulary: every word of every line normalised with `normalise`, one key
per line, sorted. It is an input to the artefact and is recorded by digest with it, because a lexicon
whose vocabulary cannot be rebuilt cannot be reproduced even when its own digest is known.

## 10. Gate

The milestone gate from [`docs/plan.md`](../plan.md) §6, restated in the vocabulary of §3:

| | |
|---|---|
| lexicon hit rate | share of held-out tokens for which some reading exists: **95.1371%** of tokens and **85.4832%** of types, against 94.8230% and 84.8312% with the index alone |
| vowel-length accuracy | over vowels whose length gold determines under §6, and excluding the nuclei that are unambiguously diphthongs: **97.8468%** on the held-out works |
| ambiguity | **16.1155%** of spoken vowels divided |
| macron ablation | **no change to any figure**: the ablated run's JSON is byte-identical to the plain run's |
| attribution | every weighting names its lemma and part of speech, and no weighting names its source (ADR 0009); a sample of 29,246 words audited by hand, §10.1 |
| morphology | **123 of the 4,253 silent held-out types** gain a reading, and the derived readings are right on **87.5%** of the 16 vowels they speak for |

**What was measured.** Built 2026-12-01 from the whole Wiktionary index and the Perseus Lewis & Short,
over every key either source knows: 1,095,088 keys, 2,089,944 readings, 499,927,377 bytes, artefact
sha256 `a5c0b109b19456521381bd37b5ad5b54101f23c97cbcf8eb50261ef943ab92f5` (ADR 0007). The gold is the
artefact whose `gold.jsonl` digests to `5b443da823ef4bb7`. On the held-out works, 126,933 vowels are
determinable under §6 and not an unambiguous diphthong: 94,610 are right, 2,082 wrong, 11,665 silent
and 18,576 divided. Over the whole corpus with the morphology in force: 1,248,682 determinable,
931,170 right, 18,569 wrong, 113,013 silent and 185,748 divided — 98.0448% accuracy and 16.3584%
divided, on 95.1739% of tokens and 76.5852% of types. The morphology artefact holds 615 keys and 2,866
readings, sha256 `7a6abb0a36392fbcefc17f9e78a338d14c87a4707ad6fdf39fc197539945c29a`.

**What the two dictionaries do to each other.** ADR 0005 records the comparison and the ruling it rests
on: the index ranks, and the dictionary fills gaps. The figures it cites were measured on the
corpus-restricted artefact that ADR 0007 retired, so they are the evidence for a decision rather than a
gate figure, and the gate is the rows above.

**No threshold is fixed in advance.** The gate is a set of figures measured on this first full run and
now settled by the project lead on that evidence, because a threshold set before the first
measurement is a guess that can turn out to be unhittable, and a gate that cannot be met is not a
gate. The run that supplies the numbers, the artefact digest and the date is the one in §9.

No gate figure is quoted without the artefact digest and the date, as M1 §10 established.

### 10.1 The attribution audit

Every fortieth line of the artefact was analysed on 2026-12-01 — 29,246 words and 72,022 vowels — and
the cheapest weighting of each word's cheapest division was read against the evidence that produced
it. Every weighting carries at least one tag naming a source: a reading as `lemma:pos`, an Allen class
as `before:<letters>`, a printed macron as `macron`, the Greek script as `greek-letter`, or `unknown`.
The vowel-level shares over the sample are 92.48% from a lexicon reading, 5.22% unknown, 1.51% from a
printed macron, 0.51% from an Allen class and 0.01% from the Greek script. A printed macron is the only
stated evidence for 613 words, 2.10% of the sample, and the ablation run confirms that stripping the
text's marks changes no measured figure.

The weight tags over the sample are `closed` 12,867, `short-vowel` 10,511, `long-vowel` 9,391,
`unknown-vowel` 962, `position` 482, `muta-cum-liquida` 306 and `final-syllable` 29,245. The audit
found one defect, now fixed and covered by the test in §9: the measurement counted a word's vowels
from the canonical key rather than from the word as printed, which silenced every vowel of the 8,530
keys whose spelling contains a printed `v` or `j`. Both imprecisions are settled. A reading's tag still names only
its lemma and part of speech, by ruling: the lexicons are one oracle and no consumer learns which spoke
(ADR 0009). A diphthong's nucleus is tagged `diphthong` rather than `long-vowel`, because the weight
tag now reads the nucleus's kind ([`m2-syllable.md`](m2-syllable.md)).

## 11. Decisions taken in this note

1. **Macra in the source are weight marks, not evidence of vowel length**, and only the restricted
   reading of gold in §6 may use them (ADR 0003 and this note).
2. **Evidence order**: Wiktionary, Lewis & Short, morphology, Allen's rules, restricted gold,
   unknown (§6), which is the rank ADR 0005 rules on.
3. **Only certain long vowels are marked**; ambiguity is a value, and a heavy syllable never
   produces a mark (§3).
4. **No meter in M2.** Combining with metrical clues now would make the lexicon's figures a measure
   of the decoder and duplicate M3.
5. **Parts of speech and case are carried, not resolved.** Ambiguity of `mēnsa` against `mēnsā` is
   two readings, and the meter chooses.
6. **The lexicon is an artefact, the rules are knowledge.** Wiktionary-derived vocabulary is built
   locally, recorded by digest, and not committed; the licence permits committing it, and its size is
   the reason not to (§4).
7. **No gate threshold in advance.** The M2 figures are measured first and the thresholds fixed on
   that evidence (§10).
8. **Greek vowels are not marked.** The script states the length — η and ω long, ε and ο short, α, ι
   and υ dichronous and unknown — and the normalisation carries it for the weight computation, but no macron is
   added to Greek text in output (§7).
9. **Lewis & Short is a lexical source, and Wiktionary outranks it** (ADR 0004 for the source, ADR
   0005 for the rank). The dictionary fills gaps because Wiktionary indexes forms and it has lemmas.

## 12. Rulings taken on this note

All three were settled by the project lead on 2026-11-30, before implementation:

1. **No gate threshold in advance.** The figures are measured on the first full run and the thresholds
   fixed on that evidence, because a threshold guessed before the measurement may be unhittable.
2. **The lexicon stays out of the repository for reasons of size, not licence.** Share-alike is
   acceptable for anything derived from the index; the full index is 375 MB and a corpus-restricted
   extract about 26 MB, so committing one is a decision for when it exists.
3. **Greek lengths are used but not marked.** A normalisation may carry a length, so that η and ω reach the
   weight computation as long and ε and ο as short, and no macron is written on Greek text.
