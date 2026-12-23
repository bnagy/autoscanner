# Spike — scanning a hexameter line

**Status:** in progress, figures measured 2026-12-02. Two harnesses carry it: `spike/oracle_budget.py`
measures where a word-level analysis loses its lines, and `spike/hexameter.py` with
`spike/scan_aeneid.py` is the scanner and its measurement. Nothing here is approved for `main`.

Every figure below was taken on 2026-12-02 from the gold artefact at `artefacts/gold`, the
lexicon at `artefacts/lexicon` and the pedecerto Aeneid at
`datasets/allpedecertoscans/VERG-aene.xml`. `docs/handoff.md` records how to rebuild the first two,
and `docs/data.md` records what the third may be used for: it is an evaluation oracle only, and
nothing derived from it is published.

A run writes its price table beside its records, in `artefacts/aeneid-scan.meta.json`, together with
the evidence directories it read. The prices are not evidence and not code: they say how much a
reading the meter would rather not see costs, so two runs at different prices are two experiments.
`spike/mismatches.py` prints that table in the header of every gap report, and prints the absence of
one rather than assuming a default.

The corpus's own scansions are called *gold* throughout. Gold is a human scansion and is treated as
an opinion, not as truth, which is why the experiment carries a second opinion beside it.

## 1. What a word-level analysis loses

Each line's weight sequence was built with progressively less oracle, and matched against the
hexameter definition: five feet that are a dactyl or a spondee, then a heavy syllable and an anceps.
The slice is the 2,000 hexameter lines of Ovid's *Metamorphoses* and Vergil's *Aeneid* that come
first in the artefact's order.

| weight sequence built from | lines legal | share |
|---|---|---|
| gold's own divisions, weights and elisions | 2,000 | 100.0000% |
| gold's divisions, the quantity code's weights | 100 | 6.5703% of 1,522 |
| the cheapest division and weighting the lattice offers | 95 | 6.2418% of 1,522 |

The template is right, since every line in the slice is legal when the analysis is handed gold's own
answer. The word-level analysis, taken at its cheapest, produces a legal hexameter for one line in
fifteen. The cause is visible in a single word: `nova` is cheapest as `no|ua`, because M1's lattice
admits the `u` as a vowel and M2 then reads `ua` as a diphthong, which is heavy; gold scans `no|wa`,
two lights. Nothing at the word level prefers one reading and only the line can decide, which is
M2's claim that division and weight must be chosen together, priced.

## 2. The scanner

`reader.py` reads the divisions and weightings a word admits, and `scanner.py` composes them with
the template. The template is held as its 64 concrete readings — five feet of two or three
positions, then a heavy syllable and an anceps — and the search keeps, at each word and each
position of the template, only the cheapest way of arriving there. Cost is additive, so a partial
best is safe to discard and the work stays linear in the words of a line. Division and weight are
therefore settled by one decision, which is the point of the exercise.

A word's last syllable keeps an open weight, because its weight depends on what follows it, so the
reader finishes that syllable against the consonants of the next word. When the next word begins
with a vowel or `h`, a word-final consonant belongs to that vowel's syllable and does not close the
one before it: `et altō` scans `e-tal-tō` and `prīmus ab ōrīs` scans `prī-mu-sab ō-rīs`, so `et` and
the last syllable of `prīmus` end light. The search therefore carries whether the word that follows
is expected to leave no syllable behind, which is what happens when it elides entirely, or when the
word before it prodelides into it.

Elision is inferred rather than read from gold, in three kinds kept apart per syllable. Gold's own
marks settle the rule: all 5,405 elisions it records in the Aeneid are the word's last syllable,
whose last vowel letter is one of `a`, `e`, `i`, `o` and `u` with nothing after it but `m`, before a
word beginning with a vowel (5,028) or `h` (377). That covers a diphthong-final word as readily as a
single vowel, and gold elides both: `quae` before `in` at 1.109 loses its syllable. A standard
elision lets the consonants that stood before the lost vowel close the syllable before it, so
`multum ille` gives `mul-til-le` and `multum` is heavy. Prodelision runs the other way: `data est`
scans `da-tast`, the host keeping its own vowel and taking the consonants of `est` as its coda. The
enclitic `-que` elides like a standard vowel and is recorded apart, because the word break it stands
at is claimed to survive; that claim is testable against pedecerto's caesura codes and is not tested
yet.

A line is reported as `ok`; as `hypermetric` when one syllable stands beyond the template's longest
and the rest fills it, which is only allowed when that syllable ends in a vowel or `m` and so can run
into the verse after it; as `partial` when the whole line fills a prefix of the template; and as
`unscannable` when no reading keeps the template alive. A fragment of verse is therefore a `partial`
and a failure is `unscannable`, so the two are never confused.

## 3. What it scores

All 9,896 lines of the Aeneid, scanned in 35 seconds. The line is the unit the scanner is judged on:
a line either ends up with the weights the oracle gives it or it does not, and a word-level share can
look healthy while a line carries one error that moves every weight after it.

| | lines | share |
|---|---|---|
| `ok` | 9,823 | 99.2623% |
| `hypermetric` | 15 | 0.1516% |
| `partial` | 57 | 0.5760% |
| `unscannable` | 1 | 0.0101% |
| weight sequence agrees with gold, anceps free | 9,826 | 99.2926% |
| of those, forgiven as one vowel pair either way | 33 | 0.3335% |
| weight sequence agrees with gold, anceps free, forgiven | 9,859 | 99.6261% |
| weight sequence identical to gold | 9,430 | 95.2910% |
| syllable count agrees with gold | 9,835 | 99.3836% |
| weight sequence agrees with pedecerto, anceps free | 9,741 | 98.4337% |
| syllable count agrees with pedecerto | 9,750 | 98.5247% |
| gold agrees with pedecerto | 9,784 | 98.8682% |

The last position of a line is an anceps, which admits either weight, so the agreement rows leave it
out: a scanner is not wrong to call a line-final syllable heavy where the meter allows it to be
light. Counting that position as well gives the stricter figure beside each one.

The two oracles agree with each other on 98.87% of lines, so no scanner can be right about the
remaining 1.13% of lines under both. That the two independent oracles sit within a point of each
other against the scanner's answer is also the check that the measurement is not an artefact of
either.

Thirty-two further lines differ from gold only in ways the report calls forgiven: one vowel pair the
corpus divides either way — `Trōia` as two syllables where gold has three, `cui` as two where gold
has one — or a macron the oracle prints and we do not, where both readings weigh the syllable heavy,
or the syllable a hypermetric line hands to the verse after it. Gold is therefore agreed with exactly
on 9,826 lines and once those are forgiven on 9,859, and the gap report prints both figures with the
forgiven rows visible rather than folded silently into either side. **37 lines disagree with gold
after them**, of which 8 are supported by pedecerto and 29 by neither oracle.

The gap report counts every line exactly once, into both oracles agreeing, gold alone, pedecerto
alone, neither agreeing where the two oracles agree with each other, and neither agreeing where they
disagree. Those five cells come to 9,896 and the report prints the total under them: 9,733, 126, 8,
28 and 1. A total that missed the line count would be a fault in the counting rather than a fact
about the scan, and it is printed so that it cannot pass unremarked.

Elision is stated per syllable and per site rather than per word, because it is the one phenomenon
the scanner infers rather than looks up. Against gold: 5,375 elisions against 5,405, of which 5,369
fall on the same word, so precision is 99.89% and recall 99.33%, of which 4,403 are standard, 972
enclitic and none prodelided. Against pedecerto, which names the same phenomenon in its `mf`
attribute without reference to gold: 5,157 sites agreed, 113 the scanner elides alone and 126 it
alone leaves whole, so precision is 97.86% and recall 97.62% on a second opinion.

Underneath those line figures, the diagnosis. 63,767 words, of which 97.48% of the weight positions
compared agree, and 0.20% have the wrong syllable count. The count is the figure that moves a line,
because a count that differs shifts every weight after it, and it has fallen from 2.30% as the
evidence below was brought in: a whole-vocabulary count artefact, the names artefact, and a price on
a contradicted count that is high enough to be decisive.

Four lines are rescued by a compression rather than by any rule: `dehinc` scanned as one syllable,
kept in `knowledge/exceptions.toml` with the corpus count behind it and offered only
after every ordinary reading of the line has failed.

## 4. What the scanner had to be told

This section records the first prices, measured before the counts artefact existed and superseded in
importance by §7 rather than in principle: they are still the prices the decoder charges, and the
argument that each had to be priced at all is unchanged. Where a figure here is a book-1 measurement
from that early run it is left as it was taken, and the current values of the constants are listed at
the end of the section.

`quantity.weightings` does not add the division's own cost to a weighting, so a division the lattice
ranks cheaply arrived at the decoder free. Two of them matter. The lattice offers a joined nucleus
for any vowel pair at the price the profile sets, and M1 prices a consonantal `u` or `i` at zero
against one for a vocalic one. The first made `Ītaliam` three syllables for nothing; the second made
every `u` before a vowel a glide for nothing.

Both had to be priced by the decoder, and the price is not a detail. Book 1 scores 57.80% of lines
against gold when an interior glide costs one and 83.33% when it costs two, and the whole Aeneid
moves with it. A zero price leaves 309 of the 1,121 words whose `u` gold reads as a vowel still
right, and 4,341 of the 4,772 whose `u` gold reads as a consonant; charging two leaves 959 and
4,344. The trade is 650 words won for 3 lost, and the reason is that the template admits thirteen
syllables as readily as seventeen, so nothing but the cost protects a syllable count. A price of
three or four changes fewer than two lines in a book.

Where the letter stands matters more than which letter it is. A `u` or `i` that opens a word is a
consonant in the overwhelming majority of cases, *uērus*, *uentus*, *uia*, *iam*, and one inside the
word is a vowel more often than not, *maria*, *Ītaliam*, *fuit*. Charging the same for both positions
cost 63 lines, so the opening glide is free and the interior one costs two.

The same arithmetic forced the elision licence to be priced rather than assumed: an elision costs 1,
a hiatus costs 3, and prodelision costs nothing because it is the expected analysis where it applies.
These are decoder prices and not evidence. Nothing in §4 is a statement about Latin; it is a
statement about which reading a scanner should prefer when the meter has nothing to say.

The constants as the scanner now runs live in `src/autoscanner/prices.py`, with the corpus-wide
amounts in `knowledge/profile/default.toml`: an interior glide 2 and an opening one 0, a joined
vowel 1, an elision 1, a hiatus 8, a prodelision 0, a geminate join 10, a split `e|e` 6, a
synizesis 40, a VhV synizesis 40, a non-identical `h` synizesis 4, a light-long maximum 1000, a
soft position 0 (16 in the Catullan profile), a spondaic fifth foot 10, a molossus 4, a
contradicted syllable count 40, a division penalty 4, an unsupported long 4, a fragment or lost
strong caesura 4, a third-foot caesura lost to a non-enclitic elision 6, a correption 1, a lone
lemma's long final vowel 0.5, a hypermetric syllable 10 (30 when it is not `-que`), a compression
40, an unknown vowel 4, a silent
word 8, a nucleus or role ceiling 20 with the nucleus exponent 1.0, a macron join 12, a cluster
ceiling 20, a loose close 20, a resolution 16 for either element, a vowel onset 4, and the heavy
anceps at 1 for the priced positions; the dimeter's second metron, the trimeter's second metron and
the close are unpriced. `CLUSTER_MAX_COST` is
the ceiling a coda of two or more consonants is charged against rather than a flat price, because
the charge is the share of the run the corpus does not give that cut. Every one of these was set by
a sweep of the kind above rather than by argument, and §7 records the last four and largest of them.
The division price is the exception to the rule this section states, because it is not a decoder
preference at all: it prices evidence, and §7 says what evidence.

## 5. The two oracles

**Gold** is per syllable: each syllable carries `weight` (`long`, `short`, `elided`, `unk`), a
`resolution`, the `features` that license the weight and the raw tokens behind them. A scansion is
compared with it per word, and a disagreement names which of the two said what.

**Pedecerto** is an independent second opinion, read from
`datasets/allpedecertoscans/VERG-aene.xml`. Each word carries `sy`, which is a run of foot numbers
with a slot letter after each — `1A1b1c2A` is four slots and not one — where `A` is the arsis, always
a longum in dactylic verse; `T` is the thesis, a single longum forming a spondee with the arsis; `b`
and `c` are the two breves of a dactyl; and `X` is the line-final anceps. A foot is therefore `Abc`
or `AT`, a line's last foot is `AX`, and a word's slots are its scansion position by position. The
`wb` attribute names the caesura: `CF` a word break after the first breve, `CM` after the arsis, and
`DI` a diaeresis after a spondee's thesis or a dactyl's second breve. The `mf` attribute names a
figure, and its three values are elision (`SY`), prodelision (`PE`) and hiatus (`HI`), which is what
makes it a second opinion on elision.

That encoding gives the elision comparison in §3 without consulting gold. It also makes the elided
`-que` testable rather than merely claimed: a standard elision consumes the word break it stood at,
so the break cannot carry a caesura, and an elided `-que` is claimed to leave the break standing.
Pedecerto records a `wb` code against the word, so its own judgement can be read off the file and
compared with that claim. That test is not run yet.

Its licence is CC BY-NC-ND 4.0, so it is an evaluation oracle only: nothing derived from it may be
published, which `docs/data.md` already records.

## 6. Where the remaining errors are

After the counts artefact, the names artefact, the price on a contradicted count, the price on a
division the corpus draws elsewhere, the price on a vowel made long on no evidence, the price a
fragment pays for breaking at a foot end, the price of joining a pair of vowels, the price of a
coda the corpus does not close, the licence that lets a fragment undercut a verse that needed two of
these at once and the rule that a doubled letter weights nothing backwards through an onset, 37 lines
disagree with gold. The gap report names the kind of the first
difference rather than the first word alone, and the kinds come out of the record's own fields:
an elision is a difference an elision explains, a syllable count is a difference in how many
syllables a word occupies, a weight is a difference before the word's last syllable, and a word-final
weight is the one weight the line rather than the word decides.

| first difference | lines |
|---|---|
| an elision on one side and not the other | 16 |
| a syllable count | 6 |
| a weight inside the word | 9 |
| a word-final weight, settled by the next word | 6 |

Where the first difference is a weight, 10 lines have the scanner heavy where gold makes the syllable
light and 6 the other way, counting only the first weight that differs on each line. The scanner is
therefore half again as likely to over-weigh that syllable as to under-weigh it, which points at the
coda rule rather than at a missing vowel length.

The report also asks which artefacts hold an entry for the word a line diverges at, because a word no
artefact holds is a gap to fill and a word one holds is a disagreement to settle.

| the diverging word is held | lines |
|---|---|
| by both artefacts | 4 |
| by the counts, not by the names | 11 |
| by the names, not by the counts | 0 |
| by neither | 21 |

The look-up is the token as printed, so `mōlīrīve` counts as unheld even though the scanner reaches
its scansion through the host `mōlīrī`; the figures are a lower bound on the evidence actually
available, not an upper one. Read by kind they are sharp. Five of the 6 syllable-count differences
turn on a form no artefact holds, and five of the 7 word-final ones do, which is where the lexicon
work has to go. The inside-word class runs the other way: 5 of its 9 lines are held, so that class is
a rule to correct rather than evidence to acquire.

The count differences are concentrated rather than scattered: 6 lines over 5 distinct words, with
`āera` taking two lines and the rest one each — `lychnī`, `Grȳnēus`, `āeris` and `sēmihominis`. Most
are Greek names and Greek-flavoured words, and the Latin residue is `sēmihominis`, a compound of two
words the corpus holds separately.

A fragment is reported by what its words are, not by what would fill a foot. `audierit!` is four
syllables, `Swww`, and the cheapest reading the word offers at cost 1; a reading that made `di` and
`e` long would fill two spondees, and choosing it would report three long syllables on a word whose
every vowel is short. So the fragment path tries the line placed whole and, when leaving the last
syllable outside the template is cheaper, takes that instead: the words before it are still held to
the template, and the last syllable stands where the verse stops, unweighted, because nothing follows
to settle it. The rule costs nothing against either oracle, since the position it frees is the one the
measurement already drops, and among the fragment parses themselves it prefers a break after an arsis
to a break at a foot end, which is where gold's own fragments stop forty-eight times of fifty-eight:
all 57 of the fragments agree with gold, where the 55 that were fragments before agreed on 45.

A fragment also competes with a verse that bought its shape. The whole verse used to be tried first
and the fragment only when no whole verse existed at all, so a verse that filled the template by
paying for a spondaic fifth foot *and* a syllable count the corpus contradicts suppressed a fragment
that cost a fraction of it: `Dardanis et dīvae Veneris nurus` is a hemistich of eleven syllables, and
reading it as twelve needed `SSS` on `Dardanis` at 22 and four syllables in `Veneris` against the
three the corpus uses it with, for 104 in all, where the fragment came out at 24 with gold's marks
exactly. The verse is now compared with the fragment whenever it is spondaic and has spent a count,
and the fragment is taken only when it is cheaper; a line rescued this way says so in its note. Two
lines move — 2.787 and 6.835, `prōice tēla manū, sanguis meus!` — and both move from disagreeing with
gold to agreeing, with no line lost to either oracle. Neither licence is enough on its own: the
comparison taken at a spondaic foot **or** a spent count moves 38 lines, gains two and loses nine; at a
spondaic foot alone it moves 33, gains two and loses four; at a spent count alone it moves 7, gains
two and loses five.

That is the class the names artefact addresses and cannot finish. `artefacts/names-aeneid` holds
7,846 forms and, beside them, 3,712 lemmas over 116,042 tokens with the corpus's division kept as
printed, so `Euander` arrives as `E|van|der` and `Eurus` as `Eu|rus`. What it cannot reach is the
form that occurs only in the Aeneid: `Mnēsthea`, `Īlionē`, `inremeābilis` and `mōlīrīve` occur zero
times outside it, and `āera` is divided 157 to 81, which the share rule rightly refuses. Those need
the lemma consumed at scan time, or the lexicon, or nothing.

The word-final class is now a residue rather than a law. A word's last syllable is weighted against
the onset of the reading the next word actually takes, so `nōmen iit` leaves `men` light and
`iit` two syllables, and the run is offered both ways where the next word begins with `i` or `u`.
What remains is the ordinary resyllabification question, where gold's practice is not uniform:

| final | heavy | light |
|---|---|---|
| b | 8 | 198 |
| c | 602 | 15 |
| d | 76 | 145 |
| l | 7 | 111 |
| n | 281 | 338 |
| r | 94 | 1,124 |
| s | 3,090 | 3,045 |
| t | 980 | 2,410 |
| x | 232 | 0 |

A long vowel in the syllable makes it heavy whatever the consonant does, so these counts overstate
the cases where position alone decides. Even so the shape is clear: `b`, `l`, `r` and `t` are usually
resyllabified, `x` never is, and `c`, `n` and `s` are genuinely divided. Making that a priced choice
is a phonology decision for the M3 note rather than a number to tune here.

The inside-word class is the same question one syllable in: `īnsulae`, `mediāque`, `nīgrā` and
`Dardanis` are heavy where gold makes them light, and `prōice`, `abit` and `sēnior` are light where
gold makes them heavy. A rule that counts the consonants closing a syllable together with those
opening the next is right for `x` and `ns` and too generous where the cluster is a stop and a liquid.
One part of the class was a bug and is fixed: the stop-plus-liquid test read the first two letters of
the onset, so `thr`, `phr` and `chr` were a stop and an `h` rather than a stop and a liquid, and
`barathrī` came out `wSS` where gold divides `ba|ra|thrī` and the line then had no parse at all.
Skipping `h` when the liquid is looked for, as the closing rule already did, is worth seven lines
with gold and seven with pedecerto.

A pair of adjacent vowels is now priced by what the corpus does with the pair rather than by which
letter it is. `artefacts/nuclei-corpus` records, for each pair and for each of the positions that
matter, how many tokens put the two letters inside one syllable against how many put a boundary
between them: `ae` 99.82%, `ue` 99.38%, `ui` 81.50%, `au` 63.44%, `iu` 34.90%, `io` 12.37% and
`-io` at a word end 2.14%, `ea` 1.15%, `ii` 0.50%. The flat join price said only that silence is not
evidence for a diphthong; the table says which pairs the corpus joins and which it divides, and a
consonantal `i` or `u` before a vowel is priced by the same share, because it is the same merge read
with the consonant in the onset. The price is `NUCLEUS_MAX_COST` weighted by the share that divides
the pair, so `ae` is free and a word-final `io` costs the whole of it. That is worth four lines with
gold and two with pedecerto, and it is what fixes `subiciō`: `su|bic|io` merges `io` at a word end,
where the corpus does so in two tokens of a hundred, so `sub|i|ci|o` now wins on price and the
weights come out `Sww` as gold has them.

A coda the corpus does not close is now priced the same way. `artefacts/clusters-corpus` records, for
each run of consonants standing between two nuclei and for each cut of it, how many tokens the corpus
puts that many letters in the coda: `br` closes a syllable with both letters in 411 of 2,633 tokens,
`tr` in 1 of 7,632, `ns` in 359 of 7,670 and `gn` in 87 of 11,066. The boundary rule already
preferred the corpus's own cut of a run it knew, but a run it did not know fell back to the longest
attested onset and charged nothing for what it left behind. `obruimur` read `obr|ui|mur` closes the
first syllable with `br`, a cut the corpus makes in sixteen tokens of a hundred, and the run that
reading leaves is `bru`, which the corpus never has, so the fallback found `u` alone as an onset and
made the reading free. A coda of two or more consonants is now charged in proportion to the share of
the run the corpus gives that cut, nothing for the cut it uses and the whole of `CLUSTER_MAX_COST` for
one it never uses. That is worth one line with gold and one with pedecerto: 2.411 scans
`o|bru|i|mur`, which weighs `SwwS` as gold does, where before the line preferred the free
`obr|ui|mur` and disagreed.

The word-final difference that was a rule rather than a residue is fixed, and the rule it broke was
wider than a break. `nemorōsa Zacynthos` (3.270) weighed the `a` of `nemorōsa` heavy because
`knowledge/syllabify/latin.toml` lists `z` among the `[[double]]` letters, on Allen's statement that
it stands for `dz`, and the quantity rules counted the head of the next word with the same function
that counts a coda, where a doubled letter is two sounds. Both oracles leave that syllable light, and
with the `a` heavy the line had no legal placement at all: the most the template could hold of those
fifteen weights was fourteen, in six feet of which the fifth is spondaic, so the fragment path
discarded the last syllable of `Zacynthos` to make the count. The two sounds count in the syllable the
letter sits in and the one it heads, and no further: a coda `x` still closes its own syllable, 8,822
tokens of 8,851 weighing the syllable before an internal `x` heavy, but an onset is one consonant
however many sounds it stands for, and `a|xis` is light. The division follows the same shares, at
0+1 for `x` in 8,940 tokens of 12,271 and 0+1 for `z` in 149 of 149, so a single letter between
vowels heads the syllable after it unless something pays for the coda.

A break is then the same argument one step further: no combination of consonants at a word-initial
position counts for more than a single consonant would, so the run that opens the next word counts
one at most. A word-final consonant is a coda of one, so a following consonant can make the syllable
heavy, and where position does not apply the vowel's length decides, which is `nōmen iit`.
`pōnite spēs` (11.309) was the line that asked for this: it had no parse at all while `sp` counted
two, and it now scans with gold's marks and pedecerto's. One line is lost with it, `Leucaspim`
(6.334), where the lighter `ca` before `sp` leaves the scanner taking `eu` apart to fill the line,
and the count of agreement is unchanged: 3.270 and 8.14 fix, 11.309 fixes, and `gāza` (2.763),
`omnīs exit` (5.492), `āvēxēre` (2.179) and `Leucaspim` (6.334) are lost, each a place where the
doubled letter or the cluster had been standing in for a length the lexicon states wrongly or a
division we price wrongly. `spike/mine_doubles.py` measures both letters and breaks over the whole
corpus.

Two lines have no parse at all and are reported rather than forced, which is what the four-status
scheme is for.

## 7. The counts the corpus keeps

The prices of §4 are a proxy. A glide costs two because *uērus* is usually consonantal, but the real
question is not what a letter usually does; it is how a poet uses this word. That is a fact about the
form, it is measurable, and it is what the corpus is full of. `counts.py` records it: for each form
whose letters leave the syllable count open, the count the corpus uses it with, the division those
tokens agree on, the tokens it rests on and how uniform the practice is.

The record is deliberately weak. It states no vowel quantity and no syllable weight, only how many
syllables the form occupies, which is exactly the question the spelling leaves open and exactly what a
line breaks on. It records nothing for a form the corpus uses two ways: `āera` is three syllables in
157 tokens and two in 81, and a record that picked one would be inventing a fact.

Mining the corpus outside the Aeneid gives 34,718 hard forms over 268,761 tokens, and the artefact
keeps 34,527 of them over 259,735 tokens: the whole hard vocabulary, not a sample of it. The
thresholds are a floor of one token and a 90% share, because lowering them pays and because the
artefact is evidence about the language rather than a list of curiosities. On the Aeneid, measured
with the scanned work left out of the mining:

| floor | share | forms | lines with gold | lines with pedecerto |
|---|---|---|---|---|
| 20 | 95% | 2,102 | 9,564 | 9,508 |
| 5 | 90% | 7,946 | 9,591 | 9,535 |
| 3 | 90% | 12,343 | 9,605 | 9,539 |
| 2 | 90% | 17,782 | 9,609 | 9,545 |
| 1 | 90% | 34,527 | 9,623 | 9,553 |

The count enters as a price rather than a filter, and the price matters more than the thresholds do.
At a charge of ten per syllable of difference the artefact is used as a hint: 9,748 lines agree with
gold. At twenty it is used as evidence, and 29 more lines agree; at forty and eighty, exactly what
twenty gives, so twenty is where it is set now that the division is priced as well and carries part
of what the count was doing. The artefact never removes a reading — a form the corpus uses one way
may still be used another in a line whose meter leaves no choice — while a reading the corpus
contradicts has to earn its place against everything else in the line.

Two further artefacts answer what the counts cannot. `spike/mine_names.py` writes the names artefact,
which merges the forms a mid-line capital proposes with the forms that look borrowed — a `y`, an
opening `eu`, or one of `ch`, `th`, `ph`, `rh`, `mn`, `pt`, `ps` — and adds nine lines beyond the
counts alone. Beside its 7,846 forms it writes 3,712 lemmas over 116,042 tokens with the corpus's
division kept as printed, which is the record that can reach an inflection the corpus never shows
once the scanner is taught to consume it. And `knowledge/exceptions.toml` keeps the
readings no rule can produce, `dehinc` as one syllable so far, offered only after every ordinary
reading of a line has failed and named in the record of each line it rescues. `spike/mine_lemmas.py`
adds the dominant `(lemma, part of speech)` for each form from the cached LatinPipe parse in
`artefacts/lemmas-corpus`; `spike/lemma_shares.py` reads it and the final-vowel view uses it when a
single analysis holds more than 80% of a form's tokens, which measured 2026-12-15 takes Catullus'
glycpher from 243 to 250 of 259 (and to 252 once the glyconic shape excludes a `ww` Aeolic base and
the hypermetric parse competes with the whole verse at every cost) and the hendecasyllables from 536
to 539 with no change to the elegiacs, Catullus 64, the hexameter set or the Aeneid.

The artefact's second field is the division, and it is the only phonotactic knowledge the project has
that was learned from the whole corpus rather than from the work being scanned. Until 2026-12-02 only
the count was read, and the boundary was left to the lattice and the glide prices. Reading it as
priced evidence is worth little in line agreement and a great deal in boundaries: of the 14,925
Aeneid tokens the artefact holds at a share of 0.9 or better and that nothing elides, 424 were divided
where the corpus divides them elsewhere, and at a charge of four per boundary that disagrees the
number falls to 18 while gold agreement rises by eight lines. The price is four because that is where
both oracles improve together and the gain is essentially complete: 9,769 lines with the price off,
9,777 at four and at ten, 9,778 at twenty and at forty, and against pedecerto 9,694, 9,703, 9,703,
9,702 and 9,702 over the same runs. Above four the gold figure gains one line and pedecerto loses one,
so four is the last price where the two oracles agree. The case that motivated it is `puluis`, which
the corpus divides `pul|vis` in thirty of thirty tokens outside the Aeneid, and which the lattice had
been reading `pu|luis` because a division that makes the `u` a consonant could not use the lexicon's
entry for the form while one that made it a vowel could. The printed letter is not consulted: the
artefact's division is reduced to the offsets at which its syllables begin, so `pul|vis` states a
boundary and says nothing about whether the corpus spelled the consonant `u` or `v`.

What none of this reaches is the form that occurs only in the work being scanned. Of the 6 remaining
count differences, 5 turn on a form with no entry in either artefact, and most of those are Greek names
that appear nowhere but the Aeneid, or forms the corpus genuinely divides. That is the residue the next
route has to take, and it is a lexicon question rather than a counting one.

## 8. What this says for M3

The first finding is that the shape works. A scanner that composes what M1 and M2 already produce,
with the template and the evidence the corpus supplies, agrees with two independent
oracles on 99.29% and 98.41% of lines, and every line it claims to have scanned is a legal hexameter.
Of the 466 lines whose weights are not identical to gold's, 396 differ only in the position the meter
leaves open.

The second is what the interface between lattice and decoder has to expose, and it is three things
rather than one. A word's last syllable has no weight until the line gives it one, so a reading must
carry the syllable open. Whether the next word leaves a syllable behind changes that weight, so the
search needs one word of lookahead and a way to say that a word is silent by its own elision or by
the word before it. And the division carries a cost that `quantity.weightings` does not add, so a
decoder that takes `Weighting.cost` alone is reading an incomplete price. All three were discovered
by measuring, which is the argument for the M3 note stating them rather than leaving them to each
consumer.

The third is that the template is a weak constraint. Thirteen syllables are as legal as seventeen, so
a scanner can always absorb an error by shrinking or stretching somewhere else; cost is what protects
the analysis, which is why a lattice that prices a glide at zero hands the decoder a licence to
shrink a line. This is the same claim as §1 from the other side, and it is now quantified: 63 lines in
one book turn on how a single consonant price is set.

The fourth is about elision. Its three types are implemented and recall 99.35% of gold's sites and
97.62% of pedecerto's, from a rule inferred rather than read. Prodelision, though, is chosen on no
line in the current run. Where it applies, the standard reading of the host's final vowel and the
prodelided reading give the same weights and the same syllable count, so nothing but the bookkeeping
distinguishes them, and gold's own bookkeeping is a third convention again: it drops the host's
syllable and keeps `est`, where this scanner keeps the host and drops `est`. The type exists and is
recorded, and what it is for is the caesura question rather than the weight.

The fifth is that the corpus can answer the question the costs were guessing at, and that the answer
is cheap. A count per form, stating nothing but how many syllables a word occupies, is worth more than
every price in §4 put together: more than eleven points of line agreement since the first thousand
forms were mined, for a file built in sixteen seconds from forms the corpus uses plainly. Two things follow for M3. The knowledge belongs in the
evidence ladder beside the lexicon rather than in the decoder's costs, because it is a fact about the
word and not a preference about readings. And the artefact has to be mined on the training half and
measured on held-out works, since the form a poet uses one way is exactly the form the corpus will
confirm.

## 9. Next

1. Consume the lemma list at scan time, so that an inflection of a known name the corpus never shows
   inherits the scansion its lemma records. It is the largest single piece left and the only route to
   the Greek names that appear nowhere but the Aeneid.
2. The cluster weights inside a word: `Dardanidae` at `SSSS` against gold's `SwwS`, `sacra`, `quidve`,
   `magna`. The coda rule is right for `x` and `ns` and too generous for a stop and a liquid.
3. The nucleus closure, which makes a three-letter nucleus unreachable and so removes `mo|lir|iue`
   without a phonotactic inventory: the profile lists five two-letter nuclei and nothing longer.
4. The caesura test, using pedecerto's `wb` codes: whether a standard elision removes the word break
   a caesura needs, and whether an elided `-que` leaves it standing. The record already holds the
   break each elision stood at.
5. The licence ledger and the affordance profiles that
   [`licences.md`](licences.md) proposes, which the scanner's records can carry without new analysis.
6. The hard regime: a thousand lines of iambic senarius and trochaic septenarius from Plautus, where
   resolution, iambic shortening and hiatus all operate, and where the same scanner should fail in
   ways that name the phonology it lacks.
7. The comparison of plan §7 — per-word analyses against a character-level automaton — once there is
   a scanner to compare.




