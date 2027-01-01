# M1 — orthography and syllabification

**Status:** approved 2026-11-29 by the project lead, with the three rulings in §11 taken as
recommended. Implements milestone M1 of [`docs/plan.md`](../plan.md) §6. Amended 2026-11-30 with §14:
Greek script is read by transliteration, under [ADR 0002](../decisions/0002-greek-script.md). Signed
off 2026-11-30 by the project lead on the figures in §10, the Greek stratum in §14 included.

## 1. What M1 delivers

1. An orthography module that reduces a word as printed to the letters that carry syllable
   structure, reversibly, recording every character it normalised or dropped.
2. A variant grammar as knowledge-base data: which spellings are equivalent, so that text
   written in another orthographic tradition reaches the same analysis. The rules are data,
   not code.
3. An orthography detection report: what an input text does with `u`/`v`, `i`/`j`, digraphs,
   macra and editorial marks, measured rather than asserted.
4. A syllabifier that returns every division of a word that is legal under the rules, each with
   spans into the original text, ranked, and bounded in number.
5. A coverage measurement against gold, so that the gate is a number rather than an opinion.
6. An orthography detection report: what an input text does with `u`/`v`, `i`/`j`, digraphs,
   ligatures, macra and characters outside the alphabet, measured rather than asserted.
7. A miner that counts the rules over one half of the pre-registered transfer split, so that the
   gate can be measured on works the rules have never seen.
8. A Greek orthographic profile and the character handling behind it, so that a word printed in
   Greek script is divided rather than set aside (§14).

Not in M1: syllable weights, and every decision that depends on quantity — elision, hiatus,
synizesis, position, meter, feet. M1 produces divisions and nothing else. Where a hiatus or a
synizesis reading would change a division, M1 offers it as a candidate and does not choose it,
so a division says where one syllable ends and the next begins, but not how either syllable
weighs, and not what a following word does to the last of them.

## 2. What the corpus actually contains

Every figure in this section was measured on 2026-11-29 from the artefact written by
`autoscanner build-gold` over the export in `hypotactic_data_6_17_2025/`, the same artefact whose
counts reconcile with the source (2,722 poems, 181,821 lines, 1,178,345 words, 2,685,176
syllables). These are the facts the design has to answer to, and several of them are not what a
Latinist would guess from a clean textbook text.

**Macra are present, on half the words.** 596,008 words (50.6%) carry at least one vowel with a
macron: `ī` 192,896, `ō` 161,448, `ē` 146,266, `ā` 138,521, `ū` 72,411 and `ȳ` 1,310 times, plus
uppercase forms. The signed text is therefore partly quantity-marked, and that marking is
evidence for M2. M1 must carry it through rather than discard it, and must not treat it as
decoration: a macron on the first element of a vowel pair rules out reading that pair as a
diphthong.

**Orthography is classical but not uniform.** Consonantal `u` and `i` are written `v` and `j`
(`v` 96,397, `j` 19,594 occurrences: `quamvīs`, `ferventia`, `vaccae`, `levat`), while `u` and
`i` remain for vowels. Case is mixed: 96,126 words begin with a capital. Digraphs are written
out, never as ligatures: there is no `æ` or `œ` anywhere in the corpus.

**The character inventory is 164 symbols, and not all of them are Latin.** Greek script appears
in 132 words, mostly quotations and titles. Editorial apparatus appears too: the dagger `†` in
33 words, single angle brackets in 300, and typographic quotes and dashes. 147 words contain
no letter at all (`...`, `—`), and 12 words carry no syllables at all.

**Syllable counts are small.** Of 1,178,345 words: 254,063 have one syllable, 469,392 two,
343,583 three, 96,319 four, 13,811 five, 1,020 six, and 145 have seven or more. The long tail is
real but short: the longest legitimate forms are names such as `Amphitryōniadēs` at seven
syllables, and a handful of longer entries are several words run together by the source
(`allēgāssemaliquemadhocnegōtium`), which the reader already flags when their letters do not
match their syllables.

**Division is context-free once the text is correctly tokenised.** Gold marks 89,421 syllables
as elided, and not one of them has empty text: elision changes what is pronounced, not where the
syllable boundary falls. Of those, 89,408 are the last syllable of their word. The remaining 13
are all inside words whose text merges two or more words (`secūtaest`,
`quīcumqueest,istevidētur,`, `flāgitiafaceretē!haectēadmittere`), where prodelision leaves the
elided syllable in the middle of the printed token. No legitimate word has its division changed
by its neighbours, and the 13 exceptions are tokenisation defects rather than prosody. This is
the measurement that settles the scope question in §7.

**Vowel sequences are the main source of alternatives.** Gold places 143,169 syllable boundaries
between two vowels, and 138,712 of those are not digraph boundaries at all: `ia` 26,952, `iu`
13,283, `iō` 10,188, `ea` 9,294, `ui` 7,414, `iē` 6,653, `iā` 6,632 and so on. 132,653 words
(11.3%) contain at least one such boundary. A syllabifier that assumes adjacent vowels form one
nucleus would be wrong on an eighth of the corpus, and one that assumes they never do would be
wrong on the digraphs. Nucleus formation is where the candidate lattice comes from.

**Digraphs are not one behaviour but two.** Where a sequence usually read as a diphthong stands
inside one syllable, and where a boundary falls inside it, gold gives: `ae` 57,334 against 731,
`au` 19,945 against 107, `oe` 4,499 against 625, `eu` 3,701 against 4,148, `ei` 475 against 3,157.
So `ae`, `au` and `oe` are diphthongs that are occasionally divided, while `eu` and `ei` are
divided more often than not, because `ei` is mostly the genitive `-eī` written as two vowels
(`meī`, `deī`, `Rōmuleīs`) and `eu` is mostly not a diphthong at all (`deus`). A profile that
treated "digraph" as a single class would rank the corpus's own analysis second for
`deus` and `meī`. The reading cost is therefore set per digraph from these counts.

**`u` and `i` between vowels are the one undecided site, and the spelling is not allowed to decide
it.** Where one of `u`, `i`, `v` or `j` stands between two vowels, gold reads it as a consonant or a
vowel as follows: `v` consonantal 29,784 against vocalic 11, `u` vocalic 92 against consonantal 1,
`j` consonantal 3,408 against vocalic 215, `i` vocalic 1,966 against consonantal 688. Those figures
describe what the corpus does; they are not how the analysis works. Once the letters are normalised,
`u` and `v` are the same letter and so are `i` and `j`, and the decision is taken from context
alone, so that a word is analysed identically whether the text writes `silvae` or `siluae`,
`cuius` or `cujus`, `Troia` or `Troja`. Aggregated over both spellings the count favours the
consonantal reading at this site — 29,785 to 103 for `u`, 4,096 to 2,181 for `i` — and that is what
the ranking uses. It is also the one place where the *number* of syllables in a word is not fixed by
its letters, so the lattice branches over syllable count here and not only over placement. 2,745
words (0.23%), over 445 distinct normalisations, contain such a site.

**What length by position actually requires.** A syllable is long by position when a short vowel is
followed by two consonants, other than a mute before a liquid, or by a double consonant; the length
is due in part to the first of the consonants standing in the same syllable as the vowel. A single
consonant closing a syllable does not lengthen it, and in a final syllable the consonant belongs to
the next word if that word begins with a vowel (Allen and Greenough §11.b and notes). This matters
here because it is the rule M2 will implement, and it is easy to state wrongly: "closed syllable"
is not the criterion, and neither is "a consonant follows the vowel".

**Muta cum liquida is dominated by one reading.** A stop followed by a liquid stands at the head
of a syllable 43,729 times and is split across a boundary 1,520 times. The splits are almost
entirely `bl` (853) and `br` (438), with `dl` (141) and `dr` (82) behind them, which is the
signature of prefix boundaries such as `ab-luō` and `red-luō` rather than of a general licence.
Both readings must be offered; the single-onset reading is the one to rank first.

**Clusters that are indivisible in practice are indivisible in fact.** No gold boundary falls
inside `qu` or `gu`: zero occurrences.

**Enclitics are attached, and staying attached is the corpus convention.** 47,222 words end in
`-que`, against 42 occurrences of `que` standing alone as a token. Elision applies to the final
syllable of `-que` exactly as it would to a word end, which is consistent with the finding above
that division does not depend on the neighbour.

**Punctuation is attached to words and stays with the syllable it follows.** A comma appears in
114,633 words, a full stop in 64,610, a colon in 15,065, a question mark in 14,375, a semicolon
in 13,347; 6,489 words contain an apostrophe and 16 contain a hyphen. In 574 words the syllable
texts differ from the word text only in punctuation; in 13 they differ in letters, which is the
`SOURCE_DEFECT` condition already recorded in the artefact and already excluded from the
headline metric sample.



## 3. Interface

Three modules, flat, beside the existing `model`, `corpus`, `evaluate` and `splits`:
`text.py`, `orthography.py` and `syllabify.py`. Flat rather than packages because each is one
job, and the existing layout has no package except `corpus`.

```python
@dataclass(frozen=True, slots=True)
class Letter:
    """One letter of a word, with where it came from.

    ``source`` records the character as printed, which the orthography report needs and
    which makes the normalisation reversible. Nothing in the analysis reads it: ``u`` and ``v``
    behave alike, and so do ``i`` and ``j``, so that a word is analysed the same way
    whichever spelling the text uses.
    """
    char: str          # normalised: lowercased, v->u, j->i, macra removed
    long: bool         # the source vowel carried a macron
    source: str        # the character as printed, for the report and for reversibility
    start: int         # offset into Word.text
    end: int

@dataclass(frozen=True, slots=True)
class NormalisedWord:
    """A word reduced to the letters that carry syllable structure."""
    surface: str                          # the word exactly as the corpus prints it
    letters: tuple[Letter, ...]
    dropped: tuple[tuple[str, int], ...]  # character, offset, for everything not a letter
    profile: str

@dataclass(frozen=True, slots=True)
class Division:
    """One legal division of a word."""
    cuts: tuple[int, ...]   # letter indices where a new syllable begins; ascending, never 0
    cost: int               # 0 for the ranking the corpus prefers
    rules: tuple[str, ...]  # rule names used, in order, for attribution

@dataclass(frozen=True, slots=True)
class WordLattice:
    """Every division of one word that the rules allow."""
    word: NormalisedWord
    divisions: tuple[Division, ...]  # least cost first
    notes: tuple[str, ...]           # truncation, empty lattice, dropped characters
```

`Division.syllables` is derived from the cuts, and `spans(word, division)` returns each
syllable's `(start, end)` in `Word.text`, so every syllable points back into the printed word and
the spans tile it without gaps or overlaps.

Functions:

```python
def normalise(text: str, profile: OrthographyProfile) -> NormalisedWord
def divisions(word: NormalisedWord, rules: SyllableRules) -> WordLattice
def syllabify(word: Word, profile: OrthographyProfile, rules: SyllableRules) -> WordLattice
def spans(word: NormalisedWord, division: Division) -> tuple[tuple[int, int], ...]
```

Both KB objects are loaded once and passed in, so the syllabifier is pure and can be tested
without a file system.

**Knowledge base layout.** `knowledge/orthography/classical.toml`,
`knowledge/orthography/medieval.toml`, `knowledge/syllabify/latin.toml`. Every entry carries a
`source` field and the loader refuses to start without one, as ruling C2 requires. An entry whose
justification is the project lead's judgement rather than a published description carries
`provisional = true` and is counted in the report, as ruling C4 requires.

```toml
# knowledge/orthography/classical.toml
[profile]
name = "classical"

[[normalise]]
from = "v"
to = "u"
source = "the corpus spells consonantal u as v, 96,397 occurrences, 2026-11-29"

[[normalise]]
from = "j"
to = "i"
source = "the corpus spells consonantal i as j, 19,594 occurrences, 2026-11-29"

[[nucleus]]
letters = "ae"
kind = "diphthong"
cost = 0
source = "stands inside one syllable 57,334 times against 731 boundaries inside it, 2026-11-29"

[[nucleus]]
letters = "ei"
kind = "separate"
cost = 0
source = "is divided 3,157 times against 475 times standing inside one syllable, 2026-11-29"
```

```toml
# knowledge/syllabify/latin.toml
[boundary]
muta_cum_liquida = "single_onset_first"   # 43,729 against 1,520 in gold
source = "counted in gold, 2026-11-29"

[[indivisible]]
letters = "qu"
source = "no gold boundary falls inside qu"

[[onset]]
letters = "str"
source = "attested word-initially"
```

The rules list legal onsets rather than illegal ones, because the set of onsets is short and
closed while the set of illegal clusters is neither.

## 4. Invariants

These hold for every input, and the test plan asserts each of them over the whole corpus rather
than over examples.

1. **Reversibility.** `Word.text` is recoverable from a `NormalisedWord`: the letters carry their
   source character and their offsets, the macra are recorded per letter, and everything else
   appears in `dropped` with its offset. No character is lost without being named.
2. **Spelling invariance.** The lattice depends on the normalised letters and not on how they were
   written: rewriting `u`↔`v` or `i`↔`j` anywhere in a word leaves its divisions identical, in the
   same order and with the same costs. This is a correctness condition, not a convenience, because
   accuracy on a text that does not distinguish the pairs must equal accuracy on one that does.
3. **Tiling.** For any division, `spans` covers every letter exactly once, in order, and the
   concatenation of the syllable texts equals the concatenation of the letters.
4. **One nucleus per syllable.** Every syllable contains exactly one nucleus under the profile's
   nucleus rules, and no syllable is empty.
5. **Determinism.** The same word and the same KB yield the same divisions in the same order.
   No dependence on hash order, locale, or the order words were seen in.
6. **Completeness before ranking.** Ranking assigns costs; it never removes a division the rules
   allow. The only removal permitted is the lattice bound, and a truncated lattice says so in
   `notes`.
7. **Boundedness.** A lattice carries at most 64 divisions. No word in the corpus reaches the
   bound under the rules proposed here; the control exists so that a rule error cannot produce an
   unbounded search at M3.
8. **Attribution.** Every division names the rules that produced it, so a wrong division can be
   traced to a rule rather than to a black box.
9. **Purity.** `normalise` and `divisions` perform no I/O and read no global state.

## 5. Algorithm

**Normalisation.** Casefold, then normalise `v` to `u` and `j` to `i`, keeping the printed character in
`Letter.source` for the report and for reversibility but never reading it in the analysis; strip any
punctuation, quotation marks, editorial brackets and dagger into `dropped`; record a macron as
`Letter.long` and remove it from the letter. Two things are deliberately not normalised: digraphs
(`ae` stays two letters, and becomes one nucleus by rule rather than by rewriting, so that a
hiatus reading remains available) and geminates (`ss` stays two letters, because a doubled
consonant bears on the weight of the syllable before it, which is M2's business). Greek script is
transliterated to Latin letters, through a profile of its own, when a word is printed in it; §14
gives the table and the reasoning.

**Nuclei.** Each maximal run of vowels is partitioned into nuclei from left to right, and at every
site both readings are offered. `qu` and `gu` are a single consonant whose `u` is not a nucleus, and
no gold boundary falls inside either in 1,178,345 words. The profile's reading for a vowel pair
costs 0, and the profile is not uniform: `ae`, `au` and `oe` default to one nucleus while `eu` and
`ei` default to two, each figure taken from the counts in §2. The other reading costs 1: a digraph
may stand as two nuclei, which is hiatus or synizesis written one way, and a non-digraph pair may
stand as one nucleus, which is synizesis. A macron on either element raises the cost of the digraph
reading, since a long vowel does not begin a diphthong in Latin; this is what separates `āera` from
`aestās`.

A `u` or `i` standing between vowels is the case where the syllable count itself is at stake, and it
is decided by context and by the corpus's aggregate behaviour, never by the letter that was printed.
Both readings are offered, the consonantal one first at 29,785 to 103 for `u` and 4,096 to 2,181 for
`i`, so `siluae` and `silvae` both give `sil|uae` first, the `l` closing the first syllable and the
`u` opening the second as a semivowel. The vocalic reading follows at cost 1 and yields `si|lu|ae`.
Gold itself has `sil|vae` 107 times, `si|lu|ae` at Epodes 13.2 and `sil|u|ae` at Odes 1.23.4, so the
first is covered at cost 0 and the second at cost 1; the third is not generated at all, because
onset maximisation puts `l` with the following vowel and only the coda is disputed, and one word of
1,178,345 is a tolerable price for a rule that behaves the same whatever the spelling. The lattice
therefore never reads whether the corpus printed `u` or `v`, because a division may take the letter
either way, and the record puts the distinction back: a `u` or `i` a division read as a consonant is
printed `v` or `j` (m3 §3.3). What a word *begins* with does read the spelling, because an elision
stands at the word's edge: a word printed `j` or `v` begins with a consonant whatever its first
letter normalises to, and reading `jējūnae` by the rules for `i`-spelled words would offer an
elision before a consonant.

What the lattice guarantees is completeness in the sense that matters: gold marks 2,675 synizesis
and keeps most vowel pairs apart, and both analyses stay reachable without either being assumed.

**The sites that can change the syllable count.** Only four things add or remove a syllable in a
Latin word, and M1 owns three of them:

| lever | effect | where |
|---|---|---|
| a `u` or `i` between vowels read as a vowel | +1 | §5 above, cost 1 alternative |
| a vowel pair read as hiatus rather than as one nucleus | +1 | this section, cost 1 alternative |
| a vowel pair read as synizesis or a diphthong | −1 | this section, the cost 0 reading |
| elision or prodelision of a final syllable | −1 | `phonology`, at M3 |

A cost is a ranking and never a prohibition (invariant 6). The meter is what decides: if a template
needs another syllable at a position, a cost 1 reading that supplies one is the only way to satisfy
it, and the decoder takes it. Cost ordering matters only where two readings both parse, and then
the corpus's majority convention is the better guess. The consequence to keep in view is that these
four levers are the whole of the analyser's freedom over syllable count, which is why the decoder's
diagnostics have to report which lever each line used: a parser that satisfies a template by
reaching for a lever on every line has found a way to be right for the wrong reason.

**Boundaries.** Between two nuclei a single consonant begins the second syllable, and a consonantal
`u` or `i` counts as a consonant for that purpose, which is how `sil|uae` puts `l` in the coda and
`u` at the head of the next syllable. That is Allen's second rule (*Vox Latina*, 2nd edn, 2004,
p. 89): "a single consonant between vowels belongs to the following syllable", giving an open
syllable, *pe-cus, po-tus*.

A cluster is shared according to Allen's first rule (p. 89): "of two or more successive consonants,
at least the first belongs to the preceding syllable", so *pec-tus* and *pāc-tus* are closed and
*ān-nus* is closed by the first of its double consonants. How much of the cluster closes the
syllable is a further choice that Allen explicitly declines to fix — "these rules do not necessarily
mean that the division between syllables takes place at exactly these points" — so the KB records
what the corpus does with each cluster, and falls back to the longest attested onset for a cluster
the corpus has never shown. §6 explains why that licence is the whole basis of the metric.

A plosive plus a liquid may go either way (Allen, pp. 89–90): *pāt-ris* closes the first syllable,
*pā-tris* does not. Allen records that the spoken language and early verse preferred the whole
group with the following syllable, that dactylic verse admitted the split in imitation of Greek
models, and that a compound divides the group whenever grammar divides it — *ab-lego*, *ab-ripio*,
even in Plautus. Both readings are emitted, the whole group first at 43,729 to 1,520, which is the
corpus's own preference and also Allen's for connected speech. `f` plus a liquid is the doubtful
case: Allen treats the quantity as common either way and cites *re-fringo* and *Rufras*, so those
entries carry both readings without a strong default.

**`gn` and `mn`, and the letters that wait for a rewrite.** `g` before `n` is the velar nasal, so
`gn` is [ŋn] and heads a syllable as one unit (Allen, pp. 23ff.). Allen's first rule would close the
syllable before it, and the corpus does not: it divides `ma|gnus` 11,809 times against 87 for
`mag|nus`, and `mn` likewise. The corpus is followed here, because a nasal plus nasal is one onset
in the phonology Allen describes, and the reading that closes the syllable stays in the lattice at
cost 1 for the quantity module to use. `x` and `z` are the opposite case: `x` stands for `cs`
(Allen, p. 45), and `z` is the voiced fricative [z] taken from Greek, pronounced double in
intervocalic position and always making position there while remaining single initially (Allen,
pp. 45-46). The syllable before either is closed and the letter stays in the leftmost syllable
without the spelling being touched — `lax|is`, `gāz|a`. `x` stands for `k` in the coda and `s` in
the onset of the next syllable, so it stays in the leftmost syllable and is never offered as an
onset; medial `z` is never offered as an onset either, while a word-initial `z` remains a single
onset from the inventory. Gold reads both letter-wise and mostly open, `x` 8,940 against 3,331, so
this is where the analyser departs from the annotation on purpose; §7 records the departure and §10
what it costs.

**The intervocalic `i`.** A single consonantal `i` written between vowels stands for a double
consonant, so the syllable before it is closed: `ai|io`, `mai|ior`, `Troi|ia`, `ei|ius`, `hu|ius`
(Allen, *Vox Latina*, 2nd edn, 2004, pp. 38-39, "the avoidance of single intervocalic i"). The spelling
is not touched; the written `i` is one letter, and the syllabifier treats it as a consonant whose first
half closes the preceding syllable and whose second heads the next. The rule is an option in the
lattice, not a forced reading: the written `i` stays ambiguous, the consonantal branch takes the
double at cost 0, the vowel branch keeps the old division at cost 1, and a coda `i` weighs the
syllable heavy wherever the consonantal branch places it in the coda
(`knowledge/quantity/position.toml`). The `u` before a vowel that belongs to `qu` or to the
labiovelar `ngu` is a consonant of the onset, so the `i` of `pinguia` is its own syllable's vowel
and the syllable stays light. Allen states three exceptions: the compounds of *iugum* (`bi-iugis`,
`quadri-iugis`), where the `i` is single and the preceding vowel light; the compounds of *iaciō*
(`abiciō`, `coniciō`, `ēiciō`, `iniciō`, `obicio`, `reiciō`, `subiciō`, `disiciō`), where the
first `i` is the consonantal half of the original double `ii` and closes the prefix (`ab|i|ci|ō`),
which the weightings read with the unwritten consonantal `i` in the prefix coda; and the vocalic
`i` of the names (`Gāius`, `Deianira`, `Achāia`, `Trōius`, `Dārīus`), where the `i` is a vowel and
joins neither neighbour. The final `i` of the endings `-ēī`, `-āī` and `-iī` is a vowel by its
position at the end of the word. The exceptions are stated on the word, so a general rule does not
re-divide them.

**Ranking.** Cost is the number of departures from the corpus's preferred reading, so the corpus
convention costs 0, the alternative costs 1, and a division needing two alternatives costs 2. Cost
is additive and comparable across words, which is the property M3's decoder needs.

**Complexity.** Nucleus partitioning and boundary placement are both linear in the length of the
word, and the lattice is the product of the choices at each site. The bound in invariant 7 caps
that product; the measured distribution of lattice size is part of the gate report.
**Detection report.** Before anything is analysed, `autoscanner orthography-report` describes what
a text is written in: how often `v` and `j` appear against `u` and `i`, whether digraphs are
written as two letters or as ligatures, whether `ae` is written `e`, how much of the text carries
macra, and which characters fall outside the profile's alphabet, with counts and examples. The
report is a description, not a decision: it does not choose a profile or rewrite anything, and it
is emitted beside any coverage or scansion output so that a reader knows which orthographic
tradition the input is in. It is also how the medieval profile is validated once real medieval
text exists, because it measures the difference between the text in hand and the corpus the rules
were written from.



## 6. Coverage

A gold word is **covered** when the gold division appears among the candidates. The comparison is
on letters: strip punctuation from both sides, case-fold, normalise `u`/`v` and `i`/`j`, ignore macra.

That the division is a candidate rather than a decision follows Allen (*Vox Latina*, 2nd edn, 2004,
p. 89), who says of his two rules that "these rules do not necessarily mean that the division
between syllables takes place at exactly these points, but they are adequate for all practical
purposes". What the rules fix is whether a syllable is open or closed, which is quantity; the exact
boundary is not fixed by the evidence, so an analyser that insisted on one would be claiming more
than the philology does. The metric therefore reports the count separately (§10), and the lattice
keeps the boundaries that the ranking does not choose.

Comparing letter strings rather than boundary offsets is not a weakening. The two definitions
agree on every word whose syllable texts spell its word text, which is 1,177,758 of 1,178,345
words (99.9502%); the 587 that differ split into 574 where only punctuation differs, on which
offsets and letters agree once punctuation is stripped, and 13 where letters differ, which are
`SOURCE_DEFECT` and excluded from the sample. Letter comparison is chosen because it is what the
corpus encodes and because it is indifferent to where a comma was placed.

Covered in the denominator: every word of a line in the headline metric sample, including the
words printed in Greek script, which are read by transliteration (§14) and reported as their own
stratum. A word whose lattice is cut at the bound of 64 divisions stays in the denominator and is
measured against the divisions that survived; if gold is not among them the word is a miss, because
a scanner that offers only those 64 has failed on it. Excluded and reported as their own strata,
never silently dropped: the 147 words with no letter, the 12 with no syllable, the 13 words whose
letters do not spell them, and the 3 words whose text carries a word space. A further stratum is
reported without being excluded: the 30 words of eight syllables or more, which are mostly several
words run together and are the likeliest place for a division to fail.

Four figures are reported, always together, and two of them are pairs that must not be confused.
**Coverage** is the share of gold words whose division appears among the candidates. **Syllable
count available** is the share whose gold count appears among the candidates; this is a statement
about the lattice, not about the analysis, because whenever gold's division is present its count is
present too, so it is bounded below by coverage and on its own says almost nothing. **Syllable
count cheapest** is the share where the cheapest candidate has the gold count, which is the count
the analyser would report with no meter to guide it. **Top-1** is the share where the cheapest
candidate equals the gold division. Counting syllables is genuinely open: 859,251 word tokens
(72.9569%) have one possible count in their lattice and 318,501 (27.0431%) have more than one, measured
on 2026-11-30, so the interesting number is the cheapest one, not the available one.


## 7. Scope: the word lattice, not the line lattice

M1 emits one lattice per word and stops there. The argument is the measurement in §2: division
does not depend on the neighbours, since all 89,408 elided syllables that are word-final keep
their text and the 13 exceptions are words that are not single words. What the neighbour changes
is the *weight* of the final syllable and whether it is pronounced at all, and both of those
belong to later modules — elision, prodelision, hiatus and final position to `phonology`,
weights to `quantity`, composition across boundaries to `lattice`.

Two consequences follow, and both are visible in the interface rather than hidden in it. First,
`-que` is not split off: the enclitic stays in the word, as the corpus prints it 47,222 times
against 42 separate tokens, and its final syllable behaves as a word end. Second, a word whose
text merges two words cannot be divided, because a single division of a non-word is not a fact
about Latin; it produces a lattice with a note and is counted in its own stratum.

This is only safe because the corpus was measured. Had elision changed divisions, the word
lattice would have been the wrong unit and M1 would have had to compose across boundaries now.

**Deferred within the scope of division.** Nothing. `x` stands for `cs` (Allen, p. 45), and `z` is
the voiced fricative [z], double in intervocalic position and single initially (Allen, pp. 45-46),
so the syllable before medial `x` or `z` is closed and they are divided as the two sounds they stand
for without rewriting the letters: `lax|is`, not `la|xis`, and `gāz|a`, not `gā|za`. `x` and medial
`z` are never offered as onsets in the orthography; a word-initial `z` remains a single onset. The
spelling is not rewritten, because phonetic conversion is a stage of its own and division only needs
to know how many consonants are present. Gold reads both letter-wise, putting `x` with the following
syllable 8,940 times against 3,331 and `z` in all 149 cases, so this is where the analyser knowingly
departs from the annotation: neither medial reading is offered, and the effect on top-1 is in §10.

## 8. Failure modes

Each of these is a named outcome with a note on the lattice, never an exception thrown at a
caller and never a silent guess.

| condition | outcome |
|---|---|
| no letters after normalisation (`...`, `—`) | empty lattice, note `no_letters`, counted in its own stratum |
| a script the analyser has no profile for | empty lattice, note `non_latin_script`; Greek has a profile and is read (§14) |
| no vowel in the letters (`†`, `st`) | empty lattice, note `no_nucleus` |
| more than 64 divisions | the 64 cheapest kept and the word measured against them, note `truncated`, count reported; gold outside the 64 is a miss |
| a stop plus liquid | two divisions, single onset first |
| a vowel pair | two divisions at every site, profile reading first |
| text merging two words | lattice produced, note `merged_word` |
| macron on a consonant, combining marks, unexpected diacritic | character dropped into `dropped` with its offset, note `unexpected_mark` |
| a syllable with no letters, as the source writes `['cōn','se','qu','']` | the reader's `SOURCE_DEFECT` flag applies; M1 does not attempt repair |


## 9. Test plan

Unit tests, one per rule, with the corpus count that justifies each rule in the docstring:

- normalisation: case folding, `v`/`j` normalising, macra extraction, the printed character kept but
  not read, punctuation and bracket dropping, offsets into the original text, reversibility;
- spelling invariance: the lattice for a word is identical after rewriting `u`↔`v` and `i`↔`j`,
  asserted for a fixture set that includes `silvae`/`siluae`, `cuius`/`cujus`, `Troia`/`Troja` and
  `iam`/`jam`, and as a property over every word type in the artefact;
- nuclei: digraphs, non-digraph pairs, a macron on the first element, `qu` and `gu`, synizesis
  as the alternative reading;
- boundaries: single consonant, legal onset maximality, stop plus liquid both ways, and the
  ranking that puts the corpus convention first;
- the invariants of §4 as property tests over a sample of 5,000 words from the artefact, with a
  full-corpus run available as a slow test.

Targeted fixtures, taken from the corpus rather than invented, each with the division gold gives it
and the reason it is hard: `Aenēās` → `Ae|nē|ās,` (digraph at the start of a word, macron on the
second element, capital); `caelum` → `cae|lum,` (digraph before a closed syllable); `praesidium` →
`prae|si|di|um` (digraph, then hiatus); `silvae` and `siluae` → the same lattice, `sil|uae` first at
cost 0 and `si|lu|ae` at cost 1, which is the test that neither spelling is read and that gold's
majority reading (107 occurrences) and minority one (Epodes 13.2) are reachable, while its `sil|u|ae`
at Odes 1.23.4 is knowingly not; `cuius` → `cu|ius`, with `cujus` required to give the same lattice;
`iam` → one syllable; `pinguis` → `pin|guis` (`gu` indivisible);
`Amphitryōniadēs` → `Am|phi|try|ō|ni|a|dēs,` (seven syllables, `ph` and `tr` onsets, `y`, and a
hiatus); `flāgitia` → `flā|gi|ti|a,` (a vowel run of two); `cōnsequē` → `cōn|se|qu|` and `Aegaeō` →
`Ae|gae|` (the empty syllable of a defect, which must not be repaired); `secūtaest` (two words
printed as one); `†` and `...` (no letters).

The Epodes case is asserted as a requirement rather than as a preference: the candidate list for
`siluae` must contain a division of three syllables, because Epodes 13.2 has no parse without one.
The test asserts that the candidate is present, at its cost, and says nothing about which reading
wins, since that is the decoder's business and not this milestone's.

Golden-file tests for the KB: the three files load; the loader fails on an entry without
`source`; the report lists provisional entries.

The measurement itself is a command rather than a test fixture:

```
autoscanner coverage --artefact ARTEFACT --profile classical --sample 20
```

`--sample N` reads every Nth line, which makes the CI figure deterministic and cheap; the full
run is done locally before sign-off and its numbers entered in §10. Coverage, syllable count, top-1
and the lattice-size distribution print together, and `--json` emits the same figures for the
scheduled full-corpus job.

Because the rules are counts, measuring them over the whole corpus would measure memorisation. Two
further commands make the honest version possible:

```
autoscanner mine-syllable-rules --artefact ARTEFACT --out rules-training.toml
autoscanner coverage --artefact ARTEFACT --split held-out --rules rules-training.toml
```

The first counts the rules over the training half of the transfer split and writes them as a file
the syllabifier loads; the second measures only the works that half never saw. `--split` accepts
`all`, `training` and `held-out` on both commands, and the default for mining is `training`, so the
easy path is the honest one.

Medievalisation is a test transform, not part of M1's normalisation: `evaluate.medievalise`
rewrites gold text with the medieval profile (`u`/`v`, `i`/`j`, `ae`→`e`, `oe`→`e`, geminate
collapse, `h` inserted and dropped, `ti`→`ci`, `qu`→`cu`) while leaving the scansion untouched,
and coverage is measured again on the result. Macra survive the rewrite. A second ablation strips
macra from unrewritten gold, which isolates how much of the coverage depends on the corpus being
quantity-marked.

## 10. Gate

The milestone gate from [`docs/plan.md`](../plan.md) §6, made measurable:

| | |
|---|---|
| coverage | ≥99.9% of gold words in the headline metric sample, classical profile |
| top-1 | reported per meter and per author, no threshold: it predicts M3 rather than passing or failing |
| lattice size | distribution reported, with the maximum and the count at the bound |
| medievalised | coverage measured and reported; a fall is a finding, not a failure |
| macron-ablated | coverage measured and reported; likewise |

The gate is signed off on numbers produced by the command in §9, entered into this note with the
date and the artefact digest. A gate number quoted without those two is not a gate number.

**Measured 2026-11-30** against the artefact whose `gold.jsonl` digests to `5b443da823ef4bb7`,
with the classical and Greek profiles and the rules as committed:

| run | words | coverage | count available | count cheapest | top-1 |
|---|---|---|---|---|---|
| classical | 1,177,751 | **99.9471%** | 99.9767% | 89.5885% | 86.8040% |
| medievalised | 1,088,263 | **99.9457%** | 99.9910% | 88.9369% | 80.5787% |
| held-out works, rules mined from the training half | 120,667 | **99.9354%** | 99.9702% | 89.5962% | 86.7495% |
| the training half those rules came from | 1,057,084 | 99.9473% | 99.9775% | 89.5876% | 86.8101% |

The first two rows use the committed rules, which were counted over the whole corpus and therefore
cannot measure generalisation. The third and fourth are the honest pair: `mine-syllable-rules` wrote
the rules from the training half alone, so the held-out figure is produced by a table that has never
seen those works. The gap between the two is 0.012 points of coverage, 0.007 of syllable count and
0.06 of top-1, which says the rules are not fitted to particular authors; the held-out figure is
still above the gate.

Greek words are inside every row of the table: 132 of them in the classical and medieval runs, 6 in
the held-out works and 126 in the training half. They are covered completely and ranked at 87.8788%
top-1 (83.3333% on the six held-out words), and they are reported as their own stratum beside the
headline rather than averaged into it, so that a small hard population cannot hide inside a large
easy one. §14 gives the figures and what the residual is.

The coverage gate is met on both runs. Before the ruling in §7 that `x` and `z` close the
syllable, top-1 was 87.2952% and 81.0756%; following the phonetic division costs about half a point
of ranking and nothing at all of coverage, and the figures above are the ones the analyser produces.
Two qualifications belong with those numbers. The medieval run
excludes 89,488 words (7.6%) whose gold boundary falls inside a unit the rewrite merges — `a|est`
becomes `e` plus `est` — which is information the medieval spelling genuinely no longer carries
and is reported as `rewrite_merges_boundary` rather than counted either way. And top-1 is lower
than the coverage figure by design: every medial `u` and `i` starts as a glide, because the printed
character is never read (§12), so the corpus's vocalic readings cost 1 until the meter forces them.

Strata, from the classical run: 8 words with no letters, 20 with no nucleus, 1 with an empty syllable,
and 116 lines outside the headline sample. None is silently dropped, and no word is set aside for
being Greek any longer: the 132 Greek words are measured, and reported as their own stratum. A
further 69 words have a lattice cut at the bound of 64 divisions; they are measured against the
divisions that survived, and three of them are misses because gold fell outside the cut.

## 11. Rulings taken

1. **Coverage compared by letters rather than offsets** (§6). Taken as recommended, and the
   measurements make the choice nearly empty: the two agree on 99.95% of words, and the remainder
   are punctuation, which agrees once stripped, or the 13 flagged defects.
2. **The word lattice as M1's unit, boundary phenomena deferred to `phonology` and `lattice`**
   (§7). Taken as recommended, on the strength of the elision measurement. The alternative was to
   compose across word boundaries now, which would have put a decoder-shaped problem in a milestone
   that has no decoder.
3. **`-que` not split from its host** (§7). Taken as recommended, since the corpus keeps it
   attached and division is unaffected. The alternative, treating enclisis as a boundary
   phenomenon, would need a segmenter and would change the coverage denominator.

All three were taken on 2026-11-29, before any test was written, so the sections above stand as
written and the gate's denominator is fixed.

## 12. Decisions taken in this note

Two points that might otherwise be reopened, settled before the note was submitted:

1. **The printed character is never read by the analysis.** `v` and `u` are one letter after
   normalising, and so are `j` and `i`, and a word's lattice is identical whichever spelling the text
   uses (invariant 2 in §4, tests in §9). Accuracy on a text that does not distinguish the pairs
   must equal accuracy on one that does, and a rule that leans on the printing is a rule that will
   behave differently on every medieval witness. The cost is bounded and known: gold's single
   `sil|u|ae` at Odes 1.23.4 is not generated, which is one word of 1,178,345.
2. **At a `u` or `i` between vowels the consonantal reading ranks first.** This follows the
   corpus's aggregated behaviour rather than either spelling of it (29,785 against 103 for `u`,
   4,096 to 2,181 for `i`), and it agrees with the standard onset treatment, which gives
   `sil|uae` for `siluae`. The vocalic reading stays in the lattice at cost 1, and it is not a
   fallback: the meter is what decides, and some lines cannot be parsed without it. Horace's Epodes
   13.2 is one, where `siluae` must be three syllables for the line to scan at all, so the vocalic
   reading is the only reading that fits and the cost never comes into it.


## 13. Mining the rules, so that the gate can be held out

The rules in `knowledge/syllabify/` are counts, and counts taken over the whole corpus cannot
measure generalisation: a cluster table that has seen the test works will divide them. `mine.py`
therefore writes the same rules file from a chosen subset, and `autoscanner mine-syllable-rules`
exposes it. The default subset is the training half of `splits/transfer.toml`, so the easy path is
the honest one.

**Interface.** `mine_syllable_rules(lines, profile) -> MinedRules` counts cluster shares,
word-initial onsets, and whether each `u` or `i` before a vowel is a glide or a nucleus;
`render_rules(mined, origin, minimum)` turns the counts into the TOML the syllabifier loads;
`write_rules` writes it with the provenance in every `source` field. `MinedRules` holds the counts
and nothing else, so the rendering can be tested without a file system.

**What it counts, and what it does not.** A cluster is recorded when gold has shared it in at least
`MIN_OCCURRENCES` instances, with the dominant split and one runner-up, exactly as the committed
file records them. Onsets are word-initial only, because a glide can head a syllable but never
begins a word in this spelling, and `u` and `i` are added to the inventory by hand for that reason.
The two open letters are classified by whether they fall inside a syllable's onset, not by whether
they begin one: a glide can sit inside an onset cluster (`tia`), and counting it as a nucleus there
was a bug that cost a quarter of the ambiguous sites before it was found.

Each word is read through the profile its script chooses, so a Greek word is counted as its
transliteration and reaches the same rules file. Most of what Greek contributes falls below the
threshold — the corpus has 132 Greek words in total — so the Greek material adds little to the
committed clusters, which is the honest outcome: there is not enough of it to be evidence about
anything general. The `single` entries for `ph`, `th` and `ch` are written into every mined file
because they are rules rather than counts, and a mined file that lacked them would divide Greek
worse than the committed one for a reason that has nothing to do with generalisation.

**Invariants.** Mining writes only what it counted; every entry's `source` names the subset and the
count; `minimum` bounds what becomes a rule, and a lower value is a test convenience rather than a
policy. The rendered file loads through the same loader as the committed one, so nothing about the
consumer changes.

**Failure modes.** A word whose syllables do not spell it is skipped, as is a syllable with no vowel
(elision leaves bare consonants in gold's own analysis). A cluster below the threshold is not a
rule, and the syllabifier falls back to the longest attested onset, which is exactly the behaviour
an unseen cluster gets — held-out data is mostly made of such clusters, so the fallback is part of
what is being measured.

**Tests.** That a cluster is counted where gold splits it; that the open letters are counted by
their reading in both directions; that the rendered file loads back with the same values; and that
the majority reading becomes the cost-free one. The measurement itself is the gate's, not a test
fixture: `coverage --split held-out --rules rules-training.toml`.

**What it established.** With rules mined from the training half alone, held-out coverage is
99.9354% against 99.9476% on the half they came from — a gap of 0.012 points, which says the rules
describe Latin rather than those eleven works. §10 carries the figures.

## 14. Greek script

**What the corpus contains.** 132 words printed in Greek script, in 60 lines across 34 poems: 78
words in Plautus, 43 in Martial, 5 in Juvenal and 6 in the Priapea, all of them with a gold
division. A line mixes the scripts, since the Greek stands inside a Latin verse, and elision can
join a Greek word to its neighbour: `δ᾽ἀπαμειβόμενος.` is one token whose gold division is
`δ᾽ἀ|πα|μει|βό|με|νος.`. The source prints polytonic Greek, 77 distinct characters over the 132
words, and most of them are precomposed vowels carrying an accent, a breathing, or both.

**Why an empty lattice was not the answer.** Division needs the consonant and vowel skeleton of a
word, and Greek prints that skeleton in another alphabet. Refusing the word is honest, and was the
first ruling, but it reports a known gap rather than closing it, and the gap is not random: it falls
on one author and one genre. Transliteration preserves the skeleton exactly, so a Greek word can be
divided by the rules the Latin material already uses. ADR 0002 records the alternatives.

**The transliteration.** Each Greek letter becomes the Latin letter Latin used for it: α a, β b,
γ g, δ d, ε e, ζ z, η e, θ th, ι i, κ c, λ l, μ m, ν n, ξ x, ο o, π p, ρ r, σ and ς s, τ t, υ u,
φ ph, χ ch, ψ ps, ω o. The choices that are not obvious carry their citation: θ φ χ are the
aspirated plosives Latin wrote `th` `ph` `ch` (Allen, *Vox Latina*, p. 40); υ was rendered as Latin
`u` in early borrowings, *bursa* from βύρσα (p. 42), so the same letter is used here; ζ keeps the
letter Latin took from it, whose value is a double consonant (p. 45); ξ stands for `ks`, the value of
Latin `x` (p. 45); κ is written `c` because that is the letter Latin uses for it.

η and ω are always long and are written plain `e` and `o`. The length is not recorded, because
division does not need it and quantity is M2's to model; when M2 arrives the macron belongs to the
quantity stage, not to this one.

**Accents, breathings and the iota.** Greek is printed precomposed: `ἄ` is one character standing
for *alpha* with a smooth breathing and an acute. Normalisation decomposes a letter of another
script, takes the base character, normalises it through the profile and records the combining marks as
dropped with the offset of the character they came from. The combining iota is the exception,
because it stands for a second letter: `ῷ` is *omega* with an iota written under it, `κοινῷ` is
`coinoi`, and the i is appended from the character itself.

**A script per word.** The corpus chooses the script for a word, not for a line, so a word
containing any Greek letter is read through the Greek profile and everything else through the Latin
one. A word carrying both scripts is Greek, and the Greek profile repeats the two Latin normalisations so
that the Latin letters in such a word normalise exactly as they would anywhere else. Two consequences are
worth stating plainly. The Greek profile is not a variant of the Latin one: the same letter pair
means different things in the two scripts, since `ei` and `eu` are diphthongs in Greek and split by
default in Latin, so the alternative to a second profile would be entries that contradict each
other. And one source defect is read as the letter it looks like: `πρоπίνειν` and `σαπρоφαγεῖς`
print a Cyrillic omicron, and that normalisation is marked provisional in the knowledge base and counted by
the report like any other provisional entry.

**The Greek diphthongs, with their counts.** Over the 132 Greek words, αι stands inside one gold
syllable 25 times with no boundary inside it, ει 8, οι 11, ου 13, αυ 3 and ευ 3, and each therefore
costs 0. υι is absent, and *υἱός* divides between its two vowels, so the pair keeps the default
reading of two nuclei and costs 1. The pairs that do cross a gold boundary in Greek are εα, ια, ιε,
ιο, εο and οε, none of which the profile lists, so each costs the default 1.

**The digraph consonants.** `ph`, `th` and `ch` are single sounds written with two letters (Allen,
p. 40), and the rules treat them as one consonant: the whole digraph heads the following syllable at
cost 0, or closes the preceding syllable at cost 1. The reading that splits the digraph stays in the
lattice at cost 1 as well, because gold uses it where a compound divides there — `post|hāc` — and
dropping it would lose those words. That table is consulted before the cluster table, for the same
reason the `double` table is: a two-letter span is also a cluster span, and the narrower rule is the
true one.

**Measured 2026-11-30.** Against the same artefact, with the committed rules:

| run | Greek words | coverage | count available | count cheapest | top-1 |
|---|---|---|---|---|---|
| classical | 132 | **100.0000%** | 100.0000% | 96.2121% | 87.8788% |
| held-out works, rules mined from the training half | 6 | **100.0000%** | 100.0000% | 100.0000% | 83.3333% |

Under the medieval rewrite the Greek figures are identical, because the rewrite touches the Latin
letters of a word and the Greek material carries none.

**What the residual is.** Every Greek gold division is in the lattice; 16 of the 132 are not the
cheapest. Eleven of those sixteen keep gold's syllable count and differ only in where a boundary
falls; five change the count, which is why the count the cheapest candidate gives is right for
96.2121%. All sixteen are one convention apart from the ranking, and four patterns account for them.
Gold closes a syllable before a single consonant that the Latin rules would attach to the next
syllable, as in `πρόσ|ωπον`, `ἐξ|απατῶν`, `ἱσ|το|ρί|αν` and `παρ|έχεις`, which is gold reading
morphology (`πρός`, `ἐξ`, `ἱστορία`, `παρά`) rather than phonology. Gold treats ζ as a single
consonant heading the next syllable, `πε|ζὰ`, `με|ρί|ζει`, `Ἀλα|ζών`, where C10 reads Latin `z` as
a double consonant. Gold reads an `i` between vowels as a vowel, `Κύ|ρι|έ`, `δι|καί|α`, where the
Latin ranking prefers the glide because that is what the corpus's Latin does. And gold closes a
syllable with a whole digraph in `ἐφ|έλ|κε|ται`, which is at cost 1 by design.

Changing the ranking to follow Greek practice would need a second rules file, chosen by script the
way the profile is: ζ as a single consonant, the vocalic reading of `i` free, and a single consonant
allowed to close a syllable freely. That is a ranking decision, not a correction, and it would be
made on more Greek than 132 words. The size of the prize is known: top-1 on the Greek stratum is
87.8788%, and Greek is 0.011% of the corpus, so the headline would not move.

**Effect on the Latin figures.** Greek words enter the denominator, 132 of them. The digraph rule
also pushed eight words past the lattice bound, and the bound is part of the measurement rather than
a reason to set a word aside, so those eight enter it too: 69 bounded words are measured against the
64 divisions that survived, and three are misses because gold fell outside the cut. Latin coverage
reads 99.9471% where it read 99.9473% before either change, and that difference is the price of
counting the bounded words: they are the long compounds and the run-together blobs, where the
ranking has most room to go wrong. Excluding them, as an earlier reading of the metric did, made the
figure a statement about the words the analyser found easy.

**Failure modes.** A word of a script the analyser has no profile for still yields the empty lattice
and the `non_latin_script` note. No such word exists in this corpus — the detection report counts
132 foreign words and all 132 are Greek — but the note is what distinguishes a script this analyser
cannot read from a word that has no letters. A Greek word with no nucleus, and a Greek word whose
letters do not spell its syllables, are reported in the same strata as their Latin counterparts.

**Tests.** That a Greek letter is recognised as Greek and a homoglyph is not; that decomposition
separates base letters from accent, breathing and iota subscript; that a Greek word reduces to Latin
letters with spans into the printed characters; that the marks are recorded as dropped and the iota
is read as a letter; that a Latin profile reduces the same word to nothing; that the script chooses
the profile, including for a word that carries both scripts; that the Greek profile loads with its
evidence and its provisional entry; that gold's own divisions of `ἄνδρα`, `κοινὰ` and `ψυχή` are
reproduced, and that `Ἀλάτριον` has gold's morphological division available though not cheapest;
that no cheapest reading splits a digraph while the split stays available at a cost; that coverage
is tallied per script and the strata add up to the whole; that a lattice cut at the bound is measured
against the 64 that survived, with gold inside them a hit and gold outside a miss; that mining reads
Greek through its own profile and writes the digraph rules into the mined file.

