# Handoff — state at the end of 2026-12-12

This note is written for a session that starts without the conversation that produced it. It records
the contract the scanner now works under, what the branch `horatian-iambics` holds and what it
measures, the mechanisms added during the day with the figures each was fitted at, the traps they
cost, and what is left to do. Sources are named wherever a figure can be checked, and every figure
here was taken on the contract described in the next section rather than on the corpus as printed.

## The backport to main

The next session's work is the backport of `horatian-iambics` to `main`, and `docs/backport.md`
carries the plan: the inventory of the work, the review findings, the quality checklist and the
eight-PR series with its dependencies. Read that first.

The branch is twenty-seven commits ahead of `main` and the working tree holds the rest of the work,
so the backport begins by committing what is there on a fresh branch, after the simplification pass
the plan's §2 lists. The five gates are green at the head: `ruff check .`, `mypy`, `pydoclint src`,
`lint-imports` and `pytest`, which runs 292 tests.

The figures to preserve, each with the last position of the verse free: the Epodes agree on 338
lines of 366 (92.35%; the gap report's own counter is 337, with 28 wrong on a weight and 1 on a
count); the Aeneid on 9,809 of 9,896 (99.12%), digest `1a490828…`; the senarii outside comedy on
8,901 of 10,826 (82.22%), of which Seneca's 8,510 lines give 7,620 (89.54%). Part of the suite is
the inference module's tests and the Aeneid lock, which is re-blessed in each PR that moves it, in
the same commit.

Before the audit's PR, write its design note. It states the entailment principle, the price a failed
lengthening pays and why the senarius shapes are not priced. Two ADRs are owed, one for the printed
`j`/`v` at a word's edge, which extends ADR 0008, and one for the anceps charge; `docs/data.md` needs
the new artefacts' provenance and the command that rebuilds each, and `docs/plan.md` needs the
milestone this work sits in. `questions.md` is due for deletion once its content is settled.

The decisions that are open — whether the plain `ia2`, `ia3` and `senarius` shapes also end on an
anceps, the two-step preference for `qualis`, comedy, and type-checking `spike/` — stay out of the
backport.

## The contract the scanner works under

Three rulings were made during the day and they govern every measurement from now on.

**A text scanned in earnest carries no macra.** The corpora print them on about half their words and
a verse the tool will be pointed at will not, so both drivers pass every word through `strip_macra`
before it is read (`autoscanner.evaluate.strip_macra`, by way of `scan_aeneid.input_text`), and
`--keep-macra` exists only so that the ablation can be measured. A macron may still be *known*, but
only where a dictionary states the vowel long: `reader._stated_long` collects the vowel letters
some reading of the form gives as long, and `divisions(known_long=...)` treats those letters as
though the text had marked them. The macron may therefore be used to compile corpus statistics and
to price a reading, and never to read a mark off the page.

**The last syllable of a dactylic line is not measured.** Gold writes it heavy in 9,887 of the
Aeneid's 9,896 lines, because the final element of a hexameter is an anceps and the annotators write
it long by convention, so a difference there says nothing about the scan. The hexameter driver no
longer prints an exact-equality figure at all, and `mismatches.py` counts the last position as free.
An iambic line does not end on an anceps in this corpus's terms, its last syllable closing the
metron, so the iambic driver keeps both figures and the iambic gap report still compares every
syllable.

**No tie-break.** Two parses of equal cost are equal, and the first one met is taken. The rule that
preferred the fewer heavy pairs stood in `decoder.py` until it was removed: it was worth 23 lines of
Horace's strophe and cost 118 lines of Seneca's senarii, and no principle was found behind either
number. The reader's secondary sort on a reading's length went with it, having been measured as
changing no line on the Epodes, on Seneca or on the Aeneid.

## Where the branch stands

`main` is untouched at `3cc0f0d` and holds only the hexameter work. The branch is ahead of it by the
day's experiments in a single commit and by this note.

Measured on the stripped input, over the works in the corpus:

| work | lines | agreeing with gold | mistaken | share |
|---|---|---|---|---|
| Horace, Epodes (iambic strophe) | 366 | 307 | 59 | 83.88% |
| Vergil, Aeneid | 9,896 | 9,798 | 98 | 99.01% |
| Seneca, `ia6g` | 1,650 | 1,374 | 276 | 83.27% |
| Seneca, all senarii | 8,510 | 6,976 | 1,534 | 81.97% |
| the `ia6` label, every author | 20,759 | 12,476 | 8,283 | 60.10% |

The Aeneid's second oracle agrees: 9,712 of the 9,840 lines pedecerto holds, 98.14%. Syllable counts
are right far more often than weights, 9,810 of 9,896 in the Aeneid and 360 of 366 in the Epodes. The
senarius fits the twelve positions even more cleanly than that: 1,648 of Seneca's 1,650 lines lay
out, and 1,646 of them strain the pattern by nothing at all.

For comparison, the code as it stood at the start of the day, re-measured against the same
macron-free input (`artefacts/gold-stripped`), scored 320 of 366 on the Epodes and 9,784 of 9,896 on
the Aeneid. The day therefore ends fourteen lines better on the Aeneid and thirteen lines worse on
the Epodes. The Epodes loss is one decision: the tie-break was worth 23 lines there, and the
mechanisms that replaced it recovered about ten of them.

## What the day added, and what each bought

**The graded quantity price.** `spike/quantities.py` used to charge a flat four for contradicting a
record that held 98%. It now draws the charge from a curve: a `Curve` carries the shape, the scale,
the gate, and for the sigmoid a centre and a steepness, and the ramp runs from nothing at the gate to
the whole scale at unanimity, taken as the worse of a reading's syllables. `CHARGE` is six,
`GATE` a quarter, `ENOUGH` five clean occurrences. `--quantities-charge`, `--quantities-gate`,
`--quantities-shape`, `--quantities-centre` and `--quantities-steepness` set them from the command
line, and `scan_aeneid.py` now reads `quantities-corpus` by default behind `--without quantities`,
which it did not before.

The ramp was fitted on macron-bearing text, before the contract was settled, and should be re-fitted:
at a gate of a quarter it gave the Epodes 338 lines at a scale of two, 340 at four, 340 at six and
341 at eight, and the Aeneid 9,831, 9,834, 9,835 and 9,834 tolerantly, so six was taken. The sigmoid
was measured and rejected: at a centre of 0.8 and steepnesses of 10, 14, 18 and 22, with the scale
raised to 6.5 so that its ceiling cleared six, it changed no line of agreement on either corpus,
because more than half of each corpus's tokens belong to forms whose record already pays the ceiling.
Its decisions fell on the line-final anceps and cost strict agreement that is no longer measured.

**Curated divisions for `Cānidia`.** The lexicon states four lengths for the name and the lattice was
free to join its last two vowels, which gives `ca|nid|ia` at three syllables; the corpus divides
`Cā|ni|di|a` and resolves `ni|di` across one position in the first metron of Epodes 3.8, 5.15 and 5.48.
`knowledge/exceptions.toml` now states the division outright with its six tokens and the two
lines it rests on, and `spike/divisions.py` reads it through `StatedDivisions`, replacing what the
mined counts say rather than joining them. It is worth three Epodes lines, and none on its own: with
the quantity charge off, the entry gains the three `Cānidia` lines and loses eight elsewhere. A
compression entry, the `dehinc` mechanism, cannot reach these lines, because a compression fires only
after every ordinary reading has failed to fill the meter and these lines scan, wrongly.

**Macra taken from the lexicon, and the join price.** `NUCLEUS_EXPONENT` (1.0) and
`MACRON_JOIN_COST` (12) are new amounts in `prices.py`. The exponent sharpens
`Nuclei.cost`, which draws a join's price from the share of the corpus that divides the pair; raising
it costs lines, measured at 1,987 to 1,977 at a ceiling of 40 and 1,937 at 60 with an exponent of 2
on a two-thousand-line sample, so it stands at 1.0 and the per-pair ladder is recorded as having no
headroom. `MACRON_JOIN_COST` is the surcharge for joining a pair one of whose letters a dictionary
marks long, applied in `syllabify._groupings` to either element and whatever the onset and coda. Its
ladder on the stripped Aeneid runs 9,792 at nothing, 9,797 at eight, 9,798 at twelve, 9,797 at twenty
and 9,781 at forty, and the Epodes do not move at any value, so twelve is fitted on the Aeneid alone.
It wins `āera` five times, `āeris` and `aēnōs` twice, and loses `alveo`, `Nerei` and `ei`, where the
dictionary's mark sits inside a pair that is genuinely one nucleus.

**The senarius, and the iambic benchmark.** `knowledge/meters/latin.toml` gains `senarius`, three
metra of `x S w S` with the resolution licence withheld at the tenth position, which is what
`spike/mine_iambic_shape.py` reads out of Seneca's 1,650 `ia6g` lines: the long elements are never
light in 8,240 positions and the short ones never heavy in 4,944, and resolutions fall 360 times at
position 9, 280 at 1, 239 at 6, 203 at 4, 137 at 2, 73 at 8, 4 at 5 and once at 10. Withholding the
last licence is worth one line in 8,510, so the inference's value is that it confirms the metron the
strophe already used. `spike/iambic_benchmark.py` reads any label the corpus gives with the shape
that label needs and prints one row per author; `--meter ia4`, the default, gives the dimeters, and
`--meter ia6` or `ia6g` the senarii.

**The audit, and the role in the record.** `spike/audit.py` walks an assembled parse and charges
each pair of vowel letters inside one syllable the share of the corpus that weighs it the other way,
and charges a consonant that should have closed the syllable before it: a printed `v` or `j` after a
light syllable whose own coda holds one leaves the lengthening the position rule states unpaid, and
the corpus takes that configuration heavy 24,006 times in 24,010 outside comedy. The charges are
paid in the search by default: the pair charge when a reading is built and the failed lengthening at
the boundary where two words meet, so the decoder optimises them rather than re-ranking its top
three. `--rerank` keeps the old path for comparison, and the same walk scores a parse for the
report. The walk needs the role of each `u`
and `i` before a vowel, so a record now prints a consonantal one `v` or `j`, which is how the corpus
itself spells them; 165 of the Epodes' 366 records and 5,156 of the Aeneid's 9,896 print one.

**What printing the role exposed.** The pair charge had been standing in for the role, because a
glide printed `u` looks like a diphthong: Epodes 5.49's `tac|uit` was charged as a diphthong taken
light and cost 25 against the honest `ta|cu|it` at 17, which is why the line agreed. With the role
printed the glide is not a pair and costs 5, and the honest parse loses unless the word's division
is priced; `tacuit` and `Īōnius` are now stated in `knowledge/exceptions.toml` (11 tokens
and 3, both unanimous in the corpus) and the count penalty of 40 for a syllable fewer restores the
two lines, so the Epodes keep their 323 of 366. The senarii outside comedy fall from 8,481 of 10,826 to
8,430, and the 51 lines are what the pair charge had been collecting on glides: a price for the role
itself, drawn from the corpus's shares — 54,614 consonantal to 150 vocalic at the head of a word and
51,036 to 32,056 inside it for `u`, 16,453 to 515 and 6,190 to 85,771 for `i`, measured 2026-12-12 —
is the audit's next cell. The failed lengthening fires on two lines, `ālitibus jecur` and `veribus
jecur` in Seneca's *Phoenissae* and *Thyestes*, where gold makes both `-bus` heavy. The long-element
resolution price is six, lowered from sixteen after the 18-scan sweep of 2026-12-28 gained Epodes
7.1 without loss. The wider senarii fit of 2026-12-12 prefers sixteen, and `prices.RESOLUTION_LONG`
records both measurements.

**A heavy reading at an anceps pays.** The epode line ends on an anceps, and gold lengthens a final
syllable by convention, so the gap report no longer shows a difference there: the `vs gold` row
marks the final column `=` whatever either side says. The Epodes' shapes price the heavy reading at
the first and third metra of the trimeter and the first metron of the dimeter: those first elements
are written `S@anceps_heavy_* | w` rather than `x`, so the claim is in the score, the amount is a
token that makes the light reading the cheaper of two otherwise equal parses, and a profile can
tune it position by position (`ANCEPS_HEAVY_*` in `prices.py`, `anceps_heavy_*` in the shape file).
The dimeter's second metron, the trimeter's second metron and the close are left as `x`: gold fills
the dimeter's second anceps heavy 166 times in 183, and the trimeter's second anceps heavy 102 times
in 165 aligned lines, measured 2026-12-20, where unpricing it gained three Epodes lines without a
loss. The plain `ia` shapes, and so the senarius, price nothing. Measured 2026-12-12, the charge
took the Epodes from 323 of 366 to 330, `quālis` at 2.41 among them, and keeps the senarius from
paying the 553 of 8,510 lines that the same preference cost it.

**`vidēre` at 2.62.** The lexicon already held the present infinitive, `vi|dē|re` with the `ē` long
at cost 5, beside the perfect `vīdēre`, and the reader offered it; the line could not use it because
the dimeter's fourth position was a plain long with no resolution licence, and `vi|dē|re` is the
reading that needs the fourth filled by two shorts. It now carries `watson_long` like the trimeter's,
and 2.62 agrees, which is the only line the licence moves.

**Elision before a printed consonant.** `jējūnae` normalises to `ieiunae`, whose first letter the
rules for `i`-spelled words read as a vowel, so the scan offered an elision before the printed `j`
and the line came out a syllable wrong. What a word begins with now reads the spelling: a word
printed `j` or `v` begins with a consonant, which removes the elision. The form's quantity is also
stated in `knowledge/exceptions.toml` from Lewis & Short (`jējūnus`, both `ē` and `ū`
long), because the Wiktionary forms the lexicon is built from give the first `ē` short. Epodes 5.23
agrees, and the senarii net two lines of 8,432, Phaedrus losing eight where its
own elisions stood before `j`-printed words.

**`x` and `z` go left.** `x` stands for two consonants and the first of them closes the syllable
before it (Allen, p. 45), so the division puts the letter in the leftmost syllable — `saxis` is
`sax|is`, though it sounds `sak|sis` — and the coda `x` weighs that syllable heavy, which the
position table already said. The Epodes gain three lines, 332 to 335 (`saxīs`, `exīle` and
`exercitātās`), the Aeneid one, to 9,799, and the senarii 126, 8,432 to 8,558 with Seneca at 7,329,
because the corpus's division tool heads the letter in 8,940 of 12,271 cases and the weights do not
follow it. Epodes 6.1 keeps its other error, the quantity of `inmerentīs` and `hospitēs`, which waits
on the grammar hints that are off by default.

**`vīs` is long.** The Wiktionary extract holds a spurious verb lemma `uo` whose second person it
states `ŭĭs`, and a meter that wants a light syllable at that anceps will take it. Lewis & Short has
`vīs` long, as do Wiktionary's own noun and verb readings, so the form is stated in
`knowledge/exceptions.toml` and the junk lemma cannot reach it. Epodes 7.13 agrees and the
Epodes reach 336; the Aeneid and the senarii do not move, because `vīs` was already long wherever
they used it.

**Grammar and lemma hints, behind flags.** `spike/hints.py` reads the cached LatinPipe parse of the
whole hypotactic corpus and gives every word of a line its lemma and features; `spike/mine_case.py`
mines, over the Aeneid, the length of a word's last vowel by part of speech, case, number, gender,
inflection class, degree and that vowel — 55,014 words aligned, 15,236 clean final syllables, 726
keys; `spike/grammar.py` prices a reading against it per token and against the lemma the parse gives.
`--case`, `--case-charge` and `--lemma-charge` are off by default, and with them on the Epodes rise
from 307 to 320, ten lines from the case and three from the lemma. This is recorded as a crutch
rather than a result: the scansion should get further before it knows the lemma and the case.

**The dominant lemma from the parse cache.** `spike/mine_lemmas.py` counts, for every folded form in
the cached LatinPipe parse, the `(lemma, part of speech)` the tagger gives it and writes
`artefacts/lemmas-corpus/lemmas.jsonl` with the model headers in its manifest; `spike/lemma_shares.py`
reads it into `LemmaShares`, and `spike/lemma_final.py` uses the dominant analysis when one holds
more than 80% of a form's tokens. The final-vowel rule then considers only the readings of that
lemma and part of speech, and returns the row untouched when those readings are not a tie it can
charge, so pruning another homograph's reading cannot change an unrelated line. Measured 2026-12-15
at the half-point lemma charge, Catullus' glycpher rises from 243 to 250 of 259 (61.1 `collis`
`Sw`, 61.17, 61.73, 61.107, 61.162, 61.178 and 61.228), the hendecasyllables from 536 to 539 (9.8,
45.8, 45.17 and 45.25 gained, 28.5 lost where gold reads the masculine vocative `vappā` long), and
the elegiacs, Catullus 64, the hexameter set and the Aeneid keep their line counts. The table is
enabled by default when the directory exists, turned off by `--without lemmas`, and named by
`--lemmas` on the drivers. The glyconic and pherecratean shapes now state the Aeolic base as
`SS | Sw | wS` rather than `x x`, since Catullus' gold glycphers have no `ww` base; that fixes 61.103
and takes the glycpher to 251 of 259. The scanner now compares a hypermetric parse with the whole
verse at every cost instead of only beyond `LIGHT_LONG_COST`, which fixes 61.122 (the hypermetric
parse at 40 beats the mangled whole verse at 109) and takes the glycpher to 252 of 259; the only
other Catullus line that moves is 64.230, which becomes hypermetric with its final anceps `w`
instead of `S` but keeps the same tolerant agreement. The position table now excludes `gl` from
the stop-plus-liquid choice (`stop_plus_liquid_except = ["gl"]`): gold weighs the syllable before
intervocalic `gl` heavy in 110 of 115 occurrences (97 of 99 in the `negl-` family), measured
2026-12-15, so `neglegit` is heavy by position with no light alternative.

**The role constraint, and the weight of a joined pair.** A consonantal `u` is now constrained to be
syllable-initial or the `u` of `qu`, since the glide it stands for heads a syllable and is never a
coda or the second member of a cluster; `autoscanner.syllabify` refuses any other division, and the
record prints the role `v` where the reading takes it. The constraint alone cost the Aeneid 109
lines, because the divisions it forced left `u` and a following vowel inside one syllable and every
joined pair was read as a diphthong, long by nature. That was wrong for the pairs the spelling does
not settle: `ui` is one nucleus in `cui`, where the corpus weighs it heavy, and in `sanguine`, where
it weighs it light. The nuclei artefact already records both weights for each joined pair, so the
reader now asks it which pairs have a weighed light reading (`Nuclei.light_pairs`, which also leaves
out the pairs the orthography reads as diphthongs at no cost), `quantity.structure` offers the light
reading of a two-letter vowel nucleus beside the heavy one, and the audit's existing pair charge
prices whichever weight the parse takes. The charge stays in one place and no reading is forbidden.
Measured 2026-12-13, the Aeneid is 9,837 of 9,896 (99.40%), the Satires 3,837 of 3,878 (98.94%), the
Epodes 341 of 366 (93.17%) and Catullus 64 408 of 409, with the hexameter set at 379 of 391. The
Aeneid and Satires locks in `tests/test_corpus_regression.py` were re-blessed on these runs.

## Traps, each of which cost time

- **A lexicon reading states one length per vowel *letter*, not per syllable.** `puellae` has four
  lengths and three syllables, because `ae` is one nucleus; `laqueo` has three of each only because
  it contains no diphthong. A stated long on `o` therefore says nothing about `o` being a syllable of
  its own, and the count of lengths is not the count of syllables.
- **A joined pair discards what the reading says about its letters.** `structure()` gives a joined
  pair of letters the diphthong's length, long by nature, or, where the corpus has weighed the pair,
  a light two-letter nucleus's, and either way it discards whatever the reading said about the two
  letters separately, so a division that joins two vowels cannot carry a reading's length for the
  second of them. That is why `laqueo`'s dictionary-stated long `o` could not force `la|que|o`: the
  count is decided by the pair statistics, not by the lexicon, and the pair statistics already say
  split. What the word-level evidence could not do was outbid the line while a resolution cost forty;
  at sixteen it does, and Epodes 2.35 now takes the three-syllable `la|que|ō` that Watson reads.
- **An inference that asks every reading to agree finds nothing where it matters.** The first version
  of the lexicon-macron inference kept only the vowels every reading states long, and fired on 993 of
  the Epodes' 2,030 forms while changing no line at all: the forms a dictionary agrees about are the
  ones no join is contested in. One source stating long is the rule that works, and its cost is that
  a mark inside a genuine diphthong splits it.
- **The corpus uses the macron to choose between two words.** `āera` is three syllables 158 times and
  `aera` two syllables 89 times; stripped, the form is two words at once and a third of its
  occurrences will be wrong whichever way the scanner leans.
- **A tie-break can be worth lines and still be wrong.** The fewer-heavy-pairs rule was worth 23
  Epodes lines and cost Seneca 118, and the reader's sort on a reading's length was worth nothing
  anywhere. Neither survived, and the reason is recorded in `decoder.py` so that it is not rebuilt.
- **The corpus's own parse cache is CoNLL-U, not a frame.** `~/code/syntax-danger-paper/udpipe_cache`
  holds 3,460 pickles, one per work or book, each a CoNLL-U document with `<EOL>` where the corpus's
  lines end, and `hints.py` reads a line at a time from it. The `feats` column of
  `~/code/syntax/udpiped_hypotactic.csv` is space-separated per attribute rather than per token, so
  142 of its 143 Epodes rows cannot be aligned.
- **A work's book is not its poem number.** `book_of` gives the Aeneid `1` to `12` from its subwork
  and the Epodes `1` to `17` from the poem number, and the parse caches one file per book under that
  number; using the poem number for both aligned 4,872 of the Aeneid's 63,000 words.
- **The regression lock holds the scans the experiments produced, not a contract.** The lock in
  `tests/test_corpus_regression.py` states the digest and the counters of the last deliberate run of
  each scan, so a refactor that changes a record fails it and a deliberate change re-blesses it in the
  same commit; the 2026-12-13 runs of the Aeneid and the Satires are the figures it now holds.
- **Two counters disagree by one line.** The iambic driver reports 338 agreeing lines and
  `iambic_gaps.py`, reading the same records, 337, because the gap report reconstructs cells from the
  record's display string while the driver uses the option weights. The line where they differ has
  not been identified; the gap report's 337 is 28 on a weight and 1 on a count.

## Where the errors are

**The Epodes.** Twenty-eight lines are wrong: one on the syllable count and twenty-seven on a weight.
The anceps is the class the iambic measure does not forgive, because the corpus's own iambic final
syllables are not anceps; the earlier classification at 319 lines found nine on a word's final `-a`,
which is the class the case table settles, and five on the `i`/`u` glide.

**The Aeneid.** Ninety-eight lines are wrong, and the shape of the error changed when the macron
contract arrived: eighty-six now differ on the syllable count and only twelve on a weight. The largest
single family is the name of Troy, eleven occurrences of `Trōia`, `Trōjānus` and their cases, because
normalisation folds `j` into `i` and the corpus writes `Trōja` for the two-syllable scansion and
`Trōia` for the three: `names-aeneid` records the form as two syllables over 90% of its 134 tokens and
the scanner obeys. Behind that come the synizesis and glide words, `aurea`, `hujus`, `volvit`,
`Euandrique`, `Laviniaque`, where the corpus joins or splits vowels in ways the lattice cannot see.

## What to do next

1. **Decide whether the stripped corpus is an artefact in its own right** (`artefacts/gold-stripped`
   exists and is 354 MB) or whether the drivers keep stripping at read time; the regression lock now
   holds the 2026-12-13 stripped runs.
2. **Key the count tables on the spelling.** `names-aeneid` and `counts-*` fold `j` into `i` through
   the orthographic normalisation, so a form's record cannot tell `Trōja` from `Trōia`. The correction
   is in the miner rather than in the price table, and it is the largest single class left in the
   Aeneid.
3. **The glide question.** Whether an `i` or `u` before another vowel is a vowel. The role
   constraint settles the consonantal `u` (word-initial or the `u` of `qu`), and the nuclei table
   now weighs a joined pair from the corpus's own record, which recovered the `sanguine`, `cui` and
   `-uere` readings; what remains is the licensed `-ei`/`-eus` coalescence, deferred until a line
   needs it.
4. **Earn the grammar hints or drop them.** They are worth thirteen Epodes lines behind flags, and
   the ruling is that the scanner should get further before it knows the lemma and the case.
5. **Re-fit the quantity price on stripped text.** The ramp and the gate were fitted before the
   contract and their provenance is a regime the scanner no longer reads in.
6. **Seneca's 276 disagreements,** and then the rest of the corpus's iambic labels: `ia4` reads at
   45.7% for Plautus and 57.9% for Terence, and the `ia6` label at 60.1% over twelve authors, with
   the comic poets unscannable half the time because iambic shortening, hiatus and resolutions
   anywhere in the metron are not modelled.
7. **The real tool.** The drivers are still in `spike/`, are not type-checked, and the plan counts
   only what has moved into `src` with tests.

## Working notes

Five gates before any commit: `ruff check .`, `mypy`, `pydoclint src`, `lint-imports` and `pytest`.
The middle three see `src` only, so the spikes are not type-checked and their docstrings are not
checked. All five pass at the head, and `pytest` runs 455 tests.

Every figure in this note was taken with the corpus stripped of its macra, which both drivers now do
by default. `--keep-macra` on either driver restores the printed marks for the ablation, and
`artefacts/gold-stripped` is a copy of the gold artefact with the marks already removed, built for
the comparison between the code at the start of the day and the code at the end.

```
/Users/ben/venv/py314/bin/python spike/scan_iambics.py
/Users/ben/venv/py314/bin/python spike/scan_aeneid.py
/Users/ben/venv/py314/bin/python spike/iambic_benchmark.py --meter ia6g
```

The first writes `artefacts/epodes-scan.jsonl` and prints the summary; `--limit`, `--out`, `--work`,
`--meter`, `--finals`, `--quantities`, `--case`, `--lemma-charge` and `--without` set the run. The
second writes `artefacts/aeneid-scan.jsonl` in about a minute over 9,896 lines, with the price dials
`--count-penalty`, `--division-penalty`, `--unsupported-long`, `--caesura-cost`, `--nucleus-max`,
`--nucleus-exponent`, `--macron-join` and the quantity dials. The
third reads any label the corpus gives and prints one row per author.

The gap reports are `spike/iambic_gaps.py`, which writes `artefacts/epodes-gaps.txt` with one block
per disagreement, and `spike/mismatches.py` for the hexameter. The miners are `spike/mine_quantities.py`
for the quantity record, `spike/mine_case.py` for the last-vowel table by grammatical features over a
work other than the one under test, `spike/mine_iambic_shape.py` for the position and resolution
counts, `spike/mine_nuclei.py`, `spike/mine_clusters.py`, `spike/mine_names.py`,
`spike/mine_doubles.py` and `spike/mine_lemmas.py` for the lemma-share table. The cached parse the
hints come from is
`~/code/syntax-danger-paper/udpipe_cache`, 3,460 CoNLL-U pickles, one per work or book, and
`spike/hints.py` is the only reader of them.

The artefacts under `artefacts/` are gitignored, so a fresh clone rebuilds them. The lexicographical
ones come from the tool and the rest from the miners:

```
autoscanner build-gold --source ~/code/syntax-danger-paper/hypotactic_data_6_17_2025 --out artefacts/gold
autoscanner build-lexicon --index ~/.local/share/wikt/index.sqlite \
    --lewis-short datasets/perseus-ls/lat.ls.perseus-eng1.xml --out artefacts/lexicon
autoscanner mine-scan-counts --artefact artefacts/gold --out artefacts/counts-corpus --split all \
    --limit 40000
/Users/ben/venv/py314/bin/python spike/mine_quantities.py --out artefacts/quantities-corpus
/Users/ben/venv/py314/bin/python spike/mine_nuclei.py --out artefacts/nuclei-corpus
/Users/ben/venv/py314/bin/python spike/mine_clusters.py --out artefacts/clusters-corpus
/Users/ben/venv/py314/bin/python spike/mine_case.py --out artefacts/case-aeneid
/Users/ben/venv/py314/bin/python spike/mine_lemmas.py --out artefacts/lemmas-corpus
```

The counts tables are mined from every work of the corpus, and the limit matters because the
default of a thousand truncates the table silently. The case table is mined from the works whose
cached parses the run names, and the command above takes a minute over the Aeneid's.
`artefacts/gold-stripped` is built from the gold
artefact with `autoscanner.evaluate.strip_macra` over every word and syllable, and is 354 MB.
